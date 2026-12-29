"""Metrics: how well the surplus is used, measured cycle by cycle.

Pure, with no Home Assistant imports, like the engine: it can be tested and replayed
with plain pytest. It only observes: it takes what a cycle measured and decided and
adds it up. Nothing here goes back into a decision.

Every cycle with solar production and outside a maintenance window is integrated over
the time since the previous cycle:

- `solar_used`: solar energy the managed loads took. The grid import is charged to the
  managed loads first (the conservative choice): max(0, their power - import).
- `grid_with_sun`: grid energy the managed loads took with sun: min(import, their power).
- `spill_avoidable`: export while a load could have taken more (`spill_split`), a load
  blocked by an external switch-off included: that block is SolarSplit's own protection.
- `spill_while_blocked`: the part of `spill_avoidable` due to such a block.
- `spill_total`: all the export.
- `grid_causes`, `spill_causes`: the two totals above split by cause. The causes of a
  cycle add up to what that cycle adds to the total; the totals are worked out as before.
- `production`: energy of the PV sensor, when there is one.
- `savings`: `solar_used` at the buy price less the sell price of each moment.

The day also keeps a line of 5-minute slots (`Metrics.line`) and the objectives of the
loads (`ObjectiveSample`). Totals reset when the local date changes; the last days stay
as summaries.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .engine import Decision, EngineConfig, LoadKind, LoadState, Reason

SLOT_MINUTES = 5
SLOTS_PER_DAY = 24 * 60 // SLOT_MINUTES
HISTORY_DAYS = 7  # summaries kept
LINE_DAYS = 2  # days whose 5-minute line is kept: today and yesterday

OBJECTIVE_HOURS = "hours"  # minimum hours before a deadline
OBJECTIVE_URGENCY = "urgency"  # time with sun out of urgency
OBJECTIVE_REQUEST = "request"  # an on-demand load: time requested and kept on
OBJECTIVE_TYPES = [OBJECTIVE_HOURS, OBJECTIVE_URGENCY, OBJECTIVE_REQUEST]

# Why a load is not SolarSplit's now: always a deliberate choice of the user. Its objective is left
# out only if that was so all the time with sun today (`LoadDay.counted`), and minimum hours that
# are met count even then.
EXCLUDED_UNMANAGED = "unmanaged"  # its Manage switch is off
EXCLUDED_MANUAL = "manual"
EXCLUDED_OUT_OF_SEASON = "out_of_season"
EXCLUDED_PAUSED = "paused"  # the master switch is off
# A grid-feed load that is not available for surplus (no car plugged in, the charger out of its
# surplus mode) or whose availability is not known: nothing to be urgent about.
EXCLUDED_NOT_AVAILABLE = "not_available"
EXCLUSIONS = [
    EXCLUDED_UNMANAGED, EXCLUDED_MANUAL, EXCLUDED_OUT_OF_SEASON, EXCLUDED_PAUSED, EXCLUDED_NOT_AVAILABLE,
]

# A relay load that is off for one of these reasons is off because of SolarSplit's own
# settings or timing: surplus exported meanwhile that covers it was avoidable. Any other
# reason (manual, not managed, unavailable, target reached, not eligible, out of season,
# no request, paused, zero injection…) is outside its control, but for one: a load blocked
# by an external switch-off (`switched_off`) is held by SolarSplit's own protection, so
# what it could have taken is avoidable too, and is also counted apart.
AVOIDABLE_REASONS = frozenset({
    Reason.MIN_OFF_TIME, Reason.ON_DELAY, Reason.OFF_DELAY, Reason.SETTLING, Reason.WAITING_HIGHER,
    Reason.NO_BUDGET, Reason.FITS, Reason.SOURCE_CHANGE,
})
# A regulable or grid-feed load being regulated: it could take more unless it is saturated.
_REGULATING = frozenset({Reason.FULL_POWER, Reason.LIMITED, Reason.GRID_FEED, Reason.GRID_FEED_RESERVED})

# Why the managed loads took grid energy with sun (`Day.grid_causes`).
GRID_CAUSE_GRID_FILL = "grid_fill"  # the plan, or an urgent minimum, bought the hour from the grid
GRID_CAUSE_REQUEST = "request"  # a participant asked for the load to run, or not to be switched off
GRID_CAUSE_ALLOWANCE = "grid_allowance"  # the part of a regulable load that its grid allowance covers
GRID_CAUSE_MIN_ON_TIME = "min_on_time"  # the surplus went and the minimum on time kept the load on
GRID_CAUSE_OFF_DELAY = "off_delay"  # ...and the switch-off delay, or the settle time, did
GRID_CAUSE_REGULATION = "regulation"  # a load that regulates itself lagging behind the surplus
GRID_CAUSE_OTHER = "other"
GRID_CAUSES = [
    GRID_CAUSE_GRID_FILL, GRID_CAUSE_REQUEST, GRID_CAUSE_ALLOWANCE, GRID_CAUSE_MIN_ON_TIME,
    GRID_CAUSE_OFF_DELAY, GRID_CAUSE_REGULATION, GRID_CAUSE_OTHER,
]
_GRID_CAUSE_OF = {
    Reason.GRID_FILL: GRID_CAUSE_GRID_FILL, Reason.GRID_FILL_NO_PRICE: GRID_CAUSE_GRID_FILL,
    Reason.GRID_FILL_URGENT: GRID_CAUSE_GRID_FILL,
    Reason.RUN_REQUEST: GRID_CAUSE_REQUEST, Reason.HOLD: GRID_CAUSE_REQUEST,
    Reason.MIN_ON_TIME: GRID_CAUSE_MIN_ON_TIME,
    Reason.OFF_DELAY: GRID_CAUSE_OFF_DELAY, Reason.SETTLING: GRID_CAUSE_OFF_DELAY,
}

# Why surplus a load could have taken was exported (`Day.spill_causes`).
SPILL_CAUSE_REGULATION = "regulation"  # a load that regulates itself had not taken it yet
SPILL_CAUSE_BLOCKED = "blocked"  # the load was blocked by an external switch-off
SPILL_CAUSE_OTHER = "other"
_SPILL_CAUSE_OF = {
    reason: reason.value for reason in (
        Reason.ON_DELAY, Reason.MIN_OFF_TIME, Reason.SETTLING, Reason.WAITING_HIGHER, Reason.NO_BUDGET,
        Reason.SOURCE_CHANGE,
    )
}
SPILL_CAUSES = [*_SPILL_CAUSE_OF.values(), SPILL_CAUSE_REGULATION, SPILL_CAUSE_BLOCKED, SPILL_CAUSE_OTHER]


@dataclass(frozen=True)
class ObjectiveSample:
    """A load's objective as seen in one cycle."""

    kind: str  # one of OBJECTIVE_TYPES
    excluded: str | None = None  # one of EXCLUSIONS: it does not count now
    blocked: bool = False  # blocked by an external switch-off: it counts, and the cause is shown
    # Hours: the objective's day (its key and its start), the hours done, the minimum and the deadline.
    key: str = ""
    start: float | None = None
    done: float | None = None
    minimum: float | None = None
    deadline: float | None = None
    # Urgency: urgent now. Request: a request is active now.
    active: bool = False
    held: bool = False  # request: the load is on while requested
    # Urgency of a grid-feed load: it is available for surplus now (a car plugged in, the charger
    # in its surplus mode). False while it is not, or while that is not known: that time is not
    # time out of urgency.
    available: bool = True


