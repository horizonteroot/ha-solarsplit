"""Control engine: a pure function from measurements and load states to one decision.

It has no Home Assistant imports, so it can be tested, and replayed over real
days, with plain pytest. Times are seconds on any monotonic clock.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class LoadKind(StrEnum):
    """How the engine treats a load."""

    RELAY = "relay"  # switched on and off by the engine
    VARIABLE = "variable"  # regulated elsewhere while its variable entity is on; only its consumption counts
    REGULABLE = "regulable"  # regulates itself; the engine sets its power limit
    GRID_FEED = "grid_feed"  # regulates itself from the grid power it is told; the engine works that out


class Action(StrEnum):
    """What the engine asks for in a cycle."""

    NONE = "none"
    TURN_ON = "turn_on"
    TURN_OFF = "turn_off"


class Reason(StrEnum):
    """Why a load is in its desired state, or why the cycle did nothing.

    Codes, not text: the UI translates them.
    """

    PAUSED = "paused"
    GRID_UNKNOWN = "grid_unknown"  # a grid reading is missing or frozen: nothing is decided
    MODE_UNKNOWN = "mode_unknown"  # the zero-injection entity is not usable: nothing is decided
    SETTLING = "settling"
    STEADY = "steady"
    FITS = "fits"
    NO_BUDGET = "no_budget"
    WAITING_HIGHER = "waiting_higher"
    NOT_ELIGIBLE = "not_eligible"
    TARGET_REACHED = "target_reached"  # its daily target is met: not eligible until tomorrow
    MIN_ON_TIME = "min_on_time"
    MIN_OFF_TIME = "min_off_time"
    ON_DELAY = "on_delay"
    OFF_DELAY = "off_delay"
    MANUAL = "manual"
    UNMANAGED = "unmanaged"
    UNAVAILABLE = "unavailable"
    GLOBAL_CONDITION = "global_condition"
    GLOBAL_SHUTDOWN = "global_shutdown"
    VARIABLE = "variable"
    SWITCHED_OFF = "switched_off"  # switched off by something else: never switched back on
    GLOBAL_UNKNOWN = "global_unknown"
    CONDITION_UNKNOWN = "condition_unknown"
    EXTERNAL = "external"  # a regulable load outside its automatic mode: grid power, not ours
    FULL_POWER = "full_power"  # a regulable load with nothing ahead of it: limit at its maximum
    LIMITED = "limited"  # a regulable load limited to what the loads ahead of it leave
    WAITING_REQUEST = "waiting_request"  # an on-demand load nobody asked for: not eligible
    OUT_OF_SEASON = "out_of_season"  # the current season is not one of the load's
    SEASON_UNKNOWN = "season_unknown"  # the season entity is not usable: left as it is
    NO_SOLAR = "no_solar"  # no solar production: surplus management does not apply, left as it is
    GRID_FILL = "grid_fill"  # its minimum needs the grid: on in one of the cheapest hours planned
    GRID_FILL_NO_PRICE = "grid_fill_no_price"  # same, without prices: in the last hours before the deadline
    GRID_LIMIT = "grid_limit"  # grid fill would take the import over the contracted power less the margin
    MAINTENANCE = "maintenance"  # a maintenance window is in force: nothing is switched
    SOURCE_CHANGE = "source_change"  # the grid reading has just changed of sensor: nothing is switched yet
    GRID_FEED = "grid_feed"  # a grid-feed load with nothing reserved ahead of it: it is told the real grid
    GRID_FEED_RESERVED = "grid_feed_reserved"  # ...told the real grid plus what the loads ahead still take
    STARTING = "starting"  # just started: an input entity has no state yet, nothing is decided
    # Asked for by the integration that looks after the load (docs/coordination-protocol.md).
    SAFETY_STOP = "safety_stop"  # stopped for safety: off at once, never on until it is released
    RUN_REQUEST = "run_request"  # asked to run now: on whatever the surplus
    HOLD = "hold"  # asked not to be switched off for now
    GRID_FILL_URGENT = "grid_fill_urgent"  # its minimum is urgent and may use the grid now
    # The request that kept it on is over, and neither the sun nor the plan wants it on.
    REQUEST_END = "request_end"
    # A regulable load whose participant wants no sun for now: limit at its minimum, nothing reserved.
    OPT_OUT = "opt_out"


@dataclass(frozen=True)
class Measurements:
    """Grid readings, in W. All are positive or zero."""

    export_w: float  # smoothed
    import_w: float
    # The latest readings, unsmoothed, for what cannot wait for the smoothing window
    # (raising a limit that holds a load back). None: the smoothed ones stand in.
    export_now_w: float | None = None
    import_now_w: float | None = None

    @property
    def net_now(self) -> float:
        """Net export now (negative: import)."""
        if self.export_now_w is None or self.import_now_w is None:
            return self.export_w - self.import_w
        return self.export_now_w - self.import_now_w


@dataclass(frozen=True)
class EngineConfig:
    """Global tuning of the engine."""

    safety_margin: float = 100  # W
    on_margin: float = 100  # W, extra budget needed to switch a load on
    import_tolerance: float = 150  # W, deficit tolerated before switching a load off
    settle_time: float = 30  # s
    grid_limit: float | None = None  # W of import grid fill may reach (contracted power less margin)
    # A regulable load is saturated when it cannot take more: its output is at the top,
    # or surplus is still exported while it draws well below its limit (a thermostat
    # cut), for this long.
    saturation_output: float = 99  # %
    saturation_export: float = 150  # W
    saturation_time: float = 60  # s
    # A grid-feed load draws nothing below this (standby). It is saturated when it leaves
    # what its grid offers for this long: longer than its own smoothing and start delay.
    feed_idle: float = 50  # W
    feed_saturation_time: float = 180  # s
    # A regulable load whose peer says it takes heat, but that left the surplus it was
    # offered, counts as saturated this long at most before it is offered again.
    peer_retry: float = 600  # s


@dataclass(frozen=True)
class Regulator:
    """The power limit of a regulable load (for example a diverter's maximum power)."""

    auto: bool  # the device is in its automatic mode: its power is surplus, and ours to limit
    current: float  # W, limit the device has now
    minimum: float  # W
    maximum: float  # W
    threshold: float = 100  # W, smallest change worth writing (bounds are always written)
    interval: float = 30  # s, minimum time before lowering it again after a write
    written: float | None = None  # time of the last write
    lowered: bool = False  # SolarSplit set it below its maximum and has not restored it since
    output: float | None = None  # % of its output in use (a diverter's duty); None: not known


@dataclass(frozen=True)
class GridFeed:
    """What a grid-feed load can take (for example an EV charger that follows the grid power it reads)."""

    minimum: float  # W, it does not start with less
    maximum: float  # W


@dataclass(frozen=True)
class VirtualGrid:
    """The grid power a grid-feed load is told, in W: positive is import, negative is export."""

    real: float  # the latest grid reading, unsmoothed
    reserve: float = 0.0  # what the loads ahead of it can still take or need to start
    sources: tuple[tuple[str, float], ...] = ()  # (load ID, W) that reserve is made of
    # Import a regulable load makes with a grid allowance: it is not a lack of surplus, so
    # the load is not told about it.
    allowed: float = 0.0

    @property
    def virtual(self) -> float:
        """The real grid plus the reserve: the load only sees the surplus that is its own."""
        return self.real + self.reserve - self.allowed


@dataclass(frozen=True)
class LoadState:
    """A load as the engine sees it in one cycle."""

    id: str
    priority: int  # 1 = first
    nominal_w: float
    is_on: bool
    actual_w: float | None = None
    kind: LoadKind = LoadKind.RELAY
    managed: bool = True
    available: bool = True  # its entity reports a usable state
    manual: bool = False
    switched_off: bool = False  # something else switched it off (a safety cut): never switched on
    owned: bool = False  # SolarSplit switched it on (in shadow mode: assumed for loads that are on)
    # The global condition holds, or this load ignores it. None: its entity is not
    # usable, and the load is left as it is.
    global_ok: bool | None = True
    eligible: bool | None = True  # its usage condition holds; None: unknown, left as it is
    no_skip: bool = False  # only enters when every eligible load before it is on
    min_on: float = 0  # s
    min_off: float = 0  # s
    on_delay: float = 0  # s, the switch-on condition must hold this long
    off_delay: float = 0  # s, the switch-off condition must hold this long
    last_change: float | None = None  # time of the last on/off transition
    # Since when the switch-on / switch-off condition holds without interruption.
    # The engine computes them (Decision.on_since / off_since); the caller stores
    # them and passes them back in the next cycle.
    on_since: float | None = None
    off_since: float | None = None
    regulator: Regulator | None = None  # only for regulable loads
    feed: GridFeed | None = None  # only for grid-feed loads
    # Its consumption averaged over the smoothing window, sampled together with the grid
    # readings, so the budget smooths the whole surplus (grid plus loads) and not only the
    # grid. None: the consumption now stands in.
    average_w: float | None = None
    # Daily target: hours on today and hours wanted (None: no target). Once reached it
    # stays reached for the day: the caller stores it (Decision.target_reached) and
    # passes it back as `target_done`.
    hours_today: float | None = None
    target_hours: float | None = None
    target_done: bool = False
    # Season: the current season is one of the load's (or it has none). None: the
    # season entity is not usable, and the load is left as it is.
    in_season: bool | None = True
    # On demand: eligible only while a request is active (someone else switched it on,
    # and nobody else has switched it off since).
    on_demand: bool = False
    request: bool = False
    # While its request lasts, it goes ahead of an urgent load with the same priority
    # (somebody switched it on: a person wants it now).
    request_first: bool = False
    # Objective: minimum hours before a deadline. `min_pending` while it is not met and
    # the deadline has not passed; `min_priority` replaces the priority meanwhile, in any
    # hour with surplus for it (using the sun always means less grid later). The plan only
    # decides the hours of grid fill. `planned`: the plan counts on this hour (informative).
    min_pending: bool = False
    min_priority: int | None = None
    planned: bool = False
    # Urgency: while its entity is on, `urgency_priority` replaces every other priority.
    urgent: bool = False
    urgency_priority: int | None = None
    # The plan buys this hour from the grid to meet the minimum (GRID_FILL or
    # GRID_FILL_NO_PRICE); None otherwise. Only for relay loads.
    grid_fill: Reason | None = None
    saturated_since: float | None = None  # regulable or grid feed: since when it cannot take more
    saturated_w: float | None = None  # grid feed: the power it settled at once saturated
    # Regulable, from a cooperative peer that knows the load (the tank of a water heater):
    # whether it takes power if it is offered now (None: not known, so it is seen in the
    # surplus), and the power it draws at the most, when that is below its limit.
    accepts: bool | None = None
    rated_w: float | None = None
    # Solar production (the same for every load). Without it surplus management does not
    # apply: only loads SolarSplit switched on by surplus are managed (switched off when
    # the surplus is gone), and grid fill follows its plan. The rest are left alone.
    solar: bool = True
    # Requests of a cooperative participant for a relay load (docs/coordination-protocol.md).
    # `stop`: a safety stop, off at once and never on. `run`: on now, whatever the surplus.
    # `hold`: not switched off while it is on. Its power is then not surplus.
    stop: bool = False
    run: bool = False
    hold: bool = False
    # A run request or a hold ruled it while it was on, and neither the surplus nor the plan
    # has taken it since. The engine computes it (Decision.requested); the caller stores it
    # and passes it back in the next cycle.
    requested: bool = False
    # Its urgency is hot water at risk: first in the walk, whatever the priorities.
    hot_water: bool = False
    # Place among loads with the same priority in a cooperative session (lower goes first).
    rank: int = 0
    # Regulable, from a cooperative participant (docs/coordination-protocol.md).
    # `allowance_w`: a grid allowance in force, the W of import its plan takes from the grid
    # on purpose. That import is not a lack of surplus, and the limit leaves room for it.
    # `opt_out`: it wants no sun for now. Saturated at once, nothing reserved, limit at its
    # minimum, whatever the conditions of the load say.
    allowance_w: float = 0.0
    opt_out: bool = False

    @property
    def directed(self) -> bool:
        """Whether a participant's request rules this relay load now, instead of the surplus."""
        return (
            self.regulator is None and self.feed is None and self.managed and self.available
            and (self.stop or ((self.run or (self.hold and self.is_on)) and not self.switched_off and not self.manual))
        )

    @property
    def refusing(self) -> bool:
        """Whether a regulable load is held at its minimum because its participant wants no sun.

        Only a load SolarSplit limits (managed, readable, in its automatic mode), and only
        with solar production: without it SolarSplit does not act on a regulable load.
        """
        return (
            self.opt_out and self.regulator is not None and self.regulator.auto
            and self.managed and self.available and self.solar
        )

    def allowed(self, import_w: float, drawn_w: float) -> float:
        """W of the import that its grid allowance covers: never more than it imports or draws."""
        if self.allowance_w <= 0 or self.regulator is None or not self.regulator.auto or not self.available:
            return 0.0
        return max(min(self.allowance_w, import_w, drawn_w), 0.0)

    @property
    def released(self) -> bool:
        """Whether the request that kept it on is over with nothing else to keep it on.

        Without solar production the surplus decides nothing: a load SolarSplit switched on
        runs until its request ends, and is then switched off for that reason, never for
        lack of budget. With production, or in an hour of grid fill, it goes back to its plan.
        """
        return (
            self.requested and self.is_on and self.owned and self.kind is LoadKind.RELAY
            and self.managed and self.available and not self.manual and not self.switched_off
            and not self.solar and not self.filling and not self.directed
        )

    @property
    def night(self) -> bool:
        """Whether the no-production rule leaves this load as it is."""
        if self.solar or self.filling or self.directed:
            return False
        if self.regulator is not None or self.kind is LoadKind.VARIABLE:
            return True  # the water heater is TankWise's at night: its maximum back, nothing written
        if self.feed is not None:
            return True  # what a charger draws at night is its own schedule: it is told the real grid
        if self.on_demand and self.request:
            return True
        return not (self.is_on and self.owned)

    @property
    def effective_priority(self) -> int:
        """Priority in this cycle: urgency first, then the one until the minimum, then the normal one."""
        if self.urgent and self.urgency_priority is not None:
            return self.urgency_priority
        if self.min_pending and self.min_priority is not None:
            return self.min_priority
        return self.priority

    @property
    def plan_priority(self) -> int:
        """Order in which the plan serves the loads: the same as in the cycle."""
        return self.effective_priority

    @property
    def asked(self) -> bool:
        """An on-demand load somebody switched on that goes ahead of urgent loads on a tie."""
        return self.request_first and self.on_demand and self.request

    @property
    def order(self) -> tuple[bool, int, bool, bool, int, int, str]:
        """Place in the priority walk.

        Hot water at risk goes first. Then, on a tie, an on-demand load with *Before urgent
        loads* whose request is active goes first, then an urgent one, then the cooperative
        order, then the lower normal priority.
        """
        return (
            not (self.hot_water and self.urgent),
            self.effective_priority, not self.asked, not (self.urgent and self.urgency_priority is not None),
            self.rank, self.priority, self.id,
        )

    @property
    def filling(self) -> bool:
        """Whether it is a relay load the plan fills from the grid now: its power is not surplus."""
        return self.grid_fill is not None and self.kind is LoadKind.RELAY

    @property
    def consumption(self) -> float:
        """Power drawn now: measured if possible, else nominal while on."""
        if self.actual_w is not None:
            return max(self.actual_w, 0.0)
        if self.kind is not LoadKind.RELAY:
            return 0.0
        return self.nominal_w if self.is_on else 0.0

    @property
    def assigned_w(self) -> float:
        """Power it takes from the budget: averaged like the grid readings, if known."""
        return self.consumption if self.average_w is None else max(self.average_w, 0.0)

    @property
    def target_reached(self) -> bool:
        """Whether its daily target is met."""
        return self.target_done or (
            self.target_hours is not None and self.hours_today is not None and self.hours_today >= self.target_hours
        )

    @property
    def controlled(self) -> bool:
        """Whether the engine owns this load's power.

        Loads it does not own are left as they are, and their power is not reassigned.
        A load it switched on stays its own when the global condition fails, to switch it off.
        """
        return (
            self.managed and self.available and not self.manual and not self.switched_off
            and ((self.global_ok is True and self.eligible is not None) or self.shutdown)
            and (self.in_season is True or self.season_off or self.shutdown
                 or (self.in_season is False and self.regulator is not None))
            and (not self.on_demand or self.request or self.demand_off or self.season_off or self.shutdown)
            and (self.regulator is None or self.regulator.auto)
            # A grid-feed load that is not available for surplus draws grid power, not ours.
            and (self.feed is None or self.eligible is True)
            and not self.filling
            and not self.directed
            and not self.night
        )

    @property
    def shutdown(self) -> bool:
        """Whether the global condition failing means switching this load off."""
        return self.global_ok is False and self.owned and self.is_on and self.kind is LoadKind.RELAY

    @property
    def demand_off(self) -> bool:
        """Whether an on-demand load SolarSplit left on must go off: nobody asks for it."""
        return (
            self.on_demand and not self.request and self.owned and self.is_on and self.kind is LoadKind.RELAY
        )

    @property
    def season_off(self) -> bool:
        """Whether being out of season means switching this load off: only if SolarSplit switched it on."""
        return self.in_season is False and self.owned and self.is_on and self.kind is LoadKind.RELAY


@dataclass(frozen=True)
class Decision:
    """Outcome of one cycle: at most one action, plus the reason for every load."""

    budget: float | None  # None when the grid readings are unknown
    action: Action = Action.NONE
    load_id: str | None = None
    reason: Reason = Reason.STEADY
    desired: dict[str, bool] = field(default_factory=dict)
    reasons: dict[str, Reason] = field(default_factory=dict)
    on_since: dict[str, float] = field(default_factory=dict)  # loads whose switch-on condition holds
    off_since: dict[str, float] = field(default_factory=dict)  # loads whose switch-off condition holds
    limits: dict[str, float] = field(default_factory=dict)  # W, limit each regulable load should have
    writes: dict[str, float] = field(default_factory=dict)  # W, limits to write in this cycle
    target_reached: tuple[str, ...] = ()  # loads whose daily target is met
    # Regulable and grid-feed loads that cannot take more
    saturated_since: dict[str, float] = field(default_factory=dict)
    saturated: tuple[str, ...] = ()  # ...for the saturation time already
    feeds: dict[str, VirtualGrid] = field(default_factory=dict)  # grid each grid-feed load is told
    saturated_w: dict[str, float] = field(default_factory=dict)  # W a saturated grid-feed load settled at
    # Relay loads a request rules while on, or has just released without production
    requested: tuple[str, ...] = ()


def _since(previous: float | None, now: float) -> float:
    """Start of the current uninterrupted run of a condition that holds now."""
    return now if previous is None else previous


def _limit_writes(
    now: float, loads: list[LoadState], limits: dict[str, float],
    meas: Measurements | None = None, cfg: EngineConfig | None = None, saturated: tuple[str, ...] = (),
) -> dict[str, float]:
    """Limits worth writing now, so the device is not flooded.

    A target is written when it moves by the threshold or reaches a bound. Lowering
    it waits the interval after the last write. Raising it does not wait while
    surplus is exported now: the limit is what holds the load back, unless the load
    is saturated (it cannot take more, for example a thermostat cut), and then the
    rise waits the interval too. A regulable load SolarSplit no longer limits
    (paused, not managed, outside its automatic mode…) gets its maximum back at
    once, but only if SolarSplit lowered it.
    """
    exporting = meas is not None and cfg is not None and meas.net_now > cfg.saturation_export
    writes: dict[str, float] = {}
    for load in loads:
        if (reg := load.regulator) is None or not load.available:
            continue
        if (target := limits.get(load.id)) is None:
            if reg.lowered and reg.current < reg.maximum:
                writes[load.id] = reg.maximum
            continue
        change = abs(target - reg.current)
        bound = target in (reg.minimum, reg.maximum)
        if change < 1 or (change < reg.threshold and not bound):
            continue
        held_back = target > reg.current and exporting and load.id not in saturated
        if reg.written is not None and now - reg.written < reg.interval and not held_back:
            continue
        writes[load.id] = target
    return writes


def _directed(
    loads: list[LoadState], meas: Measurements | None, cfg: EngineConfig
) -> tuple[dict[str, bool], dict[str, Reason]]:
    """What the participants' requests ask of their loads, whatever the surplus.

    A safety stop switches the load off and keeps it off. A run request switches it on,
    and a hold keeps it on, unless the import would go over the grid limit. A request that
    ended without solar production switches the load off: that needs no grid reading either.
    """
    desired: dict[str, bool] = {}
    reasons: dict[str, Reason] = {}
    for load in loads:
        if load.released:
            desired[load.id], reasons[load.id] = False, Reason.REQUEST_END
            continue
        if not load.directed:
            continue
        if load.stop:
            desired[load.id], reasons[load.id] = False, Reason.SAFETY_STOP
            continue
        extra = 0.0 if load.is_on else load.nominal_w
        if cfg.grid_limit is not None and meas is not None and meas.import_w + extra > cfg.grid_limit:
            desired[load.id], reasons[load.id] = False, Reason.GRID_LIMIT
        else:
            desired[load.id], reasons[load.id] = True, Reason.RUN_REQUEST if load.run else Reason.HOLD
    return desired, reasons


def _opted(loads: list[LoadState]) -> dict[str, float]:
    """The limit of every regulable load whose participant wants no sun: its minimum."""
    return {load.id: load.regulator.minimum for load in loads if load.refusing and load.regulator is not None}


def _direct_action(
    now: float, by_id: dict[str, LoadState], desired: dict[str, bool], reasons: dict[str, Reason],
    hold: Reason | None,
) -> tuple[Action, str, Reason] | None:
    """The switch a request needs now, ahead of everything the surplus decides.

    A safety stop waits for nothing: no minimum on time, no delay, no settle time, no
    maintenance hold. A run request waits for the minimum off time of the load only, and
    the switch-off at its end, or over the power limit, for the minimum on time only.
    """
    for load_id in sorted(desired):
        if reasons[load_id] is Reason.SAFETY_STOP and by_id[load_id].is_on:
            return Action.TURN_OFF, load_id, Reason.SAFETY_STOP
    if hold is not None:
        return None
    for load_id in sorted(desired):
        load = by_id[load_id]
        since = float("inf") if load.last_change is None else now - load.last_change
        if reasons[load_id] in (Reason.GRID_LIMIT, Reason.REQUEST_END) and load.is_on:
            if since < load.min_on:
                reasons[load_id] = Reason.MIN_ON_TIME
                continue
            return Action.TURN_OFF, load_id, reasons[load_id]
        if reasons[load_id] is Reason.RUN_REQUEST and not load.is_on:
            if since < load.min_off:
                reasons[load_id] = Reason.MIN_OFF_TIME
                continue
            return Action.TURN_ON, load_id, Reason.RUN_REQUEST
    return None


def _requested(loads: list[LoadState]) -> tuple[str, ...]:
    """Relay loads that are on because of a request: one rules them, or ended with nothing to take them.

    The mark ends when the load is off, and when the surplus (solar production) or the
    plan (an hour of grid fill) takes the load over.
    """
    return tuple(sorted(
        load.id for load in loads
        if load.is_on and load.kind is LoadKind.RELAY and (
            (load.directed and not load.stop)
            or (load.requested and not load.solar and not load.filling)
        )
    ))


def compute_budget(meas: Measurements | None, loads: list[LoadState], cfg: EngineConfig) -> float | None:
    """Power available to hand out, counting what controlled loads already use."""
    if meas is None:
        return None
    assigned = sum(load.assigned_w for load in loads if load.controlled)
    return meas.export_w - meas.import_w + assigned - cfg.safety_margin


def decide(
    now: float,
    meas: Measurements | None,
    loads: list[LoadState],
    cfg: EngineConfig,
    last_action: float | None = None,
    active: bool = True,
    pause_reason: Reason = Reason.PAUSED,
    hold: Reason | None = None,
    direct: bool = True,
) -> Decision:
    """Run one control cycle.

    `meas` is None when a grid reading is missing or frozen: the cycle decides
    nothing and every delay mark resets, since nobody saw the condition hold.

    With `hold` (a maintenance window, a grid reading that has just changed of
    sensor) the cycle works out everything as usual, limits included, but no load
    is switched on or off, whatever the cause (surplus, grid fill, global
    shutdown, a run request or its end, the power limit), in any mode, and every
    delay mark resets: the delays start again afterwards. Only a safety stop, which
    protects the device itself, is carried out.

    With `direct`, the requests of the participants (a safety stop, a run, a hold) are
    carried out whatever the surplus, also when the cycle is not active (the export is
    limited) or the grid is unknown. Without it (the master switch is off) they are not.
    The same goes for a regulable load whose participant wants no sun: its limit goes to
    its minimum in every cycle that carries out requests.
    """
    budget = compute_budget(meas, loads, cfg)
    by_id = {load.id: load for load in loads}
    requested = _requested(loads)
    desired, reasons = _directed(loads, meas, cfg) if direct else ({}, {})
    if not active or budget is None:
        opted = _opted(loads) if direct else {}
        reasons.update(dict.fromkeys(opted, Reason.OPT_OUT))
        if not active:
            base, writes = pause_reason, _limit_writes(now, loads, opted)
        else:
            # Giving back the limit of a load SolarSplit no longer limits needs no grid reading,
            # and neither does closing the one of a load that wants no sun.
            released = [
                load for load in loads
                if load.regulator and (not load.managed or not load.regulator.auto or load.id in opted)
            ]
            base, writes = Reason.GRID_UNKNOWN, _limit_writes(now, released, opted)
        if not desired:
            return Decision(
                budget, reason=base, reasons=reasons, limits=opted, writes=writes, requested=requested,
                saturated=tuple(sorted(opted)),
            )
        act = _direct_action(now, by_id, desired, reasons, hold)
        if act is None and hold is not None:
            # The window holds a switch a request asked for: the cycle says so.
            held = _direct_action(now, by_id, desired, dict(reasons), None)
            if held is not None:
                reasons[held[1]] = base = hold
        if act is None:
            return Decision(
                budget, reason=base, desired=desired, reasons=reasons, limits=opted, writes=writes,
                requested=requested, saturated=tuple(sorted(opted)),
            )
        return Decision(
            budget, act[0], act[1], act[2], desired, reasons, limits=opted, writes=writes, requested=requested,
            saturated=tuple(sorted(opted)),
        )

    limits: dict[str, float] = {}
    remaining = budget
    gap = False  # an eligible relay load before this one was left off
    # A load before this one that regulates itself (variable or regulable) uses part of the
    # budget. Relay loads ahead do not count: the budget already includes what a regulable
    # load draws, so they switch on all the same, and the device gives way within seconds.
    claimed = False
    # What the loads walked so far claim beyond what they draw now: (load ID, W). It is the
    # surplus a grid-feed load behind them must not take, so its grid is the real one plus this.
    ahead: list[tuple[str, float]] = []
    feeds: dict[str, VirtualGrid] = {}
    # Import that a grid allowance covers (the smoothed one, and the latest for a grid-feed
    # load): it is not a lack of surplus. A load that is on is not switched off for it, and a
    # grid-feed load is not told about it; nothing is switched on with it. The power of a
    # regulable load the engine owns is in the budget, import included, so only the loads
    # behind it need this. One it does not own takes that import from everybody's budget.
    import_now = max(-meas.net_now, 0.0)
    slack = sum(load.allowed(meas.import_w, load.assigned_w) for load in loads if not load.controlled)
    slack_now = sum(load.allowed(import_now, load.consumption) for load in loads if not load.controlled)

    # What every load walked takes from the budget, for the surplus of this instant (`surplus_now`).
    claims: dict[str, float] = {}

    def claim(load: LoadState, power: float) -> None:
        """Take `power` from what is left; what the load does not draw yet is reserved for it."""
        nonlocal remaining
        remaining -= power
        claims[load.id] = power
        if (extra := power - load.assigned_w) >= 1:
            ahead.append((load.id, extra))

    def order(load: LoadState) -> tuple[bool, int, bool, bool, int, int, str]:
        return load.order

    saturated_since: dict[str, float] = {}
    saturated: list[str] = []
    saturated_w: dict[str, float] = {}
    fed = [load for load in loads if load.feed is not None and load.controlled]  # grid-feed loads drawing surplus
    walk = sorted(loads, key=order)
    for load in walk:
        if load.id in desired and (load.directed or load.released):
            continue  # a participant's request rules it, or has just ended: decided above, outside the budget
        if not load.managed:
            reasons[load.id] = Reason.UNMANAGED
            continue
        if not load.available:
            reasons[load.id] = Reason.UNAVAILABLE
            continue
        if load.switched_off:
            reasons[load.id] = Reason.SWITCHED_OFF
            continue
        if load.regulator is not None and not load.regulator.auto:
            reasons[load.id] = Reason.EXTERNAL
            continue
        if load.manual:
            reasons[load.id] = Reason.MANUAL
            continue
        if load.refusing:
            # Its participant wants no sun: saturated at once and nothing reserved, ahead of
            # the global condition, the season and the usage condition of the load, which
            # would otherwise leave its limit alone and let the sun in.
            limits[load.id], reasons[load.id] = load.regulator.minimum, Reason.OPT_OUT
            saturated.append(load.id)
            if load.controlled:
                claim(load, load.assigned_w)  # what it still draws until the limit takes effect
                claimed = claimed or load.consumption > 0
            continue
        if load.released:
            # Its request is over and there is no production: off because the request ended,
            # whatever the budget says. The surplus decides nothing at night.
            desired[load.id] = False
            reasons[load.id] = Reason.REQUEST_END
            continue
        if load.shutdown:
            desired[load.id] = False
            reasons[load.id] = Reason.GLOBAL_SHUTDOWN
            continue
        if load.global_ok is None:
            reasons[load.id] = Reason.GLOBAL_UNKNOWN
            continue
        if not load.global_ok:
            reasons[load.id] = Reason.GLOBAL_CONDITION
            continue
        if load.in_season is None:
            reasons[load.id] = Reason.SEASON_UNKNOWN
            continue
        if not load.in_season and load.regulator is None:
            if load.season_off:
                desired[load.id] = False
            reasons[load.id] = Reason.OUT_OF_SEASON
            continue
        if load.eligible is None:
            reasons[load.id] = Reason.CONDITION_UNKNOWN
            continue
        if load.night:
            # Nothing is switched on by surplus and nothing someone else switched on is switched
            # off; a regulable load gets its maximum back (it is not limited).
            reasons[load.id] = Reason.NO_SOLAR
            continue
        if load.on_demand and not load.request and load.regulator is None:
            if load.demand_off:
                desired[load.id] = False
            reasons[load.id] = Reason.WAITING_REQUEST
            continue
        if load.kind is LoadKind.VARIABLE:
            remaining -= load.assigned_w
            claims[load.id] = load.assigned_w
            claimed = claimed or load.consumption > 0
            reasons[load.id] = Reason.VARIABLE
            continue
        if (reg := load.regulator) is not None:
            # Its consumption is in the budget, so `remaining` is what it may take.
            if not load.in_season:
                limits[load.id], reasons[load.id] = reg.minimum, Reason.OUT_OF_SEASON
            elif not load.eligible:
                limits[load.id], reasons[load.id] = reg.minimum, Reason.NOT_ELIGIBLE
            elif load.target_reached:
                limits[load.id], reasons[load.id] = reg.minimum, Reason.TARGET_REACHED
            elif claimed:
                limits[load.id] = min(max(remaining, reg.minimum), reg.maximum)
                reasons[load.id] = Reason.LIMITED if limits[load.id] < reg.maximum else Reason.FULL_POWER
            else:
                limits[load.id], reasons[load.id] = reg.maximum, Reason.FULL_POWER
            if load.allowance_w > 0:
                # A grid allowance: the limit is the sun it is given plus the import its plan
                # takes from the grid, so the limit does not hold that import back.
                limits[load.id] = min(limits[load.id] + load.allowance_w, reg.maximum)
                if reasons[load.id] is Reason.LIMITED and limits[load.id] >= reg.maximum:
                    reasons[load.id] = Reason.FULL_POWER
                if load.controlled:
                    slack += load.allowed(meas.import_w, load.assigned_w)
                    slack_now += load.allowed(import_now, load.consumption)
            # Until it is saturated it claims what it could take up to its limit: a load
            # behind it does not start with that. Saturated, only what it draws.
            unused = meas.export_w - meas.import_w > cfg.saturation_export
            # While it draws nothing (a thermostat cut), what a grid-feed load behind it draws
            # is surplus it left too: taken by that load, it is no longer exported, and without
            # this the heater would stop being saturated the moment the load used the surplus.
            behind = sum(other.consumption for other in fed if other.order > load.order)
            left = load.consumption <= cfg.feed_idle and meas.export_w - meas.import_w + behind > cfg.saturation_export
            # The most it draws: its limit, or its element's power when that is lower.
            rated = load.rated_w if load.rated_w and load.rated_w > 0 else None
            top = reg.current if rated is None else min(reg.current, rated)
            short = load.consumption < top - reg.threshold
            at_top = reg.output is not None and reg.output >= cfg.saturation_output
            if load.accepts is None:
                # Nobody says: seen in the surplus. The rule above cannot tell a thermostat
                # that closed again, so the load only gets its place back once it draws.
                marked = at_top or ((unused or left) and short)
            elif load.accepts:
                # It takes heat: it keeps its claim even drawing nothing, so a grid-feed
                # load behind gives the surplus back. Only surplus really exported counts
                # against it, and then for a while: after it, it is offered again.
                age = None if load.saturated_since is None else now - load.saturated_since
                held = left and age is not None and cfg.saturation_time <= age < cfg.saturation_time + cfg.peer_retry
                marked = at_top or ((unused or held) and short)
            else:
                marked = False  # it takes none: saturated at once, and no mark to outlive it
            if marked:
                saturated_since[load.id] = _since(load.saturated_since, now)
            if load.accepts is False or (
                load.id in saturated_since and now - saturated_since[load.id] >= cfg.saturation_time
            ):
                saturated.append(load.id)
                claim(load, load.assigned_w)
            else:
                room = limits[load.id] if rated is None else min(limits[load.id], rated)
                claim(load, max(load.assigned_w, min(max(remaining, 0.0), room)))
            claimed = claimed or load.consumption > 0
            continue
        if (feed := load.feed) is not None:
            # Never switched and never written: it follows the grid power it is told, which is
            # the real one plus what the loads ahead of it still claim.
            if not load.eligible:
                reasons[load.id] = Reason.NOT_ELIGIBLE
                continue
            reserve = sum(watts for _, watts in ahead)
            feeds[load.id] = VirtualGrid(-meas.net_now, reserve, tuple(ahead), min(slack_now, import_now))
            drawing = load.consumption > cfg.feed_idle
            if not drawing and remaining < feed.minimum:
                # It cannot start with what is left: nothing is kept for it.
                reasons[load.id] = Reason.NO_BUDGET
                continue
            reasons[load.id] = Reason.GRID_FEED_RESERVED if reserve >= 1 else Reason.GRID_FEED
            # Saturated: its grid has offered it more for a while (its minimum, if it is not
            # drawing) and it has not taken it: a full battery, a car that limits itself, no car.
            # It then stays saturated at the power it settled at, so the loads behind it are not
            # switched back and forth with the surplus it leaves. It stops being saturated when
            # it falls below that power with nothing left on offer: the surplus dropped, and it
            # goes ahead of the loads behind it again.
            offered = meas.export_w - meas.import_w - reserve
            refuses = offered > (cfg.saturation_export if drawing else feed.minimum)
            since, level = load.saturated_since, load.saturated_w
            full = since is not None and now - since >= cfg.feed_saturation_time
            if full and not refuses and level is not None and load.consumption < level - cfg.saturation_export:
                since, full = None, False
            if not full:
                since = _since(since, now) if refuses else None
                full = since is not None and now - since >= cfg.feed_saturation_time
            if since is not None:
                saturated_since[load.id] = since
            if full:
                saturated.append(load.id)
                # The power it settled at: what it draws while it leaves surplus, and never less
                # than it has drawn since (it may grow by itself with what the loads behind leave).
                saturated_w[load.id] = load.consumption if refuses or level is None else max(level, load.consumption)
                claim(load, load.assigned_w)
            else:
                # Like a regulable load that is not saturated: what it draws and what it could
                # still take up to its maximum, so a load behind it does not start with that.
                claim(load, max(load.assigned_w, min(max(remaining, 0.0), feed.maximum)))
            claimed = claimed or drawing or not full
            continue
        if not load.eligible:
            desired[load.id] = False
            reasons[load.id] = Reason.NOT_ELIGIBLE
            continue
        if load.target_reached:
            desired[load.id] = False
            reasons[load.id] = Reason.TARGET_REACHED
            continue
        if load.filling:
            # Deliberate, from the plan: no budget, no skipping rule. Its power is not in
            # the budget, so it takes nothing from the loads behind it.
            fill_w = 0.0 if load.is_on else load.nominal_w
            if cfg.grid_limit is not None and meas.import_w + fill_w > cfg.grid_limit:
                desired[load.id], reasons[load.id] = False, Reason.GRID_LIMIT
            else:
                desired[load.id], reasons[load.id] = True, load.grid_fill
            continue
        if gap and load.no_skip:
            desired[load.id] = False
            reasons[load.id] = Reason.WAITING_HIGHER
            continue
        if load.is_on:
            power = load.assigned_w
            fits = remaining + slack + cfg.import_tolerance >= power
        else:
            power = load.nominal_w
            fits = remaining >= power + cfg.on_margin
        desired[load.id] = fits
        if fits:
            # A load about to be switched on draws nothing yet: its power is reserved.
            claim(load, power)
            reasons[load.id] = Reason.FITS
        else:
            reasons[load.id] = Reason.NO_BUDGET
            gap = True

    reached = tuple(sorted(i for i, reason in reasons.items() if reason is Reason.TARGET_REACHED))
    offs = sorted(
        (by_id[i] for i, on in desired.items() if not on and by_id[i].is_on),
        key=lambda load: (-load.effective_priority, load.id),
    )
    ons = sorted((by_id[i] for i, on in desired.items() if on and not by_id[i].is_on), key=order)
    # A load missing from these dicts does not meet the condition: its mark resets.
    on_since = {load.id: _since(load.on_since, now) for load in ons}
    off_since = {load.id: _since(load.off_since, now) for load in offs}
    if hold is not None:
        for load in (*offs, *ons):
            if reasons[load.id] is not Reason.SAFETY_STOP:  # a safety stop waits for nothing
                reasons[load.id] = hold
        on_since, off_since = {}, {}

    def surplus_now(load: LoadState) -> float | None:
        """The surplus this instant that is left for a relay load about to be switched on.

        The budget is smoothed, so it lags behind a surplus that has just gone. This is the
        same sum with the latest readings: the net export, plus what the loads the engine
        owns draw now, less the safety margin and what the loads ahead take or reserve (for
        each one, the larger of what this walk gives it and what it draws now). None
        without the latest readings: the smoothed budget decides alone.
        """
        if meas.export_now_w is None or meas.import_now_w is None:
            return None
        left = meas.net_now + sum(other.consumption for other in loads if other.controlled) - cfg.safety_margin
        for other in walk:
            if other.id == load.id:
                break
            left -= max(claims.get(other.id, 0.0), other.consumption if other.controlled else 0.0)
        return left

    def result(action: Action = Action.NONE, load_id: str | None = None,
               reason: Reason = Reason.STEADY) -> Decision:
        return Decision(
            budget, action, load_id, reason, desired, reasons, on_since, off_since,
            limits, _limit_writes(now, loads, limits, meas, cfg, tuple(saturated)), reached, saturated_since,
            tuple(sorted(saturated)), feeds, saturated_w, requested,
        )

    if (act := _direct_action(now, by_id, desired, reasons, hold)) is not None:
        return result(*act)
    if hold is not None:
        return result(reason=hold)
    if not offs and not ons:
        return result()
    if last_action is not None and now - last_action < cfg.settle_time:
        return result(reason=Reason.SETTLING)

    # Switch-offs first; never switch on while a needed switch-off is blocked.
    action = Action.TURN_OFF if offs else Action.TURN_ON
    for load in offs or ons:
        since = float("inf") if load.last_change is None else now - load.last_change
        if action is Action.TURN_OFF:
            if since < load.min_on:
                reasons[load.id] = Reason.MIN_ON_TIME
                continue
            # A global shutdown or the end of the season is deliberate, not a passing
            # cloud: no off delay, but the minimum on time still protects compressors.
            deliberate = load.shutdown or load.season_off or reasons[load.id] in (
                Reason.GRID_LIMIT, Reason.REQUEST_END
            )
            if not deliberate and now - off_since[load.id] < load.off_delay:
                reasons[load.id] = Reason.OFF_DELAY
                continue
        else:
            if since < load.min_off:
                reasons[load.id] = Reason.MIN_OFF_TIME
                continue
            deliberate = load.grid_fill is not None or reasons[load.id] is Reason.RUN_REQUEST
            if not deliberate and now - on_since[load.id] < load.on_delay:
                reasons[load.id] = Reason.ON_DELAY
                continue
            # A brake for this cycle only: the surplus of this instant must cover the load
            # too (its power, without the on margin). The load keeps its mark, its reserve
            # and its place: it goes on in the next cycle if the surplus is back, without
            # waiting again, and the smoothed budget drops the mark if it is really gone.
            if not deliberate and (instant := surplus_now(load)) is not None and instant < load.nominal_w:
                reasons[load.id] = Reason.ON_DELAY
                continue
        return result(action, load.id, reasons[load.id])
    return result()
