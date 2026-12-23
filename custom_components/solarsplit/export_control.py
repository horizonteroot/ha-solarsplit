"""Export control: when the inverter's export is limited, and how the surplus is still shared meanwhile.

Three pieces, all pure (no Home Assistant imports; times are seconds on any clock):

- `manage_step`: SolarSplit owns an actuator. It limits the export while the sell price
  is below a threshold and what is exported is real leftover (no managed load could take
  it for a while), and it releases it for a short window now and then to measure the
  real surplus with the grid, so the loads are filled first. With an actuator in % it
  holds the export at a target in a closed loop instead of switching it.
- `probe_step`: something else limits the export. The curtailment is estimated and
  offered to the engine as surplus, with a ramp; if the grid then imports, the offer is
  withdrawn and tried again later, waiting longer every time.
- `ForecastFactor`, `forecast_power`, `curtailment`: the estimate of what the inverter is
  holding back: the production possible now (the solar forecast, corrected with a factor
  learned against the real production in hours without a limit) less the real production.
- `confirmation`, `PendingRelease`, `release_step`: a release is only an order until the
  inverter is seen free. With an entity that tells the real state of the limiter, a
  release stays pending until it says so, and is repeated while it does not.
- `suspect_step`: without that entity, the pattern of a limit nobody released (the grid
  pinned at 0 W and the production far below what is possible) is only reported.

Nothing here knows how an inverter is told to limit: the coordinator does that with the
entities the user chose.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import copysign

SELECT_AUTO = "auto"  # SolarSplit decides
SELECT_LIMITED = "limited"  # the user wants the export limited
SELECT_FREE = "free"  # the user wants it free
SELECTS = [SELECT_AUTO, SELECT_LIMITED, SELECT_FREE]

REASON_PRICE = "price"  # the sell price is below the threshold
REASON_MANUAL = "manual"  # the user chose it
REASON_FOLLOW = "follow"  # something else limits it
REASON_RELEASING = "releasing"  # released by SolarSplit, and the inverter does not show it yet
REASON_NONE = "none"  # not limited
REASONS = [REASON_PRICE, REASON_MANUAL, REASON_FOLLOW, REASON_RELEASING, REASON_NONE]

PHASE_FREE = "free"
PHASE_LIMITED = "limited"
PHASE_MEASURING = "measuring"  # released for a short window, to measure the real surplus
PHASE_RELEASING = "releasing"  # released, but the confirmation entity still says limited
PHASES = [PHASE_FREE, PHASE_LIMITED, PHASE_MEASURING, PHASE_RELEASING]

# Why a limit SolarSplit had set was released without the price asking for it.
CAUSE_PAUSED = "paused"  # the master switch is off
CAUSE_NO_SOLAR = "no_solar"
CAUSE_GRID = "grid_unknown"
CAUSE_PRICE = "price_unknown"
CAUSE_ACTUATOR = "actuator_failed"
CAUSE_UNLOAD = "unload"
CAUSE_STOP = "stop"
CAUSE_DECISION = "decision"  # nothing asks for the limit any more (the price, the select, the condition)

# What the confirmation entity says about the inverter's limiter.
CONFIRM_FREE = "free"
CONFIRM_LIMITED = "limited"
CONFIRM_UNKNOWN = "unknown"  # no state, unavailable or unknown

RELEASE_RETRY_MAX = 3600.0  # s, the longest wait between two repeats of a release
SUSPECT_GRID_W = 100.0  # W around 0 the grid stays within while a limit is suspected
SUSPECT_RATIO = 0.5  # the production is below this part of the possible one
SUSPECT_MIN_W = 1000.0  # W possible below which nothing is suspected
SUSPECT_TIME = 1800.0  # s the pattern must last
SUSPECT_GRACE = 120.0  # s the pattern may break without starting again (a kettle, a cloud)

EDGE_GAP = 120.0  # s between two windows opened because a load started to want the sun
BACKOFF_START = 300.0  # s without offering after the first probe that ends in import
BACKOFF_MAX = 3600.0  # s, the longest wait
RAMP = 50.0  # W per second the offer grows by
FACTOR_DAYS = 7  # days the forecast factor is learned over
FACTOR_MIN_WH = 500.0  # forecast energy below which nothing was learned yet
FACTOR_RANGE = (0.2, 2.0)


@dataclass(frozen=True)
class ManageConfig:
    """Settings of the limit SolarSplit manages."""

    price_threshold: float = 0.0  # per kWh: limited while the sell price is below it
    wait_s: float = 300.0  # s of export no load can take before limiting
    min_export_w: float = 300.0  # W exported above which that time counts
    measure_interval_s: float = 600.0  # s between two releases to measure
    measure_time_s: float = 45.0  # s a release to measure lasts
    stale_s: float = 20.0  # s the price or the grid may be unknown before releasing
    percent: bool = False  # the actuator is a production limit in %, held in a closed loop
    target_w: float = 0.0  # %: W of export the loop holds
    step: float = 10.0  # %: largest change per cycle
    deadband_w: float = 100.0  # %: W around the target left alone
    percent_min: float = 0.0
    percent_max: float = 100.0


@dataclass
class ManageState:
    """What `manage_step` keeps between cycles."""

    phase: str = PHASE_FREE
    reason: str = REASON_NONE
    spill_since: float | None = None  # since when the export is real leftover
    window_start: float | None = None  # the release to measure in course started then
    window_end: float | None = None  # the last one ended then (or the limit started)
    seen: frozenset[str] = frozenset()  # loads that wanted the sun in the previous cycle
    edge: bool = False  # a load has started to want it since the last window
    unknown_since: float | None = None  # since when the price or the grid is unknown
    measured_w: float | None = None  # W exported when the limit was last set: what it holds back
    percent: float | None = None  # %: the limit the loop holds


@dataclass(frozen=True)
class ManageInput:
    """One cycle as `manage_step` sees it."""

    now: float
    select: str = SELECT_AUTO
    enabled: bool = True  # the master switch is on
    solar: bool = True  # solar production
    export_w: float | None = None  # latest reading; None: the grid is unknown
    import_w: float | None = None
    price: float | None = None  # sell price now; None: unknown
    condition: bool | None = True  # the condition entity; True without one, None: unknown
    takeable_w: float = 0.0  # W of the export a managed load could take now
    wanting: frozenset[str] = frozenset()  # loads that would take sun if there were any
    probe_w: float = 0.0  # W the first of them needs
    pv_w: float | None = None
    percent_now: float | None = None  # %: the limit the entity reads


@dataclass(frozen=True)
class ManageOutput:
    """What to do with the actuator, and what the entities show."""

    phase: str
    reason: str
    percent: float | None = None  # %: the limit to hold; None with any other actuator
    cause: str | None = None  # a limit was released in this cycle for this reason (logged)

    @property
    def limit(self) -> bool:
        """Whether the actuator must limit now (not during a release to measure)."""
        return self.phase == PHASE_LIMITED

    @property
    def limited(self) -> bool:
        """Whether the export is limited now. A loop in % keeps limiting while it measures."""
        return self.phase == PHASE_LIMITED or (self.phase == PHASE_MEASURING and self.percent is not None)

    @property
    def measuring(self) -> bool:
        """Whether a release to measure is in course."""
        return self.phase == PHASE_MEASURING


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def regulate(cfg: ManageConfig, current: float, net_w: float, target_w: float, pv_w: float | None) -> float:
    """The next production limit in %, to bring the net export to the target.

    Inside the dead band nothing moves. Outside it, the change is what the error asks
    for at the W each % is worth now (the production over the limit), or a fifth of the
    step without a production reading, and never more than the step.
    """
    error = net_w - target_w
    if abs(error) <= cfg.deadband_w:
        return _clamp(current, cfg.percent_min, cfg.percent_max)
    if pv_w is not None and pv_w > 0 and current > 0:
        delta = -error / (pv_w / current)
    else:
        delta = -copysign(max(cfg.step / 5, 1.0), error)
    delta = _clamp(delta, -cfg.step, cfg.step)
    return _clamp(current + delta, cfg.percent_min, cfg.percent_max)


def manage_step(cfg: ManageConfig, st: ManageState, inp: ManageInput) -> ManageOutput:
    """Decide whether the export is limited in this cycle. `st` is updated in place.

    Free: the limit starts once the sell price is below the threshold, the condition
    entity allows it, and more than `min_export_w` has been exported for `wait_s` while
    no managed load could take it (or at once when the user chose `limited`).
    Limited: a window to measure opens every `measure_interval_s`, and earlier when a
    load starts to want the sun. Measuring: after `measure_time_s` the limit comes back,
    unless a load can still take what is exported (for `wait_s` more at most).
    It is never limited without solar production, with the master switch off, nor with
    the grid (or, when the price decides, the price) unknown for longer than `stale_s`.
    """
    now = inp.now
    manual = inp.select == SELECT_LIMITED
    missing = None
    if inp.export_w is None or inp.import_w is None:
        missing = CAUSE_GRID
    elif inp.select == SELECT_AUTO and inp.price is None:
        missing = CAUSE_PRICE
    if missing is None:
        st.unknown_since = None
    elif st.unknown_since is None:
        st.unknown_since = now
    stale = missing is not None and now - st.unknown_since >= cfg.stale_s

    want, reason, cause = False, REASON_NONE, None
    if not inp.enabled:
        cause = CAUSE_PAUSED
    elif inp.select == SELECT_FREE:
        pass
    elif not inp.solar:
        cause = CAUSE_NO_SOLAR
    elif stale:
        cause = missing
    elif missing is not None:
        # Unknown for a moment: nothing changes until it is known again or the time runs out.
        return ManageOutput(st.phase, st.reason, st.percent if cfg.percent else None)
    elif manual:
        want, reason = True, REASON_MANUAL
    else:
        want = inp.price < cfg.price_threshold and inp.condition is True
        reason = REASON_PRICE

    if not want:
        released = st.phase != PHASE_FREE
        st.phase, st.reason = PHASE_FREE, REASON_NONE
        st.spill_since = st.window_start = None
        st.edge, st.measured_w = False, None
        if cfg.percent:
            st.percent = cfg.percent_max
        return ManageOutput(
            PHASE_FREE, REASON_NONE, st.percent if cfg.percent else None, cause if released else None
        )

    net = inp.export_w - inp.import_w
    export = max(net, 0.0)
    if st.phase == PHASE_FREE:
        ready = manual
        if not manual:
            if export > cfg.min_export_w and inp.takeable_w <= 0:
                if st.spill_since is None:
                    st.spill_since = now
                ready = now - st.spill_since >= cfg.wait_s
            else:
                st.spill_since = None
        if ready:
            st.phase, st.window_end, st.measured_w = PHASE_LIMITED, now, export
            st.seen, st.edge, st.spill_since = inp.wanting, False, None
            if cfg.percent:
                st.percent = inp.percent_now if inp.percent_now is not None else cfg.percent_max
    elif st.phase == PHASE_LIMITED:
        if inp.wanting - st.seen:
            st.edge = True
        st.seen = inp.wanting
        since = now - (st.window_end if st.window_end is not None else now)
        due = since >= cfg.measure_interval_s or (st.edge and since >= EDGE_GAP)
        # A loop in % releases only what a load needs: with no load wanting, there is nothing to release.
        if due and (inp.wanting or not cfg.percent):
            st.phase, st.window_start, st.edge = PHASE_MEASURING, now, False
    else:
        st.seen = inp.wanting
        lasted = now - (st.window_start if st.window_start is not None else now)
        if lasted >= cfg.measure_time_s and (inp.takeable_w <= 0 or lasted >= cfg.measure_time_s + cfg.wait_s):
            st.phase, st.window_end, st.window_start, st.measured_w = PHASE_LIMITED, now, None, export
    st.reason = reason if st.phase != PHASE_FREE else REASON_NONE

    percent = None
    if cfg.percent:
        if st.phase == PHASE_FREE:
            st.percent = cfg.percent_max
        else:
            current = st.percent if st.percent is not None else cfg.percent_max
            target = cfg.target_w + (max(inp.probe_w, 0.0) if st.phase == PHASE_MEASURING else 0.0)
            st.percent = regulate(cfg, current, net, target, inp.pv_w)
        percent = st.percent
    return ManageOutput(st.phase, st.reason, percent)


# ----------------------------------------------------------------------
# Probing: something else limits the export
# ----------------------------------------------------------------------


@dataclass(frozen=True)
class ProbeConfig:
    """Settings of the probing."""

    tolerance_w: float = 150.0  # W of import that show the offer was too much
    settle_s: float = 30.0  # s after a switch before the grid is judged


@dataclass
class ProbeState:
    """What `probe_step` keeps between cycles."""

    bonus_w: float = 0.0  # W of estimated curtailment offered to the engine as surplus
    backoff_s: float = 0.0  # s of the last wait; doubled by every probe that ends in import
    backoff_until: float = 0.0  # nothing is offered before this time
    offer_since: float | None = None  # the offer in course started then
    last: float | None = None  # time of the previous step
    failures: int = 0  # probes that ended in import since the limit started


def probe_step(
    cfg: ProbeConfig, st: ProbeState, now: float, curtailed_w: float | None, import_w: float | None,
    last_action: float | None,
) -> float:
    """W of the estimated curtailment the engine may hand out in this cycle. `st` is updated in place.

    The offer grows with a ramp up to the estimate. If the grid imports more than the
    tolerance (once the last switch has settled), the inverter is holding nothing back:
    the offer goes to 0 at once, so the engine sheds what the grid cannot feed, with its
    own timing rules, and nothing is offered again for a wait that doubles every time, up
    to `BACKOFF_MAX`. A load switched on during an offer that settles without import ends
    the waits. `curtailed_w` None (not limited, or no estimate) ends the offer.
    """
    elapsed = 0.0 if st.last is None else _clamp(now - st.last, 0.0, 60.0)
    st.last = now
    if curtailed_w is None:
        st.bonus_w, st.offer_since = 0.0, None
        return 0.0
    offering = now >= st.backoff_until
    settled = last_action is None or now - last_action >= cfg.settle_s
    if import_w is not None and import_w > cfg.tolerance_w and settled:
        if offering and st.bonus_w > 0:
            st.backoff_s = min(max(st.backoff_s * 2, BACKOFF_START), BACKOFF_MAX)
            st.backoff_until = now + st.backoff_s
            st.failures += 1
        st.bonus_w, st.offer_since = 0.0, None
        return 0.0
    if not offering:
        st.bonus_w = 0.0
        return 0.0
    if st.offer_since is None:
        st.offer_since = now
    if st.backoff_s and last_action is not None and last_action >= st.offer_since and settled:
        st.backoff_s = 0.0  # a load switched on in this offer stayed on without import
    st.bonus_w = max(min(curtailed_w, st.bonus_w + RAMP * elapsed), 0.0)
    return st.bonus_w


def probe_reset(st: ProbeState) -> None:
    """The limit ended: the next one starts without waits."""
    st.bonus_w = st.backoff_s = st.backoff_until = 0.0
    st.offer_since, st.failures = None, 0


# ----------------------------------------------------------------------
# The estimate of the curtailment
# ----------------------------------------------------------------------


@dataclass
class ForecastFactor:
    """Real production over the forecast, learned in the hours without a limit of the last days."""

    days: dict[str, list[float]] = field(default_factory=dict)  # {local date: [PV Wh, forecast Wh]}

    def add(self, day: str, pv_w: float, forecast_w: float, seconds: float) -> None:
        """Add one cycle without a limit."""
        if seconds <= 0 or forecast_w <= 0:
            return
        sums = self.days.setdefault(day, [0.0, 0.0])
        sums[0] += max(pv_w, 0.0) * seconds / 3600
        sums[1] += forecast_w * seconds / 3600
        for old in sorted(self.days)[:-FACTOR_DAYS]:
            del self.days[old]

    @property
    def value(self) -> float:
        """The factor; 1 until enough has been seen."""
        produced = sum(sums[0] for sums in self.days.values())
        forecast = sum(sums[1] for sums in self.days.values())
        if forecast < FACTOR_MIN_WH:
            return 1.0
        return _clamp(produced / forecast, *FACTOR_RANGE)


def forecast_power(forecast: Mapping[float, float] | None, now: float) -> float | None:
    """W the forecast expects now, from its Wh per hour start; None when it does not cover this hour.

    The hour's energy is its mean power, taken at the middle of the hour and joined with
    a straight line to the middle of the hour next to it.
    """
    if not forecast:
        return None
    starts = [start for start in forecast if start <= now < start + 3600]
    if not starts:
        return None
    start = max(starts)
    here = float(forecast[start])
    middle = start + 1800
    other = forecast.get(start + 3600 if now >= middle else start - 3600)
    if other is None:
        return max(here, 0.0)
    return max(here + (float(other) - here) * abs(now - middle) / 3600, 0.0)


def curtailment(possible_w: float | None, pv_w: float | None) -> float | None:
    """W the inverter holds back: what it could produce less what it produces; None when either is unknown."""
    if possible_w is None or pv_w is None:
        return None
    return max(possible_w - max(pv_w, 0.0), 0.0)


# ----------------------------------------------------------------------
# Confirming a release
# ----------------------------------------------------------------------


def confirmation(state: str | None, free_state: str | None) -> str:
    """What the confirmation entity says: free, limited or unknown.

    `state` is the entity's state (None: it does not exist) and `free_state` the state
    the user said means "free". Nothing is assumed: with some integrations "on" is free.
    """
    if state is None or free_state is None or state.strip().lower() in ("unavailable", "unknown", ""):
        return CONFIRM_UNKNOWN
    return CONFIRM_FREE if state.strip().lower() == free_state.strip().lower() else CONFIRM_LIMITED


@dataclass
class PendingRelease:
    """A release SolarSplit ordered and has not seen done yet. Saved across restarts."""

    since: float  # the release was first ordered then
    cause: str = CAUSE_DECISION
    attempts: int = 1  # orders given, the first one included
    tried: float | None = None  # time of the last order (or of the start that found it pending)
    reported: bool = False  # a repair issue says it is still limited

    def __post_init__(self) -> None:
        if self.tried is None:
            self.tried = self.since

    @classmethod
    def restore(cls, saved: object) -> PendingRelease | None:
        """From the saved memory; None when there is none or it cannot be read."""
        if not isinstance(saved, Mapping):
            return None
        try:
            tried = saved.get("tried")
            return cls(
                since=float(saved["since"]), cause=str(saved.get("cause") or CAUSE_DECISION),
                attempts=max(int(saved.get("attempts", 1)), 1), tried=None if tried is None else float(tried),
                reported=bool(saved.get("reported", False)),
            )
        except (KeyError, TypeError, ValueError):
            return None


RELEASE_WAIT = "wait"  # nothing to do yet
RELEASE_CONFIRMED = "confirmed"  # the inverter is free: the release is closed
RELEASE_RETRY = "retry"  # still limited after the wait: order it again, and report it
RELEASE_UNKNOWN = "unknown"  # the entity has said nothing for the whole wait: report it, never repeat blind


def release_wait(timeout_s: float, attempts: int) -> float:
    """s to wait after the order number `attempts` before repeating it: doubled every time, up to an hour."""
    return min(timeout_s * 2 ** max(attempts - 1, 0), max(RELEASE_RETRY_MAX, timeout_s))


def release_step(pending: PendingRelease, now: float, reading: str, timeout_s: float) -> str:
    """What to do with a pending release, given what the confirmation entity says now."""
    if reading == CONFIRM_FREE:
        return RELEASE_CONFIRMED
    waited = now - (pending.tried if pending.tried is not None else pending.since)
    if reading == CONFIRM_LIMITED:
        return RELEASE_RETRY if waited >= release_wait(timeout_s, pending.attempts) else RELEASE_WAIT
    return RELEASE_UNKNOWN if waited >= timeout_s else RELEASE_WAIT


# ----------------------------------------------------------------------
# Suspecting a limit nobody confirms
# ----------------------------------------------------------------------


@dataclass
class SuspectState:
    """What `suspect_step` keeps between cycles."""

    since: float | None = None  # the pattern started then
    broken: float | None = None  # it is not seen since then (within the grace)
    suspected: bool = False  # it has lasted long enough

    @property
    def watching(self) -> bool:
        """Whether the pattern is being seen: nothing is learned from the production meanwhile."""
        return self.since is not None


def suspect_match(
    net_w: float | None, pv_w: float | None, possible_w: float | None, absorbing: bool | None
) -> bool | None:
    """Whether this cycle looks like a limited inverter; None when it cannot be known.

    The grid is pinned near 0 W and the production is far below the possible one. A
    regulable or grid-feed load that takes the surplus leaves the grid at 0 W too, with
    all the sun there is: with one absorbing (`absorbing`), or when that cannot be known
    (None), nothing is suspected.
    """
    if net_w is None or pv_w is None or possible_w is None or absorbing is None:
        return None
    if absorbing or possible_w < SUSPECT_MIN_W:
        return False
    return abs(net_w) <= SUSPECT_GRID_W and max(pv_w, 0.0) < possible_w * SUSPECT_RATIO


def suspect_step(st: SuspectState, now: float, match: bool | None) -> bool:
    """Whether a limit is suspected now: the pattern has lasted `SUSPECT_TIME`. `st` is updated in place.

    A break shorter than `SUSPECT_GRACE` does not start the count again; a longer one, or
    a cycle that cannot be judged, does.
    """
    if match is None:
        st.since = st.broken = None
    elif match:
        st.broken = None
        if st.since is None:
            st.since = now
        st.suspected = now - st.since >= SUSPECT_TIME  # only a cycle that shows the pattern starts it
    elif st.since is not None:
        if st.broken is None:
            st.broken = now
        if now - st.broken >= SUSPECT_GRACE:
            st.since = st.broken = None
    if st.since is None:
        st.suspected = False
    return st.suspected