@dataclass(frozen=True)
class LoadSample:
    """A load as the metrics see it in one cycle."""

    id: str
    name: str = ""
    order: tuple = ()  # place in the priority walk
    power_w: float | None = None  # what it draws; None: unknown
    managed: bool = False  # its power is SolarSplit's: it counts as a managed load
    room_w: float = 0  # W more it could have taken (avoidable spill)
    need_w: float = 0  # W of export it needs before it can take any of it
    blocked_w: float = 0  # the same, for a load blocked by an external switch-off (avoidable too)
    blocked_need_w: float = 0
    objective: ObjectiveSample | None = None
    reason: Reason | None = None  # the reason the entities show for it in this cycle
    regulated: bool = False  # it regulates itself (regulable, variable or grid feed): never switched
    allowance_w: float = 0  # W of import its grid allowance covers on purpose


@dataclass(frozen=True)
class CycleSample:
    """What one cycle measured."""

    time: float
    day: str  # local date
    slot: int  # 5-minute slot of the local day
    elapsed: float  # s since the previous cycle
    solar: bool  # solar production
    maintenance: bool  # a maintenance window is in force: nothing is measured
    export_w: float | None  # None: the grid is unknown
    import_w: float | None
    pv_w: float | None = None
    price: float | None = None  # buy less sell price now, per kWh; None: unknown
    safety_margin: float = 0  # W: export up to it is the margin at work, never avoidable
    loads: tuple[LoadSample, ...] = ()
    export_limited: bool = False  # the inverter's export is limited now (docs/export-control.md)
    curtailed_w: float | None = None  # W it is estimated to hold back; None: unknown, or not limited


def shown_reason(state: LoadState, decision: Decision) -> Reason:
    """The reason the entities show for a load: the settle time holds any change wanted."""
    reason = decision.reasons.get(state.id, decision.reason)
    if (
        decision.reason is Reason.SETTLING and state.id in decision.desired
        and decision.desired[state.id] != state.is_on
    ):
        return Reason.SETTLING
    return reason


def load_samples(states: list[LoadState], decision: Decision, cfg: EngineConfig) -> list[LoadSample]:
    """Turn the engine's inputs and its decision into what the metrics need, in the same order.

    Room to take more surplus:
    - A regulable load being regulated and not saturated: up to its maximum (or its
      element's power, when a peer says it).
    - A grid-feed load being told its grid and not saturated: up to its maximum; while
      it draws nothing, only once the export reaches its minimum.
    - A relay load that is off for one of `AVOIDABLE_REASONS`: its nominal power, once
      the export covers it with the margins the engine asks for.
    A load blocked by an external switch-off has the same room, in `blocked_w`: it is
    avoidable spill too, and counted apart as well.
    """
    samples = []
    for state in states:
        reason = shown_reason(state, decision)
        power = state.consumption if state.available else None
        room = need = blocked = blocked_need = 0.0
        saturated = state.id in decision.saturated
        relay_need = state.nominal_w + cfg.on_margin + cfg.safety_margin
        if (reg := state.regulator) is not None:
            top = reg.maximum if not state.rated_w or state.rated_w <= 0 else min(reg.maximum, state.rated_w)
            if reason in _REGULATING and state.controlled and not saturated:
                room = max(top - state.consumption, 0.0)
            elif reason is Reason.SWITCHED_OFF and reg.auto:
                blocked = top
        elif (feed := state.feed) is not None:
            if state.controlled and not saturated and (reason in _REGULATING or reason is Reason.NO_BUDGET):
                room = max(feed.maximum - state.consumption, 0.0)
                need = 0.0 if state.consumption > cfg.feed_idle else feed.minimum
        elif state.kind is LoadKind.RELAY and not state.is_on and state.nominal_w > 0:
            if reason in AVOIDABLE_REASONS:
                room, need = state.nominal_w, relay_need
            elif (
                reason is Reason.SWITCHED_OFF and not state.target_reached and state.eligible is True
                and state.in_season is True and state.global_ok is True
                and (not state.on_demand or state.request)
            ):
                blocked, blocked_need = state.nominal_w, relay_need
        samples.append(LoadSample(
            id=state.id, order=state.order, power_w=power, managed=state.controlled or state.filling or state.directed,
            room_w=room, need_w=need, blocked_w=blocked, blocked_need_w=blocked_need,
            reason=reason, regulated=state.kind is not LoadKind.RELAY,
            allowance_w=state.allowance_w if reg is not None and reg.auto and state.available else 0.0,
        ))
    return samples


def grid_cause(load: LoadSample) -> str:
    """Why a managed load takes grid energy now, its grid allowance apart."""
    if load.reason in _GRID_CAUSE_OF:
        return _GRID_CAUSE_OF[load.reason]
    return GRID_CAUSE_REGULATION if load.regulated else GRID_CAUSE_OTHER


def grid_split(imported: float, loads: list[LoadSample]) -> dict[str, float]:
    """W of grid the managed loads take, by cause: they add up to min(import, their power).

    The import is shared out in proportion to what each load draws, as the solar energy
    is. Of a load's share, what its grid allowance covers is that allowance's; the rest
    goes to the cause its reason gives.
    """
    power = sum(load.power_w for load in loads)
    causes: dict[str, float] = {}
    if power <= 0 or imported <= 0:
        return causes
    taken = min(imported, power)
    for load in loads:
        share = taken * load.power_w / power
        allowed = min(max(load.allowance_w, 0.0), share)
        for cause, watts in ((GRID_CAUSE_ALLOWANCE, allowed), (grid_cause(load), share - allowed)):
            if watts > 0:
                causes[cause] = causes.get(cause, 0.0) + watts
    return causes


def spill_cause(load: LoadSample) -> str:
    """Why a load that was free did not take the surplus it could have."""
    if load.reason in _SPILL_CAUSE_OF:
        return _SPILL_CAUSE_OF[load.reason]
    return SPILL_CAUSE_REGULATION if load.regulated else SPILL_CAUSE_OTHER


def spill_shares(
    export_w: float, loads: tuple[LoadSample, ...] | list[LoadSample], margin: float
) -> list[tuple[LoadSample, float, bool]]:
    """The W of the export each load could have taken: (load, W, whether it was blocked).

    Export up to the safety margin is the margin at work: never avoidable. Above it, the
    loads are walked in priority order and each one takes the export left up to its room,
    if that export reaches what it needs to start. What is left after them goes, the same
    way, to the loads blocked by an external switch-off.
    """
    if export_w <= margin:
        return []
    left = export_w
    walk = sorted(loads, key=lambda load: load.order)
    shares: list[tuple[LoadSample, float, bool]] = []
    for blocked, (room, need) in enumerate((("room_w", "need_w"), ("blocked_w", "blocked_need_w"))):
        for load in walk:
            if getattr(load, room) > 0 and left > 0 and left >= getattr(load, need):
                take = min(left, getattr(load, room))
                shares.append((load, take, bool(blocked)))
                left -= take
    return shares


def spill_split(
    export_w: float, loads: tuple[LoadSample, ...] | list[LoadSample], margin: float
) -> tuple[float, float]:
    """W of the export the loads that were free could have taken, and W the blocked ones could have.

    Both are avoidable spill; the second is the part due to a block (see `spill_shares`).
    """
    shares = spill_shares(export_w, loads, margin)
    return (
        sum(take for _, take, blocked in shares if not blocked),
        sum(take for _, take, blocked in shares if blocked),
    )


def ratio(part: float | None, whole: float | None) -> float | None:
    """part / whole in 0..1; None when it cannot be told."""
    if part is None or not whole or whole <= 0:
        return None
    return min(max(part / whole, 0.0), 1.0)


def solar_use(solar_used: float, spill_avoidable: float) -> float | None:
    """Share of the usable surplus that was used; None on a day without any."""
    return ratio(solar_used, solar_used + spill_avoidable)


def day_score(
    use: float | None, objectives: float | None, use_weight: float = 60, objectives_weight: float = 40
) -> float | None:
    """Weighted mean of the solar use and the objectives met; the one that is known when the other is not."""
    if use is None or objectives is None:
        return objectives if use is None else use
    total = use_weight + objectives_weight
    if total <= 0:
        return (use + objectives) / 2
    return (use * use_weight + objectives * objectives_weight) / total


def objectives_met(objectives: dict[str, dict[str, Any]], sun: bool = True) -> float | None:
    """Mean of the objectives that count today; None when no load has one.

    Before the day's first solar production there is nothing to judge yet: only a load
    whose hours are already under way (made from the grid before dawn, or met) counts.
    """
    values = [
        o["value"] for o in objectives.values()
        if o.get("counted") and o.get("value") is not None
        and (sun or (o.get("type") == OBJECTIVE_HOURS and o["value"] > 0))
    ]
    return sum(values) / len(values) if values else None


def _percent(value: float | None) -> float | None:
    return None if value is None else round(value * 100, 1)


def _kwh(value: float | None) -> float | None:
    return None if value is None else round(value, 3)


def _causes(causes: dict[str, float], order: list[str]) -> dict[str, float]:
    """Causes in kWh, in their fixed order: only the ones above 0."""
    return {cause: round(causes[cause], 3) for cause in order if round(causes.get(cause, 0.0), 3) > 0}


@dataclass
class LoadDay:
    """What a load added up today."""

    solar_kwh: float = 0.0  # solar energy it took
    sun_s: float = 0.0  # urgency: s with sun in which its objective counted
    urgent_s: float = 0.0  # ...of them, s it was urgent
    requested_s: float = 0.0  # request: s with sun it was requested
    held_s: float = 0.0  # ...of them, s it was on
    counted: bool = False  # its objective counted (the load was SolarSplit's) in a cycle with sun today


@dataclass
class Day:
    """Totals of one local day. Energies in kWh."""

    date: str = ""
    solar_used: float = 0.0
    grid_with_sun: float = 0.0
    spill_avoidable: float = 0.0
    spill_total: float = 0.0
    spill_while_blocked: float = 0.0
    curtailed: float = 0.0  # solar energy the inverter held back while its export was limited (estimated)
    production: float | None = None  # None: no PV reading yet
    savings: float | None = None  # None: no price yet
    measured_s: float = 0.0  # s integrated
    sun: bool = False  # a cycle with solar production was seen: the day can be scored
    loads: dict[str, LoadDay] = field(default_factory=dict)
    # `grid_with_sun` and `spill_avoidable` by cause (GRID_CAUSES, SPILL_CAUSES). A day that
    # started on a version without them only has the causes of what was measured since.
    grid_causes: dict[str, float] = field(default_factory=dict)
    spill_causes: dict[str, float] = field(default_factory=dict)


# A 5-minute slot: seconds measured, Wh exported, imported and avoidable, Wh and seconds
# of PV, Wh curtailed and seconds with the export limited; "l" holds the Wh of each load.
_EMPTY_SLOT = {"s": 0.0, "e": 0.0, "i": 0.0, "a": 0.0, "p": 0.0, "ps": 0.0, "c": 0.0, "x": 0.0}


def _restore(cls: type, data: Any) -> Any:
    """A dataclass from saved data, ignoring fields it no longer has."""
    return cls(**{k: v for k, v in (data or {}).items() if k in cls.__dataclass_fields__})


class Metrics:
    """The day's totals, the objectives, the last days and the 5-minute line."""

    def __init__(self, use_weight: float = 60, objectives_weight: float = 40) -> None:
        """Start empty; `restore` brings back what a previous run saved."""
        self.use_weight = use_weight
        self.objectives_weight = objectives_weight
        self.day = Day()
        self.names: dict[str, str] = {}
        # Latest objective of each load: {type, value (0..1), counted, excluded, blocked, final}.
        # `excluded` is why the load is not SolarSplit's now; it still counts if it was earlier today.
        self.objectives: dict[str, dict[str, Any]] = {}
        # Hours objectives whose deadline has passed: {load: {key, value, excluded, blocked, counted}}.
        self.final: dict[str, dict[str, Any]] = {}
        self.history: list[dict[str, Any]] = []  # summaries of the last days, oldest first
        self.lines: dict[str, dict[int, dict[str, Any]]] = {}  # {date: {slot: _EMPTY_SLOT and "l"}}

    # ------------------------------------------------------------------
    # One cycle
    # ------------------------------------------------------------------

    def record(self, sample: CycleSample) -> None:
        """Add one cycle."""
        if sample.day != self.day.date:
            self._new_day(sample.day)
        seconds = max(sample.elapsed, 0.0)
        kwh = seconds / 3_600_000  # W over the cycle to kWh
        for load in sample.loads:
            if load.name:
                self.names[load.id] = load.name
        if sample.solar:
            self.day.sun = True
        measuring = sample.solar and not sample.maintenance
        grid = sample.export_w is not None and sample.import_w is not None
        export = imported = avoidable = 0.0
        # What a limited inverter holds back is surplus too: the part a load could have
        # taken is avoidable spill, like an export; the rest is not.
        curtailed = max(sample.curtailed_w or 0.0, 0.0) if sample.export_limited else 0.0
        if grid:
            net = sample.export_w - sample.import_w
            export, imported = max(net, 0.0), max(-net, 0.0)
        if measuring and grid:
            day = self.day
            managed = [load for load in sample.loads if load.managed and load.power_w]
            power = sum(load.power_w for load in managed)
            solar = max(power - imported, 0.0)
            shares = spill_shares(export + curtailed, sample.loads, sample.safety_margin)
            avoidable = sum(take for _, take, held in shares if not held)
            blocked = sum(take for _, take, held in shares if held)
            for load, take, held in shares:
                cause = SPILL_CAUSE_BLOCKED if held else spill_cause(load)
                day.spill_causes[cause] = day.spill_causes.get(cause, 0.0) + take * kwh
            for cause, watts in grid_split(imported, managed).items():
                day.grid_causes[cause] = day.grid_causes.get(cause, 0.0) + watts * kwh
            day.curtailed += curtailed * kwh
            day.solar_used += solar * kwh
            day.grid_with_sun += min(imported, power) * kwh
            day.spill_total += export * kwh
            # What a blocked load could have taken is avoidable too, and counted apart as well.
            avoidable += blocked
            day.spill_avoidable += avoidable * kwh
            day.spill_while_blocked += blocked * kwh
            day.measured_s += seconds
            for load in managed:
                # The import is shared out in proportion to what each load draws.
                day.loads.setdefault(load.id, LoadDay()).solar_kwh += solar * load.power_w / power * kwh
            if sample.pv_w is not None:
                day.production = (day.production or 0.0) + max(sample.pv_w, 0.0) * kwh
            if sample.price is not None:
                day.savings = (day.savings or 0.0) + solar * kwh * sample.price
        self._objectives(sample, seconds if measuring else 0.0)
        if grid and not sample.maintenance and seconds > 0:
            self._slot(sample, seconds, export, imported, avoidable, curtailed if measuring else 0.0)

    def _objectives(self, sample: CycleSample, seconds: float) -> None:
        """Update every load's objective; `seconds` is the time with sun this cycle adds."""
        current: dict[str, dict[str, Any]] = {}
        for load in sample.loads:
            if (objective := load.objective) is None:
                self.final.pop(load.id, None)
                continue
            totals = self.day.loads.setdefault(load.id, LoadDay())
            excluded, blocked, final, value = objective.excluded, objective.blocked, False, None
            if objective.kind == OBJECTIVE_URGENCY and excluded is None and not objective.available:
                # Nothing to charge, or not known: this time is not time out of urgency, and a
                # load that was never available with sun today has no objective to count.
                excluded = EXCLUDED_NOT_AVAILABLE
            if excluded is None and sample.solar:
                totals.counted = True
            # A load that was SolarSplit's at some time with sun today counts with what it
            # has done, whatever it is now: only one that never was is left out.
            counted = excluded is None or totals.counted
            if objective.kind == OBJECTIVE_HOURS:
                deadline = objective.deadline
                # A deadline at or before the start of the objective's day is the one of the day
                # before: its entity (and most likely the hours) has not moved on to this day yet.
                stale = deadline is not None and objective.start is not None and deadline <= objective.start
                kept = self.final.get(load.id)
                if kept is not None and (
                    kept["key"] != objective.key  # that was another objective's day
                    # Closed, yet the deadline is still to come: it was closed with a deadline
                    # that was not this day's (until 0.12.0), or the deadline has been moved.
                    or (deadline is not None and not stale and sample.time < deadline)
                ):
                    del self.final[load.id]
                    kept = None
                if kept is not None:
                    value, excluded, final = kept["value"], kept["excluded"], True
                    blocked = bool(kept.get("blocked"))
                    # Saved before 0.11.0: it counted when it was not excluded at the deadline.
                    counted = bool(kept.get("counted", excluded is None))
                elif not objective.minimum or objective.minimum <= 0:
                    continue  # no minimum today (or not readable): no objective
                elif not stale:
                    value = ratio(objective.done, objective.minimum)
                    # Minimum hours that are met are met, whoever ran the load: a load that was
                    # never SolarSplit's today (a boost, a person) still counts once it has them.
                    if value is not None and value >= 1.0:
                        counted = True
                    if value is not None and deadline is not None and sample.time >= deadline:
                        self.final[load.id] = {
                            "key": objective.key, "value": value, "excluded": excluded, "blocked": blocked,
                            "counted": counted,
                        }
                        final = True
            elif objective.kind == OBJECTIVE_URGENCY:
                if excluded is None:
                    totals.sun_s += seconds
                    totals.urgent_s += seconds if objective.active else 0.0
                if totals.sun_s > 0:
                    value = 1.0 - min(totals.urgent_s / totals.sun_s, 1.0)
            elif objective.kind == OBJECTIVE_REQUEST:
                if excluded is None and objective.active:
                    totals.requested_s += seconds
                    totals.held_s += seconds if objective.held else 0.0
                if totals.requested_s > 0:
                    value = min(totals.held_s / totals.requested_s, 1.0)
            current[load.id] = {
                "type": objective.kind, "value": None if value is None else round(value, 4),
                "counted": counted and value is not None, "excluded": excluded, "blocked": blocked,
                "final": final,
            }
        self.objectives = current

    def _slot(
        self, sample: CycleSample, seconds: float, export: float, imported: float, avoidable: float,
        curtailed: float = 0.0,
    ) -> None:
        """Add the cycle to its 5-minute slot. Energies in Wh."""
        wh = seconds / 3600
        slot = self.lines.setdefault(sample.day, {}).setdefault(
            min(max(sample.slot, 0), SLOTS_PER_DAY - 1), {**_EMPTY_SLOT, "l": {}}
        )
        slot["s"] += seconds
        slot["e"] += export * wh
        slot["i"] += imported * wh
        slot["a"] += avoidable * wh
        slot["c"] += curtailed * wh
        if sample.export_limited:
            slot["x"] += seconds
        if sample.pv_w is not None:
            slot["p"] += max(sample.pv_w, 0.0) * wh
            slot["ps"] += seconds
        for load in sample.loads:
            if load.power_w:  # a load that draws nothing is left out: the line stays small
                slot["l"][load.id] = slot["l"].get(load.id, 0.0) + load.power_w * wh

    def _new_day(self, date: str) -> None:
        """Close the day into the history and start `date`. A day without solar production is not kept."""
        if self.day.date and self.day.sun:
            self.history = [*[d for d in self.history if d.get("date") != self.day.date], self.summary()]
            self.history = self.history[-HISTORY_DAYS:]
        self.day = Day(date=date)
        self.objectives = {}
        self._prune_lines(date)

    def _prune_lines(self, today: str) -> None:
        """Keep only the lines of today and of the last day before it that has one."""
        earlier = sorted(date for date in self.lines if date < today)
        for old in [*earlier[: -(LINE_DAYS - 1)], *[date for date in self.lines if date > today]]:
            del self.lines[old]

    # ------------------------------------------------------------------
    # What the entities and the websocket command show
    # ------------------------------------------------------------------

    @property
    def solar_use(self) -> float | None:
        """Today's solar use, 0..1."""
        return solar_use(self.day.solar_used, self.day.spill_avoidable)

    @property
    def objectives_met(self) -> float | None:
        """Today's objectives met, 0..1; before the first solar production, only hours already under way."""
        return objectives_met(self.objectives, self.day.sun)

    @property
    def day_score(self) -> float | None:
        """Today's score, 0..1; None until the day's first solar production."""
        if not self.day.sun:
            return None
        return day_score(self.solar_use, self.objectives_met, self.use_weight, self.objectives_weight)

    @property
    def grid_causes(self) -> dict[str, float]:
        """Today's grid with sun by cause, in kWh: only the causes above 0."""
        return _causes(self.day.grid_causes, GRID_CAUSES)

    @property
    def spill_causes(self) -> dict[str, float]:
        """Today's avoidable spill by cause, in kWh: only the causes above 0."""
        return _causes(self.day.spill_causes, SPILL_CAUSES)

    def average(self, key: str, digits: int = 1) -> float | None:
        """Mean of a value of the summaries over the days in the history that have it."""
        values = [day[key] for day in self.history if day.get(key) is not None]
        return round(sum(values) / len(values), digits) if values else None

    def load_breakdown(self) -> dict[str, dict[str, Any]]:
        """Per load, by name: the solar energy it took and its objective."""
        result = {}
        for load_id in sorted({*self.day.loads, *self.objectives}, key=lambda i: self.names.get(i, i)):
            totals = self.day.loads.get(load_id, LoadDay())
            objective = self.objectives.get(load_id)
            if objective is not None:
                objective = {**objective, "value": _percent(objective["value"])}
            result[self.names.get(load_id, load_id)] = {
                "solar_kwh": _kwh(totals.solar_kwh), "objective": objective,
            }
        return result

    def summary(self) -> dict[str, Any]:
        """Today in one record: energies in kWh, percentages 0..100."""
        day = self.day
        return {
            "date": day.date,
            "solar_used": _kwh(day.solar_used),
            "grid_with_sun": _kwh(day.grid_with_sun),
            "spill_avoidable": _kwh(day.spill_avoidable),
            "spill_total": _kwh(day.spill_total),
            "spill_while_blocked": _kwh(day.spill_while_blocked),
            "grid_with_sun_causes": self.grid_causes,
            "spill_avoidable_causes": self.spill_causes,
            "curtailed": _kwh(day.curtailed),
            "production": _kwh(day.production),
            "savings": None if day.savings is None else round(day.savings, 4),
            "solar_use": _percent(self.solar_use),
            "objectives_met": _percent(self.objectives_met),
            "day_score": _percent(self.day_score),
            "loads": self.load_breakdown(),
        }

    def summary_of(self, date: str) -> dict[str, Any] | None:
        """The summary of today or of a day in the history."""
        if date == self.day.date:
            return self.summary()
        return next((day for day in self.history if day.get("date") == date), None)

    def line(self, date: str) -> list[dict[str, Any] | None]:
        """The 5-minute line of a day: one entry per slot of the local day, None where nothing was measured.

        Slot `n` covers the local time from `n * 5` minutes after midnight. Powers are
        the mean W over the seconds measured in the slot. `loads` only has the loads
        that drew power in it.
        """
        slots = self.lines.get(date)
        if slots is None:
            return []
        result: list[dict[str, Any] | None] = [None] * SLOTS_PER_DAY
        for index, slot in slots.items():
            if not 0 <= index < SLOTS_PER_DAY or slot["s"] <= 0:
                continue
            mean = 3600 / slot["s"]
            result[index] = {
                "seconds": round(slot["s"]),
                "production": round(slot["p"] * 3600 / slot["ps"]) if slot["ps"] > 0 else None,
                "export": round(slot["e"] * mean),
                "import": round(slot["i"] * mean),
                "loads": {load_id: round(wh * mean) for load_id, wh in slot["l"].items()},
                "avoidable": slot["a"] * mean >= 1,
                "avoidable_spill": round(slot["a"] * mean),
                # Limited for at least half of what was measured; the mean W held back (estimated).
                "export_limited": slot["x"] * 2 >= slot["s"],
                "curtailed": round(slot["c"] * mean),
            }
        return result

    # ------------------------------------------------------------------
    # Saved across restarts
    # ------------------------------------------------------------------

    def as_dict(self) -> dict[str, Any]:
        """Everything to save."""
        return {
            "day": asdict(self.day),
            "names": dict(self.names),
            "objectives": self.objectives,
            "final": self.final,
            "history": self.history,
            "lines": {
                date: {
                    str(index): {
                        **{k: round(v, 3) for k, v in slot.items() if k != "l"},
                        "l": {load_id: round(wh, 3) for load_id, wh in slot["l"].items()},
                    }
                    for index, slot in slots.items()
                }
                for date, slots in self.lines.items()
            },
        }

    def restore(self, data: dict[str, Any] | None, today: str | None = None) -> None:
        """Bring back what `as_dict` saved.

        With `today` (the local date), a day saved on another date is closed into the history
        at once: nothing of it is ever shown as today's. Without it, the next cycle does that.
        """
        if not data:
            return
        day = dict(data.get("day") or {})
        loads = {load_id: _restore(LoadDay, saved) for load_id, saved in (day.pop("loads", None) or {}).items()}
        self.day = _restore(Day, day)
        self.day.loads = loads
        # Missing in a day saved by 0.15.2 and earlier: its causes start from here.
        self.day.grid_causes = dict(self.day.grid_causes or {})
        self.day.spill_causes = dict(self.day.spill_causes or {})
        if "sun" not in day:  # saved by 0.10.0: a day with something measured had solar production
            self.day.sun = self.day.measured_s > 0
        self.names = dict(data.get("names") or {})
        self.objectives = dict(data.get("objectives") or {})
        self.final = dict(data.get("final") or {})
        self.history = list(data.get("history") or [])[-HISTORY_DAYS:]
        self.lines = {
            date: {
                int(index): {**_EMPTY_SLOT, **slot, "l": dict(slot.get("l") or {})}
                for index, slot in slots.items()
            }
            for date, slots in (data.get("lines") or {}).items()
        }
        if today is not None and self.day.date and self.day.date != today:
            self._new_day(today)
