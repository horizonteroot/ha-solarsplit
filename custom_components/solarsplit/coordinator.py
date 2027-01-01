"""Control loop: reads Home Assistant, runs the engine, stores its marks and, outside shadow mode, acts.

The coordinator never decides. It turns entity states into engine inputs, keeps
the data that must survive between cycles, and executes the engine's action.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections import deque
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import CONF_NAME, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CoreState, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_AUTO_MANAGE,
    CONF_AUTO_STATE,
    CONF_BACKUP_GRID_SENSOR,
    CONF_BACKUP_GRID_SIGN,
    CONF_BASE_LOAD,
    CONF_BUY_PRICE_SENSOR,
    CONF_CIRCUIT_SENSOR,
    CONF_CLEAR_BLOCK,
    CONF_CONDITION_ENTITY,
    CONF_CONDITION_STATE,
    CONF_CONTRACTED_POWER,
    CONF_COOPERATIVE_MODE,
    CONF_COOPERATIVE_ORDER,
    CONF_CYCLE_INTERVAL,
    CONF_DAY_START,
    CONF_DEADLINE,
    CONF_DEADLINE_ENTITY,
    CONF_EXPORT_ACTUATOR,
    CONF_EXPORT_CONDITION,
    CONF_EXPORT_CONFIRM_ENTITY,
    CONF_EXPORT_CONFIRM_FREE,
    CONF_EXPORT_CONFIRM_TIMEOUT,
    CONF_EXPORT_DEADBAND,
    CONF_EXPORT_FREE_VALUE,
    CONF_EXPORT_LIMIT_SCRIPT,
    CONF_EXPORT_LIMITED_VALUE,
    CONF_EXPORT_MEASURE_INTERVAL,
    CONF_EXPORT_MEASURE_TIME,
    CONF_EXPORT_MIN_POWER,
    CONF_EXPORT_MODE,
    CONF_EXPORT_NUMBER,
    CONF_EXPORT_PERCENT_MAX,
    CONF_EXPORT_PERCENT_MIN,
    CONF_EXPORT_PRICE_THRESHOLD,
    CONF_EXPORT_RELEASE_SCRIPT,
    CONF_EXPORT_SENSOR,
    CONF_EXPORT_STEP,
    CONF_EXPORT_SWITCH,
    CONF_EXPORT_TARGET,
    CONF_EXPORT_USE_CURTAILED,
    CONF_EXPORT_WAIT,
    CONF_FEED_AVAILABLE_ENTITY,
    CONF_FEED_AVAILABLE_STATE,
    CONF_FEED_INTERVAL,
    CONF_FEED_MAX_CURRENT,
    CONF_FEED_MAX_POWER,
    CONF_FEED_MIN_CURRENT,
    CONF_FEED_MIN_POWER,
    CONF_FEED_RETAIN,
    CONF_FEED_TOPIC,
    CONF_FEED_VOLTAGE,
    CONF_FEED_VOLTAGE_SENSOR,
    CONF_FORECAST_CORRECTION,
    CONF_FORECAST_ENTRIES,
    CONF_GLOBAL_CONDITION,
    CONF_GRID_DIFFERENCE_NOTICE,
    CONF_GRID_MARGIN,
    CONF_GRID_SENSOR,
    CONF_GRID_SIGN,
    CONF_HOLD_MAX,
    CONF_HOURS_SENSOR,
    CONF_HVAC_MODE,
    CONF_IMPORT_SENSOR,
    CONF_IMPORT_TOLERANCE,
    CONF_LIMIT_ENTITY,
    CONF_LIMIT_INTERVAL,
    CONF_LIMIT_MAX,
    CONF_LIMIT_MIN,
    CONF_LIMIT_THRESHOLD,
    CONF_LOAD_ENTITY,
    CONF_LOAD_TYPE,
    CONF_MAINTENANCE_ENTITY,
    CONF_MAINTENANCE_MARGIN,
    CONF_MANAGE_AT,
    CONF_MIN_ENTITY,
    CONF_MIN_HOURS,
    CONF_MIN_OFF,
    CONF_MIN_ON,
    CONF_MIN_PRIORITY,
    CONF_MODE_ENTITY,
    CONF_NO_SKIP,
    CONF_NOMINAL_POWER,
    CONF_OFF_DELAY,
    CONF_ON_DELAY,
    CONF_ON_DEMAND,
    CONF_ON_MARGIN,
    CONF_OUTPUT_ENTITY,
    CONF_POWER_SENSOR,
    CONF_PRIORITY,
    CONF_PV_SENSOR,
    CONF_REQUEST_FIRST,
    CONF_RESPECT_GLOBAL,
    CONF_RESPECT_MANUAL,
    CONF_SAFETY_MARGIN,
    CONF_SCORE_OBJECTIVES_WEIGHT,
    CONF_SCORE_USE_WEIGHT,
    CONF_SEASON_ENTITY,
    CONF_SEASONS,
    CONF_SELL_PRICE_SENSOR,
    CONF_SETTLE_TIME,
    CONF_SHADOW_MODE,
    CONF_SMOOTHING_WINDOW,
    CONF_SOLAR_ENTITY,
    CONF_SOLAR_OFF_DELAY,
    CONF_SOLAR_ON_DELAY,
    CONF_SOLAR_THRESHOLD,
    CONF_STALE_TIMEOUT,
    CONF_STOP_NOTICE,
    CONF_TARGET_ENTITY,
    CONF_TARGET_HOURS,
    CONF_URGENCY_ENTITY,
    CONF_URGENCY_PRIORITY,
    CONF_VARIABLE_ENTITY,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    CONF_ZERO_INJECTION_ENTITY,
    DOMAIN,
    EXPORT_ACTUATOR_NUMBER_PERCENT,
    EXPORT_ACTUATOR_NUMBER_W,
    EXPORT_ACTUATOR_SCRIPTS,
    EXPORT_MODE_FOLLOW,
    EXPORT_MODE_MANAGE,
    EXPORT_MODE_OFF,
    GRID_SIGN_EXPORT_NEGATIVE,
    GRID_SOURCE_BACKUP,
    GRID_SOURCE_NONE,
    GRID_SOURCE_PRIMARY,
    LOAD_TYPE_GRID_FEED,
    LOAD_TYPE_REGULABLE,
    LOAD_TYPE_RELAY,
    MQTT_DOMAIN,
    ORDER_REGULABLE_FIRST,
    SOLAR_HYSTERESIS,
)
from .coordination import (
    DATA_CAPABILITIES,
    KIND_HOT_WATER,
    MESSAGE_CAPACITY_NOW,
    MESSAGE_GRID_ALLOWANCE,
    MESSAGE_HOLD,
    MESSAGE_LOAD_NEED,
    MESSAGE_LOAD_PLAN,
    MESSAGE_LOAD_STATE,
    MESSAGE_POWER_MARGIN,
    MESSAGE_REQUEST_RESULT,
    MESSAGE_RUN_REQUEST,
    MESSAGE_SAFETY_STOP,
    MESSAGE_SOLAR_ALLOCATION,
    MESSAGE_SOLAR_OPT_OUT,
    MESSAGE_SOLAR_STATE,
    MESSAGE_STOP_NOTICE,
    MESSAGE_SURPLUS_FORECAST,
    MESSAGE_URGENCY,
    PROFILE_REGULABLE,
    PROFILE_SWITCHED,
    SEED_DOMAINS,
    URGENCY_CRITICAL,
    Coordination,
    Session,
)
from .engine import (
    Action,
    Decision,
    EngineConfig,
    GridFeed,
    LoadKind,
    LoadState,
    Measurements,
    Reason,
    Regulator,
    decide,
)
from .export_control import (
    CAUSE_ACTUATOR,
    CAUSE_DECISION,
    CAUSE_NO_SOLAR,
    CAUSE_PAUSED,
    CAUSE_STOP,
    CONFIRM_FREE,
    CONFIRM_LIMITED,
    CONFIRM_UNKNOWN,
    PHASE_FREE,
    PHASE_LIMITED,
    PHASE_MEASURING,
    PHASE_RELEASING,
    REASON_FOLLOW,
    REASON_NONE,
    REASON_RELEASING,
    RELEASE_CONFIRMED,
    RELEASE_RETRY,
    RELEASE_UNKNOWN,
    SELECT_AUTO,
    SELECTS,
    ForecastFactor,
    ManageConfig,
    ManageInput,
    ManageOutput,
    ManageState,
    PendingRelease,
    ProbeConfig,
    ProbeState,
    SuspectState,
    confirmation,
    curtailment,
    forecast_power,
    manage_step,
    probe_reset,
    probe_step,
    release_step,
    suspect_match,
    suspect_step,
)
from .forecast import async_read_forecast, period_start_core
from .forecast_correction import HourlyCorrection
from .learning import AFTER_END, BEFORE, KEEP, Change, CircuitLearner, learned_power
from .loads import (
    CLIMATE,
    async_set_limit,
    async_switch_load,
    climate_settings,
    entity_has_state,
    entity_is_on,
    load_is_on,
    read_hours,
    read_number,
    read_watts,
)
from .maintenance import UPTIME_BOOT, UPTIME_SECONDS, Device, MaintenanceTracker, Window
from .meter_compare import MeterDifference, signed
from .metrics import (
    EXCLUDED_MANUAL,
    EXCLUDED_OUT_OF_SEASON,
    EXCLUDED_PAUSED,
    EXCLUDED_UNMANAGED,
    OBJECTIVE_HOURS,
    OBJECTIVE_REQUEST,
    OBJECTIVE_URGENCY,
    SLOT_MINUTES,
    CycleSample,
    Metrics,
    ObjectiveSample,
    load_samples,
    spill_split,
)
from .planner import (
    HourlyProfile,
    Plan,
    Request,
    Reserve,
    Slot,
    expected_surplus,
    plan,
    reserved_surplus,
)
from .settings import config_snapshot, get_settings, load_settings
from .solar import SolarTracker

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
# The memory is written when something that matters changes (a load switches, the day or
# an objective changes, a block starts or ends) and otherwise every this many seconds, if
# anything changed. Never every cycle: Home Assistant puts a delayed write off each time
# another one is asked for before it runs, so asking every 5 s meant never writing.
MEMORY_SAVE_INTERVAL = 300
MARKS_MAX_GAP = 120  # s, delay marks older than this gap are dropped on restore
FORECAST_REFRESH = 300  # s between two reads of the solar forecast
FORECAST_WAIT = 900  # s after the start without grid fill while the forecast has not arrived
STARTUP_WAIT = 60  # s after the start, at the most, waiting for the input entities to have a state
# Coordination data messages (docs/coordination-protocol.md): how often each one goes
# out at least, and the changes that send it earlier (at most once a minute).
SEND_EVERY_HEARTBEAT = timedelta(seconds=60)
SEND_EVERY_QUARTER = timedelta(minutes=15)
SEND_EVERY_HOUR = timedelta(hours=1)
ALLOCATION_CHANGE = 50  # W
FORECAST_CHANGE = 100  # W in any hour
MARGIN_CHANGE = 200  # W
ASSIGNED_STEP = 5  # W: smaller changes of the assigned power are not published (0 W always is)
FEED_SLACK = 0.5  # s a virtual grid may go out early, so a cycle that runs a little soon still publishes
# After Manage is switched back on, a switch-off of the load within this time is still part of
# the handover (whoever had the load gives it back and stops it in the same instant, in
# either order): the state is adopted, it is not an external switch-off.
ADOPT_WINDOW = 10  # s
ISSUE_MQTT = "mqtt_missing"  # a grid-feed load cannot publish: the MQTT integration is not set up
ISSUE_SWITCHED_OFF = "load_switched_off"  # a load is blocked because something else switched it off
ISSUE_SWITCHED_OFF_KEPT = "load_switched_off_kept"  # the same, when the block does not end at the day change
ISSUE_SAFETY_STOP = "load_safety_stop"  # a load is stopped for safety by the integration that looks after it
ISSUE_GRID_DIFFERENCE = "grid_meter_difference"  # the main and the backup grid meters do not agree
ISSUE_EXPORT_ESTIMATE = "export_no_estimate"  # follow mode cannot estimate the curtailment: it only pauses
ISSUE_EXPORT_ACTUATOR = "export_actuator_failed"  # the export actuator did not do what it was told
ISSUE_EXPORT_RELEASE = "export_release_unconfirmed"  # released, and the inverter still shows the limit
ISSUE_EXPORT_CONFIRM = "export_confirmation_unknown"  # released, and the confirmation entity says nothing
ISSUE_EXPORT_FOREIGN = "export_limited_by_other"  # limited, and SolarSplit did not limit it
ISSUE_EXPORT_SUSPECTED = "export_limit_suspected"  # no confirmation entity, and it looks limited
EXPORT_ISSUES = (
    ISSUE_EXPORT_ESTIMATE, ISSUE_EXPORT_ACTUATOR, ISSUE_EXPORT_RELEASE, ISSUE_EXPORT_CONFIRM,
    ISSUE_EXPORT_FOREIGN, ISSUE_EXPORT_SUSPECTED,
)
EXPORT_RETRY = 300  # s without limiting after the export actuator failed
EXPORT_STOP_WAIT = 5.0  # s the shutdown waits for what the release started (an automation, a script)
EXPORT_STOP_POLL = 0.25  # s between two looks at the confirmation entity during that wait
EXPORT_PULSE_GAP = 5.0  # s between the two halves of a pulse, so what the first one started ends
EXPORT_ABSORBING = 50.0  # W above which a regulable or grid-feed load is taking surplus
EXPORT_VERIFY = 60  # s a switch or a number may take to show what was written to it

# Requests of a cooperative participant (docs/coordination-protocol.md).
RUN_FROST = "frost"  # an installation safety run: it does not give way to hot water
POLICY_GRID_ALLOWED = "grid_allowed"  # an urgent minimum may use the grid now, not only its cheapest hours
ALLOWANCE_MIN = 50.0  # W: a grid allowance the house's power limit leaves less than this for is not worth it
PLAN_CHANGE = 60  # s the expected stop must move for the plan to be sent again
# Why SolarSplit does not switch a load now (`load_state`), and so rejects its requests.
NOT_SHADOW = "shadow"
NOT_PAUSED = "paused"
NOT_UNMANAGED = "unmanaged"
NOT_UNAVAILABLE = "unavailable"
NOT_BLOCKED = "blocked"
NOT_MANUAL = "manual"
END_COMPLETED = "completed"
END_CANCELLED = "cancelled"
END_RELEASED = "released"
END_EXPIRED = "expired"
END_ACKNOWLEDGED = "acknowledged"
END_GRID_LIMIT = "grid_limit"
END_HOT_WATER = "water_heater_priority"
END_SAFETY_STOP = "safety_stop"

MODE_NORMAL = "normal"
MODE_ZERO_INJECTION = "zero_injection"  # the inverter's export is limited (docs/export-control.md)
MODE_PAUSED = "paused"
MODE_NO_SOLAR = "no_solar"  # no solar production: only SolarSplit's own loads and grid fill are managed
MODE_STARTING = "starting"  # just started: waiting for the input entities to have a state
MODES = [MODE_NORMAL, MODE_ZERO_INJECTION, MODE_PAUSED, MODE_NO_SOLAR, MODE_STARTING]

LOAD_ON = "on"
LOAD_OFF = "off"
LOAD_WAITING = "waiting"  # a change is wanted but a timing rule holds it
LOAD_BLOCKED = "blocked"  # off, and not allowed to start even with surplus
LOAD_MANUAL = "manual"
LOAD_UNMANAGED = "unmanaged"
LOAD_UNAVAILABLE = "unavailable"
LOAD_EXTERNAL = "external"  # a regulable load outside its automatic mode
LOAD_STARTING = "starting"  # SolarSplit has just started and decides nothing yet
LOAD_STATES = [
    LOAD_ON, LOAD_OFF, LOAD_WAITING, LOAD_BLOCKED, LOAD_MANUAL, LOAD_UNMANAGED, LOAD_UNAVAILABLE, LOAD_EXTERNAL,
    LOAD_STARTING,
]

# Reasons that keep a load off whatever the surplus. Lack of surplus (no_budget,
# waiting_higher, grid_limit) is not one of them: such a load is just off.
_BLOCKING = (
    Reason.NOT_ELIGIBLE, Reason.GLOBAL_CONDITION, Reason.GLOBAL_UNKNOWN, Reason.CONDITION_UNKNOWN,
    Reason.SWITCHED_OFF, Reason.TARGET_REACHED, Reason.WAITING_REQUEST, Reason.OUT_OF_SEASON,
    Reason.SEASON_UNKNOWN, Reason.SAFETY_STOP,
)
_STATE_FOR = {
    Reason.MANUAL: LOAD_MANUAL,
    Reason.UNMANAGED: LOAD_UNMANAGED,
    Reason.UNAVAILABLE: LOAD_UNAVAILABLE,
    Reason.EXTERNAL: LOAD_EXTERNAL,
}


def _next_time(clock: str) -> float:
    """Timestamp of the next local occurrence of a time of day ("HH:MM[:SS]")."""
    return _occurrence(clock, dt_util.now(), after=True).timestamp()


def _occurrence(clock: str, moment: datetime, after: bool) -> datetime:
    """The first local occurrence of a time of day after `moment`, or the last one at or before it."""
    parsed = dt_util.parse_time(clock) or dt_util.parse_time("00:00:00")
    local = dt_util.as_local(moment)
    found = local.replace(hour=parsed.hour, minute=parsed.minute, second=parsed.second, microsecond=0)
    if after and found <= local:
        found += timedelta(days=1)
    elif not after and found > local:
        found -= timedelta(days=1)
    return found


def _price_now(state: State | None, hour: datetime) -> float | None:
    """Price of the current local hour: its hourly attribute or, without it, the sensor's state."""
    price, _ = _price_at(state, hour, hour.date())
    if price is not None or state is None:
        return price
    try:
        return float(state.state)
    except (TypeError, ValueError):
        return None


def _clock(timestamp: float) -> str:
    """A local date and time for a text the user reads."""
    return dt_util.as_local(dt_util.utc_from_timestamp(timestamp)).strftime("%Y-%m-%d %H:%M")


def _in_window(hour: datetime, start: str, end: str) -> bool:
    """Whether a local hour starts inside a daily window (which may cross midnight)."""
    first, last = dt_util.parse_time(start), dt_util.parse_time(end)
    if first is None or last is None:
        return False
    clock = hour.time()
    return first <= clock < last if first <= last else clock >= first or clock < last


def _price_at(state: State | None, hour: datetime, today: date) -> tuple[float | None, bool]:
    """Price of a local hour from the attributes of a price sensor, and whether it is estimated.

    Today's prices are `price_HHh`; tomorrow's, `price_next_day_HHh` when published.
    Until then, and for any later day, the same hour of today is the estimate.
    """
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None, False
    key = f"price_{hour.hour:02d}h"
    estimated = hour.date() != today
    if hour.date() == today + timedelta(days=1) and f"price_next_day_{hour.hour:02d}h" in state.attributes:
        key, estimated = f"price_next_day_{hour.hour:02d}h", False
    try:
        return float(state.attributes[key]), estimated
    except (KeyError, TypeError, ValueError):
        return None, False


def _timestamp(value: Any) -> float | None:
    """A time of a message (ISO 8601) as a timestamp; None if it is not one."""
    if not isinstance(value, str) or (moment := dt_util.parse_datetime(value)) is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt_util.get_default_time_zone())
    return moment.timestamp()


def _iso(timestamp: float | None) -> str | None:
    """A timestamp as a local ISO 8601 time for a message."""
    if timestamp is None:
        return None
    return dt_util.as_local(dt_util.utc_from_timestamp(timestamp)).replace(microsecond=0).isoformat()


def _number_of(value: Any) -> float | None:
    """A number of a message; None if it is not one."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


@dataclass
class RunRequest:
    """A participant asked for the load to run now."""

    id: str
    reason: str
    until: float
    session: str  # the participant's entry ID
    ends: str = END_COMPLETED  # what is said when `until` comes: completed, or expired


@dataclass
class Hold:
    """A participant asked for the load not to be switched off."""

    id: str
    until: float
    session: str
    reason: str | None = None


@dataclass
class GridAllowance:
    """A regulable participant's plan takes this import from the grid on purpose, for now."""

    id: str
    asked: float  # W it asked for
    watts: float  # W accepted: less when the house's power limit trims it
    until: float
    session: str


@dataclass
class OptOut:
    """A regulable participant wants no sun for now."""

    reason: str | None
    until: float | None  # None: until it says otherwise
    session: str


@dataclass
class LoadRequests:
    """The requests in force for one load. Not saved: the participant sends them again."""

    runs: dict[str, RunRequest] = field(default_factory=dict)
    holds: dict[str, Hold] = field(default_factory=dict)
    noticed: float | None = None  # the stop the last notice was about

    def running(self, now: float) -> bool:
        """Whether a run request is active."""
        return any(run.until > now for run in self.runs.values())

    def holding(self, now: float) -> float | None:
        """Until when the load is held; None without a hold."""
        return max((hold.until for hold in self.holds.values() if hold.until > now), default=None)


def _deadline_from(state: State | None, day_start: datetime) -> float | None:
    """Deadline from an entity: a date and time as it is, or a time of day after the day's start."""
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    if (moment := dt_util.parse_datetime(state.state)) is not None:
        return dt_util.as_local(moment).timestamp() if moment.tzinfo else moment.replace(
            tzinfo=dt_util.get_default_time_zone()
        ).timestamp()
    if dt_util.parse_time(state.state) is None:
        return None
    return _occurrence(state.state, day_start, after=True).timestamp()


@dataclass(frozen=True)
class LoadConfig:
    """A load's configuration, from its subentry."""

    id: str  # subentry id
    name: str
    entity_id: str
    nominal_w: float
    power_sensor: str | None
    priority: int
    no_skip: bool
    on_delay: float  # s
    off_delay: float  # s
    min_on: float  # s
    min_off: float  # s
    respect_global: bool
    condition_entity: str | None
    condition_state: str
    respect_manual: bool
    hvac_mode: str
    variable_entity: str | None
    regulable: bool = False
    limit_entity: str | None = None
    mode_entity: str | None = None
    auto_state: str = ""
    limit_min: float = 0  # W
    limit_max: float = 0  # W
    limit_threshold: float = 0  # W
    limit_interval: float = 0  # s
    output_entity: str | None = None  # % of its output in use (the diverter's duty)
    hours_sensor: str | None = None  # hours on today; None: SolarSplit's own count
    target_entity: str | None = None  # hours wanted per day, read every cycle
    target_hours: float = 0  # h, fixed target when there is no target entity; 0 = none
    on_demand: bool = False  # eligible only while a request is active (replaces respect_manual)
    auto_manage: bool = False  # Manage switches back on when the load goes off, or at manage_at
    request_first: bool = False  # on demand: while requested, ahead of an urgent load on a tie
    manage_at: str = "00:00:00"  # local time
    seasons: tuple[str, ...] = ()  # options of the season entity; empty = all year
    circuit_sensor: str | None = None  # power of its circuit: its power is learned from the jumps
    urgency_entity: str | None = None  # while on, the load uses urgency_priority
    urgency_priority: int = 1
    min_hours: float = 0  # h guaranteed before the deadline (relay loads); 0 = no minimum
    min_entity: str | None = None  # minimum hours, read every cycle
    day_start: str = "00:00:00"  # local time at which the objective's day starts
    deadline: str | None = None  # local time; None: the end of the objective's day
    deadline_entity: str | None = None  # input_datetime, time or timestamp sensor
    min_priority: int = 0  # priority while the minimum is not met; 0 = the normal one
    window_start: str | None = None  # preferred window for grid fill
    window_end: str | None = None
    grid_feed: bool = False  # it regulates itself from the grid power SolarSplit publishes for it
    feed_topic: str = ""  # MQTT topic of that grid power
    feed_retain: bool = False
    feed_interval: float = 0  # s between two publications
    feed_min_power: float = 0  # W below which it does not start; 0: from the current
    feed_min_current: float = 0  # A
    feed_max_power: float = 0  # W; 0: from the current
    feed_max_current: float = 0  # A
    feed_voltage: float = 0  # V
    feed_voltage_sensor: str | None = None
    available_entity: str | None = None  # it can take surplus while this entity has the state below
    available_state: str = ""
    clear_block: bool = True  # the external-off block ends when the objective's day changes
    hold_max: float = 3600  # s, the longest hold a cooperative participant gets
    stop_notice: float = 300  # s before a foreseen stop a cooperative participant is told

    @classmethod
    def from_subentry(cls, subentry: ConfigSubentry) -> LoadConfig:
        """Build from a load subentry."""
        s = load_settings(subentry)
        relay = s[CONF_LOAD_TYPE] == LOAD_TYPE_RELAY
        feed = s[CONF_LOAD_TYPE] == LOAD_TYPE_GRID_FEED
        return cls(
            id=subentry.subentry_id,
            name=s.get(CONF_NAME) or subentry.title,
            # A grid-feed load has nothing to switch: no entity, and no nominal power.
            entity_id="" if feed else s[CONF_LOAD_ENTITY],
            nominal_w=float(s[CONF_NOMINAL_POWER] or 0),
            power_sensor=s[CONF_POWER_SENSOR],
            priority=int(s[CONF_PRIORITY]),
            no_skip=s[CONF_NO_SKIP],
            on_delay=float(s[CONF_ON_DELAY]),
            off_delay=float(s[CONF_OFF_DELAY]),
            min_on=float(s[CONF_MIN_ON]) * 60,
            min_off=float(s[CONF_MIN_OFF]) * 60,
            respect_global=s[CONF_RESPECT_GLOBAL],
            condition_entity=s[CONF_CONDITION_ENTITY],
            condition_state=s[CONF_CONDITION_STATE],
            respect_manual=s[CONF_RESPECT_MANUAL],
            hvac_mode=s[CONF_HVAC_MODE],
            variable_entity=None if feed else s[CONF_VARIABLE_ENTITY],
            regulable=s[CONF_LOAD_TYPE] == LOAD_TYPE_REGULABLE,
            limit_entity=s[CONF_LIMIT_ENTITY],
            mode_entity=s[CONF_MODE_ENTITY],
            auto_state=s[CONF_AUTO_STATE],
            limit_min=float(s[CONF_LIMIT_MIN]),
            limit_max=float(s[CONF_LIMIT_MAX]),
            limit_threshold=float(s[CONF_LIMIT_THRESHOLD]),
            limit_interval=float(s[CONF_LIMIT_INTERVAL]),
            output_entity=s[CONF_OUTPUT_ENTITY],
            hours_sensor=s[CONF_HOURS_SENSOR],
            # A grid-feed load cannot be stopped: a maximum of hours makes no sense for it.
            target_entity=None if feed else s[CONF_TARGET_ENTITY],
            target_hours=0 if feed else float(s[CONF_TARGET_HOURS]),
            # Only a relay load is switched: requests make no sense for the others.
            on_demand=bool(s[CONF_ON_DEMAND]) and relay,
            auto_manage=bool(s[CONF_AUTO_MANAGE]),
            request_first=bool(s[CONF_REQUEST_FIRST]) and bool(s[CONF_ON_DEMAND]) and relay,
            manage_at=s[CONF_MANAGE_AT] or "00:00:00",
            seasons=tuple(s[CONF_SEASONS] or ()),
            circuit_sensor=None if feed else s[CONF_CIRCUIT_SENSOR],
            urgency_entity=s[CONF_URGENCY_ENTITY],
            urgency_priority=int(s[CONF_URGENCY_PRIORITY]),
            # Only a relay load is switched: SolarSplit cannot guarantee the others hours.
            min_hours=float(s[CONF_MIN_HOURS] or 0) if relay else 0,
            min_entity=s[CONF_MIN_ENTITY] if relay else None,
            day_start=s[CONF_DAY_START] or "00:00:00",
            deadline=s[CONF_DEADLINE] or None,
            deadline_entity=s[CONF_DEADLINE_ENTITY],
            min_priority=int(s[CONF_MIN_PRIORITY] or 0),
            window_start=s[CONF_WINDOW_START] or None,
            window_end=s[CONF_WINDOW_END] or None,
            grid_feed=feed,
            feed_topic=s[CONF_FEED_TOPIC] or "",
            feed_retain=bool(s[CONF_FEED_RETAIN]),
            feed_interval=float(s[CONF_FEED_INTERVAL]),
            feed_min_power=float(s[CONF_FEED_MIN_POWER] or 0),
            feed_min_current=float(s[CONF_FEED_MIN_CURRENT] or 0),
            feed_max_power=float(s[CONF_FEED_MAX_POWER] or 0),
            feed_max_current=float(s[CONF_FEED_MAX_CURRENT] or 0),
            feed_voltage=float(s[CONF_FEED_VOLTAGE] or 0),
            feed_voltage_sensor=s[CONF_FEED_VOLTAGE_SENSOR],
            available_entity=s[CONF_FEED_AVAILABLE_ENTITY],
            available_state=s[CONF_FEED_AVAILABLE_STATE],
            clear_block=bool(s[CONF_CLEAR_BLOCK]),
            hold_max=float(s[CONF_HOLD_MAX]) * 60,
            stop_notice=float(s[CONF_STOP_NOTICE]) * 60,
        )

    @property
    def is_climate(self) -> bool:
        """Whether the load is a climate entity."""
        return self.entity_id.startswith(f"{CLIMATE}.")

    @property
    def has_target(self) -> bool:
        """Whether the load has a daily target."""
        return self.target_entity is not None or self.target_hours > 0

    @property
    def has_minimum(self) -> bool:
        """Whether the load has a minimum to meet before a deadline."""
        return self.min_entity is not None or self.min_hours > 0

    @property
    def switched(self) -> bool:
        """Whether SolarSplit switches the load itself (not a regulable nor a grid-feed load)."""
        return not self.regulable and not self.grid_feed


@dataclass
class LoadMemory:
    """What the coordinator remembers about a load between cycles, and across restarts."""

    managed: bool = True
    on_since: float | None = None
    off_since: float | None = None
    commanded: bool | None = None  # last state SolarSplit set; None = never, or adopted
    last_seen: bool | None = None  # last usable on/off state observed
    last_change: float | None = None  # time of the last on/off transition observed
    switched_off: bool = False  # switched off by something else; cleared when it is on again
    limit_written: float | None = None  # regulable: time SolarSplit last wrote the limit
    lowered: bool = False  # regulable: SolarSplit set the limit below the maximum
    today: str | None = None  # local date the counters below refer to
    on_today: float = 0  # s on today in finished runs; the current run is added by on_time()
    target_done: str | None = None  # start of the objective's day in which its maximum was reached
    day_start: float | None = None  # start of the objective's day the counter below refers to
    day_on: float = 0  # s on since day_start in finished runs; the current run is added by day_time()
    request: bool = False  # on demand: someone else switched it on and nobody else switched it off
    request_settings: dict[str, Any] | None = None  # climate: what that person set, restored on switch-on
    night_on: bool = False  # switched on by something else without solar production: manual once it returns
    on_with_sun: bool = True  # it last went on with solar production (shadow mode: assumed ours only then)
    gap_since: float | None = None  # its entity is unusable since then, while it was on: not counted
    rearm_at: float | None = None  # Manage switches back on at this time (auto manage)
    learned: list[float] = field(default_factory=list)  # W, last jumps of its circuit when it switched
    learned_at: float | None = None  # time of the change of the last valid measurement
    saturated_since: float | None = None  # regulable or grid feed: since when it cannot take more
    saturated_w: float | None = None  # grid feed: the power it settled at once saturated
    solar_today: float = 0  # kWh of surplus it took today (regulable: told to TankWise)
    blocked_since: float | None = None  # time of the switch-off that set `switched_off`
    managed_since: float | None = None  # time Manage was last switched back on
    adopting: bool = False  # just included again: the next state seen is adopted, never a switch-off
    # A safety stop asked by the integration that looks after the load: its reason, the
    # domain that asked and when. Kept until that integration releases it or the user
    # acknowledges it, across restarts and outside a cooperative session.
    stopped: str | None = None
    stopped_by: str | None = None
    stopped_at: float | None = None
    # A participant's request kept it on, and neither the surplus nor the plan has taken it since
    requested: bool = False

    def new_day(self, today: str, day_start: float | None = None, midnight: float | None = None) -> None:
        """Reset the day's counters when the local date, or the objective's day, changes.

        The first time (a memory saved before objectives had their own day), an objective
        day that starts at midnight takes today's hours so far.
        """
        if self.today != today:
            self.today, self.on_today, self.solar_today = today, 0.0, 0.0
        if day_start is not None and self.day_start != day_start:
            first = self.day_start is None and day_start == midnight
            self.day_start, self.day_on = day_start, self.on_today if first else 0.0

    def _running(self, now: float, since: float) -> float:
        """Seconds of the current run since `since` at the latest."""
        return max(now - max(self.last_change, since), 0.0) if self.last_seen and self.last_change else 0.0

    def on_time(self, now: float, midnight: float) -> float:
        """Seconds on today, counting the current run since midnight at the latest."""
        return self.on_today + self._running(now, midnight)

    def day_time(self, now: float) -> float:
        """Seconds on in the objective's day, counting the current run since its start at the latest."""
        return self.day_on + self._running(now, self.day_start or 0.0)

    def observe(
        self, is_on: bool | None, state: State | None, detect_off: bool, midnight: float = 0,
        on_demand: bool = False, solar: bool = True, now: float | None = None,
        since: float | None = None,
    ) -> None:
        """Track on/off transitions with our own clock, which survives restarts.

        Home Assistant resets `last_changed` on restart; ours keeps the real time of
        the last transition as long as the load is still in the state we last saw.
        With `detect_off`, a switch-off SolarSplit did not order (a safety cut, a
        person, an automation) marks the load as switched off until it is on again.
        An on-demand load instead starts a request when something else switches it on
        (or it is first seen on) and ends it when something else switches it off; a
        switch-off ordered by SolarSplit keeps the request. A load switched on by
        something else without solar production is remembered (`night_on`) until it is off.
        A switch-off that happened before `since` (the time the load was included again,
        plus the handover window) is never one of those: nobody was managing the load then.
        """
        if is_on is None:
            # Unknown: a run of the load is not counted while its entity cannot be read.
            if self.last_seen and self.gap_since is None and now is not None:
                self.gap_since = state.last_changed.timestamp() if state is not None else now
            return
        if self.gap_since is not None and state is not None:
            if self.last_seen:
                back = state.last_changed.timestamp()
                self.on_today -= max(back - max(self.gap_since, midnight), 0.0)
                self.day_on -= max(back - max(self.gap_since, self.day_start or 0.0), 0.0)
            self.gap_since = None
        if state is None or is_on == self.last_seen:
            return
        if on_demand:
            if is_on and self.commanded is not True:
                self.request = True
            elif not is_on and self.last_seen and self.commanded is not False:
                self.request, self.request_settings = False, None
        if self.last_seen and self.last_change is not None:  # a run ends: add it to today
            end = state.last_changed.timestamp()
            self.on_today += max(end - max(self.last_change, midnight), 0.0)
            self.day_on += max(end - max(self.last_change, self.day_start or 0.0), 0.0)
        if self.last_seen is not None or self.last_change is None:
            self.last_change = state.last_changed.timestamp()
        if is_on:
            self.switched_off = False
            self.on_with_sun = solar
            self.night_on = not solar and self.commanded is not True
        else:
            self.night_on = False
        if (
            not is_on and self.last_seen and detect_off and not on_demand and self.commanded is not False
            and (since is None or state.last_changed.timestamp() >= since)
        ):
            self.switched_off = True
        self.last_seen = is_on


@dataclass(frozen=True)
class Objective:
    """A load's objective in one cycle. Hours count from the start of the objective's day."""

    day_start: float
    deadline: float | None  # None: its entity is not usable
    done: float | None  # h; None: the hours sensor is not usable
    minimum: float | None  # h; None: no minimum, or its entity is not usable
    maximum: float | None  # h; None: no maximum, or its entity is not usable
    external: bool = False  # it comes from a cooperative participant, not from the load's entities
    has_maximum: bool = False  # with `external`: the participant gave a maximum

    @property
    def key(self) -> str:
        """The objective's day, as stored in the memory."""
        return f"{self.day_start:.0f}"

    @property
    def pending(self) -> float | None:
        """Hours missing to the minimum; None when unknown."""
        if self.minimum is None or self.done is None:
            return None
        return max(self.minimum - self.done, 0.0)

    def open(self, now: float) -> bool:
        """Whether the minimum is still missing and its deadline has not passed."""
        return bool(self.pending) and self.deadline is not None and now < self.deadline


@dataclass(frozen=True)
class FeedView:
    """The grid a grid-feed load is told in a cycle. W; positive is import, negative is export."""

    real: float | None  # the grid reading now; None: unknown, nothing is published
    reserve: float  # what the loads ahead of it still take or need
    sources: dict[str, float]  # load name: W of that reserve
    virtual: float | None  # the real grid plus the reserve
    publishing: bool  # it goes out to the MQTT topic (not in shadow mode, nor without MQTT)
    minimum: float  # W below which the load does not start
    available: bool  # the load can take surplus now


@dataclass(frozen=True)
class LoadView:
    """A load as the entities show it after a cycle."""

    state: str
    reason: Reason
    is_on: bool | None
    power: float
    limit: float | None = None  # regulable: the limit it should have
    on_today: float = 0  # h on today, by SolarSplit's own count
    effective_priority: int = 0
    saturated: bool = False  # regulable: it cannot take more surplus
    objective: Objective | None = None
    plan: Plan | None = None
    feed: FeedView | None = None  # grid feed: the grid it is told
    blocked_since: float | None = None  # blocked by an external switch-off since then
    blocked_until: float | None = None  # that block ends then; None: not blocked, or kept across days
    stopped: str | None = None  # the reason of the safety stop in force
    run_until: float | None = None  # a participant's run request keeps it on until then
    hold_until: float | None = None  # a participant's hold keeps it from being switched off until then


class ExportActuatorError(HomeAssistantError):
    """The export actuator cannot be used, or did not do what it was told."""


@dataclass(frozen=True)
class ExportView:
    """Export control as the entities show it after a cycle (docs/export-control.md)."""

    limited: bool = False  # the inverter's export is limited now, by SolarSplit or by something else
    reason: str = REASON_NONE
    curtailed_w: float | None = 0.0  # W it is estimated to hold back; None: limited and not known
    phase: str = PHASE_FREE  # manage: free, limited, measuring or releasing
    would_limit: bool = False  # manage in shadow mode: it would be limited
    percent: float | None = None  # manage with a limit in %: the limit held
    offered_w: float = 0.0  # follow: W of the estimate offered to the loads as surplus
    retry_at: float | None = None  # follow: nothing is offered before this time, after a probe that imported
    possible_w: float | None = None  # W the inverter could produce now, estimated
    factor: float = 1.0  # real production over the forecast, as learned
    confirmation: str | None = None  # manage: what the confirmation entity says; None without one
    pending_since: float | None = None  # manage: a release ordered then is not confirmed yet
    attempts: int = 0  # manage: times that release has been ordered
    suspected: bool = False  # manage without a confirmation entity: it looks limited


@dataclass(frozen=True)
class CycleResult:
    """Everything a cycle produced."""

    time: float
    mode: str
    shadow: bool
    export_w: float | None  # smoothed; None when a grid reading is missing or frozen
    import_w: float | None
    assigned_w: float  # whole W; changes below ASSIGNED_STEP are not published
    decision: Decision
    loads: dict[str, LoadView] = field(default_factory=dict)
    # While it lasts readings are not learned from and nothing is switched
    maintenance: Window | None = None
    grid_source: str = GRID_SOURCE_PRIMARY  # where the grid reading came from, or none
    backup_switches: int = 0  # times the reading moved to the backup sensor today
    # W, 30-minute mean of the main meter less the backup one; None: unknown, or no backup
    grid_difference: float | None = None
    export: ExportView = field(default_factory=ExportView)


class SolarSplitCoordinator(DataUpdateCoordinator[CycleResult]):
    """Runs the control loop every cycle interval."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Read the settings and the loads of the entry."""
        self.settings = get_settings(entry)
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN,
            update_interval=timedelta(seconds=self.settings[CONF_CYCLE_INTERVAL]),
        )
        self.loads = [LoadConfig.from_subentry(sub) for sub in entry.subentries.values()]
        self.memory = {load.id: LoadMemory() for load in self.loads}
        self.snapshot = config_snapshot(entry)  # configuration this coordinator was built from
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._memory_saved = 0.0  # time the memory was last written, or last found unchanged
        self._memory_written: str | None = None  # what was written then, to skip a write that changes nothing
        self._memory_key: tuple | None = None  # the facts whose change is written at once
        self.engine_config = EngineConfig(
            safety_margin=self.settings[CONF_SAFETY_MARGIN],
            on_margin=self.settings[CONF_ON_MARGIN],
            import_tolerance=self.settings[CONF_IMPORT_TOLERANCE],
            settle_time=self.settings[CONF_SETTLE_TIME],
            grid_limit=self.grid_cap,
        )
        self.shadow: bool = self.settings[CONF_SHADOW_MODE]
        self.active = True  # master switch
        self.last_action: float | None = None
        # The last switch decided (in shadow mode, only simulated): {action, load, reason, time, shadow}.
        self.last_switch: dict[str, Any] | None = None
        self.label_id: str | None = None  # the label given to every entity, saved so a rename keeps it
        # Grid readings and each load's consumption, sampled together every cycle
        self._samples: deque[tuple[float, float, float, dict[str, float]]] = deque()
        self._today = ""  # local date and start of day of the current cycle
        self._midnight = 0.0
        self.learner = CircuitLearner()
        self._circuits: dict[str, float] = {}  # W, each circuit's reading in this cycle
        self._circuit_on: dict[str, int] = {}  # loads of each circuit that are on in this cycle
        self.profile = HourlyProfile()  # surplus seen at every hour of the last days
        self.base = HourlyProfile()  # house's power at every hour of the last days, without SolarSplit's loads
        self.forecast: dict[float, float] | None = None  # Wh per local hour start, summed
        self._forecast_read: float | None = None  # time of the last read
        # Production against the original forecast, hour by hour: what the plan corrects it with
        self.correction = HourlyCorrection()
        self._started = dt_util.utcnow().timestamp()  # waiting for the forecast counts from here
        self.starting = True  # the start-up window is open: nothing is decided yet
        self.provisional = False  # the plan lacks the forecast it should have: no grid fill yet
        self.solar = True  # solar production in this cycle
        self._solar_tracker = SolarTracker(
            on_delay=self.settings[CONF_SOLAR_ON_DELAY], off_delay=self.settings[CONF_SOLAR_OFF_DELAY]
        )
        self._pv_above = True  # last side of the PV threshold seen (kept inside its hysteresis band)
        self.grid_source = GRID_SOURCE_NONE  # where this cycle's grid reading came from
        self._grid_used: str | None = None  # the last source that gave a reading
        self._source_changed: float | None = None  # time the reading last moved to the other source
        self.backup_switches = 0  # times the reading moved to the backup sensor on `_backup_day`
        self._backup_day = ""
        self.meter_difference = MeterDifference()  # the two grid meters compared; it only observes
        self._assigned = 0  # W, assigned power as published
        self.maintenance = MaintenanceTracker(margin=self.settings[CONF_MAINTENANCE_MARGIN] * 60)
        self.window: Window | None = None  # maintenance window in force in this cycle
        self._device_map: dict[str, tuple[list[str], str | None]] | None = None
        self.objectives: dict[str, Objective] = {}
        self.plans: dict[str, Plan] = {}
        self._plan_key: tuple | None = None  # what the plans were made from: replanned when it changes
        # Surplus the loads ahead of the first regulable load (the water heater) count on, per hour
        self.reserve: dict[float, Reserve] = {}
        self.reserve_reference: str | None = None  # that regulable load's ID; None: there is none
        self.reserve_urgent = False  # it is urgent now: nothing is ahead of it
        # The same as if it were not urgent: what TankWise counts on while it
        # does not ask for priority, so its request does not undo itself.
        self.reserve_if_not_urgent: dict[float, Reserve] = {}
        # Coordination with the participants (docs/coordination-protocol.md): one session
        # with each. In a cooperative session TankWise's urgency replaces the heater's
        # urgency entity, and a full tank lets the loads behind the heater have the sun at
        # once; a switched participant's need replaces its load's objective entities, and
        # its requests switch the load.
        self.coordination = Coordination(
            hass, domain=DOMAIN, entry_id=entry.entry_id,
            cooperative=bool(self.settings[CONF_COOPERATIVE_MODE]),
            regulator_entities=self._device_entities,
            maintenance=lambda: self.window is not None,
            capabilities=DATA_CAPABILITIES,
            on_request=self._on_request, on_reset=self._on_session_reset,
            on_domain=lambda _: self.save_memory(),
        )
        self.heater_ids: set[str] = set()  # regulable loads on TankWise's heater, in this cycle
        self.switched: dict[str, Session] = {}  # relay loads a cooperative participant looks after
        self.requests: dict[str, LoadRequests] = {load.id: LoadRequests() for load in self.loads}
        # Requests of the participant on the water heater. Not saved: it sends them again.
        self.allowance: GridAllowance | None = None  # import its plan takes from the grid on purpose
        self.opt_out: OptOut | None = None  # it wants no sun for now
        self.heater_first: str | None = None  # the regulable load a grid allowance applies to
        self.unmanaged: dict[str, str | None] = {}  # why each load is not switched by SolarSplit now
        self._hot_water = False  # hot water is at risk in this cycle: it goes first
        self._policies: dict[str, str] = {}  # energy policy of each switched participant's load
        self._last_meas: Measurements | None = None  # the readings of the last cycle
        self._last_cycle: float | None = None  # time of the previous cycle
        self._feed_sent: dict[str, float] = {}  # time each grid-feed load's grid was last published
        self._feed_failed: set[str] = set()  # grid-feed loads whose last publication failed (logged once)
        # How well the surplus is used (docs/metrics.md). It only observes; it has its own
        # store, written once per 5-minute slot, so the day's line does not ride on every save.
        self.metrics = Metrics(self.settings[CONF_SCORE_USE_WEIGHT], self.settings[CONF_SCORE_OBJECTIVES_WEIGHT])
        self._metrics_store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.metrics"
        )
        self._metrics_slot: tuple[str, int] | None = None  # the slot of the last cycle recorded
        self._metrics_written: str | None = None  # the metrics as last written
        self._metrics_failed = False  # the last cycle could not be measured (logged once)
        # Export control (docs/export-control.md). The decisions are export_control's; here
        # the entities are read and the actuator is told.
        self.export_mode: str = self.settings[CONF_EXPORT_MODE]
        self.export_select = SELECT_AUTO  # the Export select, saved across restarts
        # The last order SolarSplit gave the actuator: True limited, False released, None never.
        self.export_commanded: bool | None = None
        self.forecast_factor = ForecastFactor()
        self._export_config = ManageConfig(
            price_threshold=float(self.settings[CONF_EXPORT_PRICE_THRESHOLD]),
            wait_s=float(self.settings[CONF_EXPORT_WAIT]) * 60,
            min_export_w=float(self.settings[CONF_EXPORT_MIN_POWER]),
            measure_interval_s=float(self.settings[CONF_EXPORT_MEASURE_INTERVAL]) * 60,
            measure_time_s=float(self.settings[CONF_EXPORT_MEASURE_TIME]),
            stale_s=float(self.settings[CONF_STALE_TIMEOUT]),
            percent=self.settings[CONF_EXPORT_ACTUATOR] == EXPORT_ACTUATOR_NUMBER_PERCENT,
            target_w=float(self.settings[CONF_EXPORT_TARGET]),
            step=float(self.settings[CONF_EXPORT_STEP]),
            deadband_w=float(self.settings[CONF_EXPORT_DEADBAND]),
            percent_min=float(self.settings[CONF_EXPORT_PERCENT_MIN]),
            percent_max=float(self.settings[CONF_EXPORT_PERCENT_MAX]),
        )
        self._export_state = ManageState()
        self._probe_config = ProbeConfig(
            tolerance_w=float(self.settings[CONF_IMPORT_TOLERANCE]), settle_s=float(self.settings[CONF_SETTLE_TIME])
        )
        self._probe = ProbeState()
        self._export_takeable = 0.0  # W of the export a managed load could take, as of the last cycle
        self._export_wanting: frozenset[str] = frozenset()  # loads that would take sun, as of the last cycle
        self._export_probe_w = 0.0  # W the first of them needs
        # Manage: what the managed loads drew when the limit last measured what it holds back,
        # so what they have taken since is no longer counted as curtailed.
        self._export_snapshot: tuple[float | None, float] = (None, 0.0)  # (time of the measure, W)
        self._export_written: float | None = None  # time of the last order to the actuator
        self._export_fault_until = 0.0  # the actuator failed: nothing is limited before this time
        self._export_issue_checked = False
        # A release is only an order until the inverter is seen free (docs/export-control.md).
        self.export_pending: PendingRelease | None = None  # saved across restarts
        self.stopping = False  # Home Assistant is stopping: the actuator is not touched again
        self._export_confirm_timeout = float(self.settings[CONF_EXPORT_CONFIRM_TIMEOUT]) * 60
        self._export_boot = False  # a release made because Home Assistant stopped is checked once it has started
        self._export_boot_at: float | None = None  # that check could first be made then
        # The last release confirmed and when: an entity that lags may still show the limit afterwards.
        self._export_confirmed: tuple[PendingRelease, float] | None = None
        self._export_window_release: float | None = None  # time of a release to measure still in course
        self._export_foreign_since: float | None = None  # limited by something else since then
        self._suspect = SuspectState()
        self._export_suspected = False

    @staticmethod
    def _load_entities(load: LoadConfig) -> list[str]:
        """Entities of a load's device, as announced to the participants."""
        if load.regulable:
            return [entity for entity in (load.limit_entity, load.mode_entity, load.output_entity) if entity]
        return [load.entity_id] if load.switched and load.entity_id else []

    def _device_entities(self, profile: str | None = None) -> list[str]:
        """Entities of the loads' devices, to tell which load a participant manages.

        Of the regulable loads for the regulable profile (the regulator's limit, mode and
        output), of the relay loads for the switched one (the entity SolarSplit switches),
        of both without a profile (what the hello announces).
        """
        return [
            entity for load in self.loads
            if profile is None or (load.regulable if profile == PROFILE_REGULABLE else load.switched)
            for entity in self._load_entities(load)
        ]

    def _matching(self, session: Session, loads: list[LoadConfig]) -> list[LoadConfig]:
        """The loads among `loads` on the device a participant announced: the same entity, or the same device."""
        theirs = set(session.peer.regulator_entities)
        registry = er.async_get(self.hass)

        def device(entity_id: str) -> str | None:
            entry = registry.async_get(entity_id)
            return None if entry is None else entry.device_id

        same = [load for load in loads if set(self._load_entities(load)) & theirs]
        if same:
            return same
        their_devices = {d for d in map(device, theirs) if d}
        return [
            load for load in loads
            if {d for d in map(device, self._load_entities(load)) if d} & their_devices
        ]

    def _session_profile(self, session: Session) -> str | None:
        """A participant's profile: as it says, regulable for TankWise, else the kind of the load it matches."""
        if (profile := session.peer.profile) in (PROFILE_REGULABLE, PROFILE_SWITCHED):
            return profile
        if session.domain in SEED_DOMAINS:
            return PROFILE_REGULABLE
        if self._matching(session, [load for load in self.loads if load.switched]):
            return PROFILE_SWITCHED
        if self._matching(session, [load for load in self.loads if load.regulable]):
            return PROFILE_REGULABLE
        return None

    def _switched_load(self, session: Session) -> LoadConfig | None:
        """The relay load a switched participant looks after; None when it is not one."""
        if self._session_profile(session) != PROFILE_SWITCHED:
            return None
        found = self._matching(session, [load for load in self.loads if load.switched])
        return found[0] if found else None

    def _update_sessions(self) -> None:
        """Which loads the cooperative participants look after, in this cycle."""
        self.heater_ids, self.switched, self.heater_first = set(), {}, None
        if (heater := self._heater_session) is not None:
            self.heater_ids = self._peer_heater_ids(heater)
            self.heater_first = min(
                (load for load in self.loads if load.id in self.heater_ids),
                key=lambda load: (load.priority, load.id), default=None,
            )
            self.heater_first = None if self.heater_first is None else self.heater_first.id
        for session in self.coordination.cooperative_sessions():
            if (load := self._switched_load(session)) is not None:
                self.switched.setdefault(load.id, session)
        self._hot_water = self._hot_water_critical()

    @property
    def _heater_session(self) -> Session | None:
        """The cooperative session with the participant that manages the water heater (a regulable load)."""
        return next((
            session for session in self.coordination.cooperative_sessions()
            if self._session_profile(session) == PROFILE_REGULABLE
        ), None)

    def _peer_heater_ids(self, session: Session) -> set[str]:
        """Regulable loads on the water heater a cooperative participant manages.

        A load is on it when one of its regulator entities is one the participant
        announced, or belongs to the same device. If it names the same heater but no load
        matches that way (it announced other entities of it), the first regulable load is taken.
        """
        regulable = [load for load in self.loads if load.regulable]
        found = {load.id for load in self._matching(session, regulable)}
        if not found and regulable:
            found.add(min(regulable, key=lambda load: (load.priority, load.id)).id)
        return found

    @staticmethod
    def _urgency_of(session: Session | None) -> tuple[str | None, bool]:
        """A participant's urgency level, and whether it is hot water at risk; (None, False): not said."""
        message = None if session is None else session.received(MESSAGE_URGENCY)
        level = None if message is None else message.get("level")
        if not isinstance(level, str):
            return None, False
        kind = message.get("kind")
        hot = kind == KIND_HOT_WATER if isinstance(kind, str) else session.domain in SEED_DOMAINS
        return level, hot and level == URGENCY_CRITICAL

    def _hot_water_critical(self) -> bool:
        """Whether a cooperative participant says hot water is at risk now."""
        return any(self._urgency_of(session)[1] for session in self.coordination.cooperative_sessions())

    def _peer_urgency(self) -> str | None:
        """TankWise's urgency level in a cooperative session; None: not known (the entity rules)."""
        return self._urgency_of(self._heater_session)[0]

    def _heater_data(self, kind: str) -> dict[str, Any] | None:
        """The last message of a type from the heater's participant; None outside a cooperative session."""
        return None if (session := self._heater_session) is None else session.received(kind)

    def _peer_full(self) -> bool:
        """TankWise says the heater can take nothing now (thermostat cut, tank full)."""
        message = self._heater_data(MESSAGE_CAPACITY_NOW)
        if message is None:
            return False
        try:
            return float(message.get("max_w")) <= 0
        except (TypeError, ValueError):
            return False

    def _peer_accepts(self) -> bool | None:
        """Whether TankWise says the tank takes heat now; None: not said (older, no data)."""
        message = self._heater_data(MESSAGE_CAPACITY_NOW)
        accepts = None if message is None else message.get("accepts_heat")
        return accepts if isinstance(accepts, bool) else None

    def _peer_rated(self) -> float | None:
        """The learned power of the heater's element, from TankWise; None: not said."""
        message = self._heater_data(MESSAGE_CAPACITY_NOW)
        try:
            rated = float(message.get("heater_w")) if message is not None else None
        except (TypeError, ValueError):
            return None
        return rated if rated is not None and rated > 0 else None

    @property
    def grid_cap(self) -> float | None:
        """W of import grid fill may reach: the contracted power less the margin; None if unknown."""
        contracted = self.settings[CONF_CONTRACTED_POWER]
        return max(contracted - self.settings[CONF_GRID_MARGIN], 0.0) if contracted else None

    async def async_load_memory(self) -> None:
        """Restore the memory saved by the previous run.

        Delay marks only survive a short gap: nobody watched the condition while
        Home Assistant was stopped.
        """
        try:
            # A day saved on another date (a restart across midnight) goes to the history, never to today.
            self.metrics.restore(await self._metrics_store.async_load(), dt_util.now().date().isoformat())
        except Exception:  # the metrics never stop the loop: they start again from nothing
            _LOGGER.exception("Could not restore the saved metrics")
            self.metrics = Metrics(self.metrics.use_weight, self.metrics.objectives_weight)
        if (data := await self._store.async_load()) is None:
            return
        self.active = data.get("active", True)
        self.last_action = data.get("last_action")
        self.last_switch = data.get("last_switch")
        self.label_id = data.get("label_id")
        self.coordination.known_domains |= {str(domain) for domain in data.get("participants", ())}
        export = data.get("export", {})
        if export.get("select") in SELECTS:
            self.export_select = export["select"]
        self.export_commanded = export.get("commanded")
        # Missing in a memory saved by 0.14.0 and earlier: nothing pending.
        self.export_pending = PendingRelease.restore(export.get("pending"))
        self._export_boot = self.export_pending is not None and self.export_pending.cause == CAUSE_STOP
        # 0.15.1 and earlier read Forecast.Solar one hour early on Home Assistant 2026.11 and
        # later: the days the factor learned there compare the production with the wrong hour
        # and are dropped, once. Days saved with the mark, or on an earlier version, are kept.
        factor = {} if not export.get("factor_aligned") and period_start_core() else export.get("factor") or {}
        self.forecast_factor = ForecastFactor({
            day: [float(sums[0]), float(sums[1])] for day, sums in factor.items()
        })
        self.profile = HourlyProfile(data.get("surplus", {}))
        self.base = HourlyProfile(data.get("base", {}))
        # Missing in a memory saved by 0.15.2 and earlier: no history yet.
        self.correction = HourlyCorrection.restore(data.get("correction"))
        grid = data.get("grid", {})
        self._backup_day, self.backup_switches = grid.get("day", ""), int(grid.get("backup_switches", 0))
        fresh = dt_util.utcnow().timestamp() - data.get("saved_at", 0) <= MARKS_MAX_GAP
        for load_id, saved in data.get("loads", {}).items():
            if load_id not in self.memory:
                continue  # load deleted since
            memory = LoadMemory(**{k: v for k, v in saved.items() if k in LoadMemory.__dataclass_fields__})
            if not fresh:
                memory.on_since = memory.off_since = memory.saturated_since = memory.saturated_w = None
            self.memory[load_id] = memory

    def _memory_data(self) -> dict[str, Any]:
        return {
            "saved_at": dt_util.utcnow().timestamp(),
            "active": self.active,
            "last_action": self.last_action,
            "last_switch": self.last_switch,
            "label_id": self.label_id,
            "participants": sorted(self.coordination.known_domains - SEED_DOMAINS),
            "export": {
                "select": self.export_select, "commanded": self.export_commanded,
                "pending": None if self.export_pending is None else asdict(self.export_pending),
                "factor": {day: [round(v, 1) for v in sums] for day, sums in self.forecast_factor.days.items()},
                "factor_aligned": True,  # learned with the forecast at its right hour
            },
            "surplus": self.profile.days,
            "base": self.base.days,
            "correction": self.correction.as_dict(),
            "grid": {"day": self._backup_day, "backup_switches": self.backup_switches},
            "loads": {load_id: asdict(memory) for load_id, memory in self.memory.items()},
        }

    def _memory_fingerprint(self) -> str:
        """The memory as it would be written, without the time of the write."""
        data = self._memory_data()
        del data["saved_at"]
        return json.dumps(data, default=str)

    def _important(self) -> tuple:
        """What is written as soon as it changes: a restart must never forget it.

        The master switch, the day, and for every load whether it is managed, on,
        blocked, what SolarSplit ordered, its request, its maximum reached and its
        objective (its day, minimum, maximum and deadline).
        """
        loads = []
        for load_id, memory in self.memory.items():
            objective = self.objectives.get(load_id)
            loads.append((
                load_id, memory.managed, memory.last_seen, memory.switched_off, memory.commanded, memory.request,
                memory.target_done, memory.day_start, memory.rearm_at, memory.stopped, memory.requested,
                None if objective is None else (objective.minimum, objective.maximum, objective.deadline),
            ))
        pending = self.export_pending
        return (
            self.active, self._today, tuple(loads), self.export_select, self.export_commanded,
            None if pending is None else (pending.since, pending.attempts, pending.cause),
        )

    def save_memory(self) -> None:
        """Write the memory now. It is called when something changed, never every cycle."""
        self._memory_saved = dt_util.utcnow().timestamp()
        self._memory_written = self._memory_fingerprint()
        self._store.async_delay_save(self._memory_data, 0)

    def _save_memory_if_due(self, now: float) -> None:
        """At the end of a cycle: write at once after an important change, else every 5 minutes if anything changed."""
        if (key := self._important()) != self._memory_key:
            self._memory_key = key
            self.save_memory()
        elif now - self._memory_saved >= MEMORY_SAVE_INTERVAL:
            self._memory_saved = now
            if self._memory_fingerprint() != self._memory_written:
                self.save_memory()

    async def async_save_memory(self) -> None:
        """Save the memory now (before an unload, so a reload finds it)."""
        self._memory_saved = dt_util.utcnow().timestamp()
        self._memory_written = self._memory_fingerprint()
        await self._store.async_save(self._memory_data())
        try:
            await self._metrics_store.async_save(self.metrics.as_dict())
        except Exception:
            _LOGGER.exception("Could not save the metrics")

    def save_metrics(self) -> None:
        """Write the metrics now (when a 5-minute slot closes with changes, and when Home Assistant stops)."""
        self._metrics_written = json.dumps(self.metrics.as_dict())
        self._metrics_store.async_delay_save(self.metrics.as_dict, 0)

    async def async_remove_memory(self) -> None:
        """Delete the saved memory when the entry is removed."""
        await self._store.async_remove()
        await self._metrics_store.async_remove()

    def set_active(self, active: bool) -> None:
        """Master switch."""
        self.active = active
        self.save_memory()

    @property
    def export_entities(self) -> bool:
        """Whether the export entities exist: export control is in use, or an entity tells when it is limited."""
        return self.export_mode != EXPORT_MODE_OFF or self.settings[CONF_ZERO_INJECTION_ENTITY] is not None

    def set_export_select(self, option: str) -> None:
        """The Export select: auto, limited or free."""
        self.export_select = option
        self.save_memory()

    def set_managed(self, load_id: str, managed: bool) -> None:
        """Include or exclude a load. Re-including it adopts its current state.

        Whatever the load did while it was not managed is not SolarSplit's business: a
        switch-off from then is never taken as an external switch-off, even when it is
        only seen after Manage is back on. The state it has now is adopted here; so is
        the first one a cycle can read, and a switch-off within ADOPT_WINDOW (the load
        and Manage may change in the same instant, in either order).

        With auto manage, excluding it also sets when it is included again by itself:
        the next time of day configured (the switch-off of the load may come first).
        """
        memory = self.memory[load_id]
        load = self.load(load_id)
        if managed and not memory.managed:
            now = dt_util.utcnow().timestamp()
            memory.commanded = None
            memory.switched_off = False
            memory.blocked_since = None
            memory.target_done = None
            if not load.grid_feed:
                state = self._state(load.entity_id)
                memory.observe(
                    load_is_on(state), state, detect_off=False, midnight=self._midnight,
                    on_demand=load.on_demand, solar=self.solar, now=now,
                )
            memory.night_on = False
            memory.managed_since = now
            memory.adopting = True
            self._block_issue(load, memory)
        memory.managed = managed
        memory.rearm_at = _next_time(load.manage_at) if not managed and load.auto_manage else None
        self.save_memory()

    def load(self, load_id: str) -> LoadConfig:
        """Current configuration of a load."""
        return next(load for load in self.loads if load.id == load_id)

    def set_priority(self, load_id: str, priority: int) -> None:
        """Change a load's priority on the fly and store it in its subentry, without reloading."""
        self.loads = [replace(load, priority=priority) if load.id == load_id else load for load in self.loads]
        entry = self.config_entry
        subentry = entry.subentries[load_id]
        data = {**subentry.data, CONF_PRIORITY: priority}
        # The update listener compares the entry against this snapshot and skips the
        # reload. It may run inside async_update_subentry (eager task): set it first.
        entry_data, options, loads = config_snapshot(entry)
        self.snapshot = (entry_data, options, {**loads, load_id: (subentry.title, data)})
        self.hass.config_entries.async_update_subentry(entry, subentry, data=data)

    def _state(self, entity_id: str | None) -> State | None:
        return self.hass.states.get(entity_id) if entity_id else None

    def _smoothed(
        self, now: float, export_w: float, import_w: float, loads: dict[str, float]
    ) -> tuple[float, float, dict[str, float]]:
        """Moving average of the grid readings and of each load's consumption over the smoothing window.

        Both are sampled in the same cycles, so their sum (the surplus) is smoothed as a whole:
        a load that changes its draw moves the grid the opposite way, and the two cancel out.
        """
        window = self.settings[CONF_SMOOTHING_WINDOW]
        while self._samples and self._samples[0][0] <= now - window:
            self._samples.popleft()
        self._samples.append((now, export_w, import_w, loads))
        n = len(self._samples)
        averages = {
            load_id: sum(s[3].get(load_id, value) for s in self._samples) / n for load_id, value in loads.items()
        }
        return sum(s[1] for s in self._samples) / n, sum(s[2] for s in self._samples) / n, averages

    def _grid(self, now: float) -> tuple[float, float] | None:
        """Raw export and import in W from the main sensors or, while they give nothing, the backup one.

        None only when neither gives a usable reading. It goes back to the main sensors as
        soon as they report again. When the reading moves from one source to the other the
        smoothing starts again, and nothing is switched for one smoothing window
        (`_source_hold`): two meters never agree to the watt.
        """
        if self._backup_day != self._today:
            self._backup_day, self.backup_switches = self._today, 0
        reading, source = self._primary_grid(now), GRID_SOURCE_PRIMARY
        if reading is None and (backup := self.settings[CONF_BACKUP_GRID_SENSOR]) is not None:
            reading, source = self._signed_grid(now, backup, self.settings[CONF_BACKUP_GRID_SIGN]), GRID_SOURCE_BACKUP
        if reading is None:
            self.grid_source = GRID_SOURCE_NONE
            return None
        if source == GRID_SOURCE_BACKUP and self.grid_source != GRID_SOURCE_BACKUP and self._grid_used is not None:
            self.backup_switches += 1  # not the first reading after a start: nothing was left behind
        if self._grid_used is not None and source != self._grid_used:
            self._samples.clear()
            self._source_changed = now
            _LOGGER.debug("Grid reading now from the %s sensor", source)
        self.grid_source = self._grid_used = source
        return reading

    def _compare_meters(self, now: float, elapsed: float) -> None:
        """Compare the main grid meter with the backup one, and raise or withdraw the notice.

        Both are read with the same rule for frozen data, whichever the engine uses in
        this cycle. It only observes: the source of the reading and the reading itself
        are never changed for it.
        """
        backup = self.settings[CONF_BACKUP_GRID_SENSOR]
        if backup is None:
            self.meter_difference.reset()
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_GRID_DIFFERENCE)
            return
        tracker = self.meter_difference
        was = tracker.noticed
        tracker.add(
            now, signed(self._primary_grid(now)),
            signed(self._signed_grid(now, backup, self.settings[CONF_BACKUP_GRID_SIGN])), elapsed,
        )
        threshold = float(self.settings[CONF_GRID_DIFFERENCE_NOTICE])
        if tracker.notice(threshold) == was:
            return
        if not tracker.noticed:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_GRID_DIFFERENCE)
            return
        main = self.settings[CONF_GRID_SENSOR] or (
            f"{self.settings[CONF_EXPORT_SENSOR]}, {self.settings[CONF_IMPORT_SENSOR]}"
        )
        ir.async_create_issue(
            self.hass, DOMAIN, ISSUE_GRID_DIFFERENCE, is_fixable=False, severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_GRID_DIFFERENCE,
            translation_placeholders={
                "main": main, "backup": backup, "difference": f"{tracker.value or 0.0:+.0f}",
                "threshold": f"{threshold:.0f}",
            },
        )

    def _source_hold(self, now: float) -> bool:
        """Whether the grid reading changed of source less than one smoothing window ago."""
        return (
            self._source_changed is not None
            and now - self._source_changed < self.settings[CONF_SMOOTHING_WINDOW]
        )

    def _signed_grid(self, now: float, entity_id: str, sign: str) -> tuple[float, float] | None:
        """Export and import from one signed sensor; None if missing or not reported within the timeout."""
        timeout = self.settings[CONF_STALE_TIMEOUT]
        state = self._state(entity_id)
        if (value := read_watts(state)) is None:
            return None
        if timeout and now - state.last_reported.timestamp() > timeout:
            return None
        if sign == GRID_SIGN_EXPORT_NEGATIVE:
            value = -value
        return max(value, 0.0), max(-value, 0.0)

    def _primary_grid(self, now: float) -> tuple[float, float] | None:
        """Raw export and import in W, or None if a reading is missing or frozen.

        One signed sensor is frozen when it has not been reported within the timeout.
        A meter split into two sensors only writes the side that changes, so a side
        resting at 0 W can stay quiet for hours while the other one moves: there,
        frozen data is a non-zero reading that has not been reported within the
        timeout, or both sides quiet at once.
        """
        timeout = self.settings[CONF_STALE_TIMEOUT]
        if (signed := self.settings[CONF_GRID_SENSOR]) is not None:
            return self._signed_grid(now, signed, self.settings[CONF_GRID_SIGN])
        readings: list[tuple[float, bool]] = []
        for key in (CONF_EXPORT_SENSOR, CONF_IMPORT_SENSOR):
            state = self._state(self.settings[key])
            if (value := read_watts(state)) is None:
                return None
            fresh = not timeout or now - state.last_reported.timestamp() <= timeout
            readings.append((max(value, 0.0), fresh))
        if not any(fresh for _, fresh in readings):
            return None
        if any(value and not fresh for value, fresh in readings):
            return None
        return readings[0][0], readings[1][0]

    def _objective(self, load: LoadConfig, memory: LoadMemory, now: float) -> Objective:
        """Hours done since the objective's day started, minimum, maximum and deadline."""
        start = _occurrence(load.day_start, dt_util.utc_from_timestamp(now), after=False)
        if (need := self._load_need(load)) is not None:
            # A cooperative participant's need replaces the entities of the objective.
            deadline = _timestamp(need.get("deadline"))
            if deadline is None:
                deadline = _occurrence(load.deadline or load.day_start, start, after=True).timestamp()
            maximum = _number_of(need.get("maximum_h"))
            return Objective(
                start.timestamp(), deadline, _number_of(need.get("done_h")), _number_of(need.get("guaranteed_h")),
                maximum, external=True, has_maximum=maximum is not None,
            )
        if load.deadline_entity is not None:
            deadline = _deadline_from(self._state(load.deadline_entity), start)
        else:
            deadline = _occurrence(load.deadline or load.day_start, start, after=True).timestamp()
        if load.hours_sensor is None:
            done = memory.day_time(now) / 3600
        else:
            done = read_hours(self._state(load.hours_sensor))
        minimum = maximum = None
        if load.has_minimum:
            minimum = load.min_hours if load.min_entity is None else read_number(self._state(load.min_entity))
        if load.has_target:
            maximum = load.target_hours if load.target_entity is None else read_number(self._state(load.target_entity))
        return Objective(start.timestamp(), deadline, done, minimum, maximum)

    def _load_need(self, load: LoadConfig) -> dict[str, Any] | None:
        """The need a cooperative participant sent for a relay load; None: the load's entities rule."""
        session = self.switched.get(load.id)
        need = None if session is None else session.received(MESSAGE_LOAD_NEED)
        if need is None or _number_of(need.get("guaranteed_h")) is None or _number_of(need.get("done_h")) is None:
            return None
        return need

    def _read_circuits(self, now: float) -> None:
        """Read every circuit sensor, feed the learner and store the measurements that are due."""
        self._circuits, self._circuit_on = {}, {}
        for load in self.loads:
            if (circuit := load.circuit_sensor) is None:
                continue
            if circuit not in self._circuits and (watts := read_watts(self._state(circuit))) is not None:
                self._circuits[circuit] = watts
                self.learner.sample(circuit, now, watts)
            if load_is_on(self._state(load.entity_id)):
                self._circuit_on[circuit] = self._circuit_on.get(circuit, 0) + 1
        for measurement in self.learner.due(now):
            if measurement.power is None or measurement.change.load_id not in self.memory:
                continue
            change = measurement.change.time
            if self.maintenance.overlaps(change - BEFORE, change + AFTER_END):
                continue  # a device was being updated or restarted: not a clean jump
            memory = self.memory[measurement.change.load_id]
            memory.learned = [*memory.learned, round(measurement.power, 1)][-KEEP:]
            memory.learned_at = measurement.change.time

    def _devices(self) -> dict[str, tuple[list[str], str | None]]:
        """Devices of the loads' entities: their entities SolarSplit reads, and their uptime sensor."""
        if self._device_map is not None:
            return self._device_map
        entities, devices = er.async_get(self.hass), dr.async_get(self.hass)
        result: dict[str, tuple[list[str], str | None]] = {}
        for load in self.loads:
            for entity_id in (
                load.entity_id, load.power_sensor, load.limit_entity, load.mode_entity, load.output_entity,
                load.circuit_sensor,
            ):
                entry = entities.async_get(entity_id) if entity_id else None
                if entry is None or entry.device_id is None or (device := devices.async_get(entry.device_id)) is None:
                    continue
                name = device.name_by_user or device.name or device.id
                if name not in result:
                    uptime = next((
                        other.entity_id for other in er.async_entries_for_device(entities, device.id)
                        if other.domain == "sensor" and (
                            other.entity_id.endswith("uptime") or other.translation_key == "uptime"
                            or "uptime" in (other.original_name or "").lower()
                        )
                    ), None)
                    result[name] = ([], uptime)
                result[name][0].append(entity_id)
        self._device_map = result
        return result

    def _update_maintenance(self, now: float) -> Window | None:
        """The maintenance window: the maintenance entity, and devices of loads unavailable or restarted."""
        entity = self.settings[CONF_MAINTENANCE_ENTITY]
        entity_on = None if entity is None else entity_is_on(self._state(entity))
        readings: dict[str, Device] = {}
        for name, (entity_ids, uptime_id) in self._devices().items():
            available = not any(
                (state := self._state(entity_id)) is not None and state.state == STATE_UNAVAILABLE
                for entity_id in entity_ids
            )
            uptime, kind = None, UPTIME_SECONDS
            if (state := self._state(uptime_id)) is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                if (value := read_number(state)) is not None:
                    uptime = value
                elif (boot := dt_util.parse_datetime(state.state)) is not None:
                    uptime, kind = boot.timestamp(), UPTIME_BOOT
            readings[name] = Device(available, uptime, kind)
        return self.maintenance.update(now, entity_on, readings)

    def _solar_reading(self) -> bool | None:
        """What this cycle's reading says about solar production; None: unknown.

        From the solar production entity, or else from the PV sensor: on above the
        threshold, off below it less the hysteresis. Without either the rule does not
        apply: always production.
        """
        if (entity := self.settings[CONF_SOLAR_ENTITY]) is not None:
            return entity_is_on(self._state(entity))
        if (pv_sensor := self.settings[CONF_PV_SENSOR]) is None:
            return True
        if (pv := read_watts(self._state(pv_sensor))) is None:
            return None
        threshold = self.settings[CONF_SOLAR_THRESHOLD]
        if pv > threshold:
            self._pv_above = True
        elif pv < threshold - SOLAR_HYSTERESIS:
            self._pv_above = False
        return self._pv_above

    def _solar_production(self, now: float) -> bool:
        """Whether there is solar production.

        The reading must hold for the solar delays before the mode changes, so one odd
        cycle (a sensor that blinks, a reading of 0 W) changes nothing. Unknown counts as
        no production, so nothing is switched off for lack of surplus.
        """
        return self._solar_tracker.update(now, self._solar_reading())

    def _assigned_power(self, states: list[LoadState]) -> float:
        """Power of the managed loads that are on, in whole W, as published.

        A load that is off assigns nothing, whatever its meter reads at rest. A change
        below ASSIGNED_STEP is not published, except going back to 0 W.
        """
        value = round(sum(state.consumption for state in states if state.controlled and state.is_on))
        if value == 0 or abs(value - self._assigned) >= ASSIGNED_STEP:
            self._assigned = value
        return float(self._assigned)

    def _season(self) -> str | None:
        """The current season (an option of the season entity), or None if it is not usable."""
        state = self._state(self.settings[CONF_SEASON_ENTITY])
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        return state.state

    def _in_season(self, load: LoadConfig, season: str | None) -> bool | None:
        """Whether the load is in season; None when the season is unknown."""
        if not load.seasons or self.settings[CONF_SEASON_ENTITY] is None:
            return True
        return None if season is None else season in load.seasons

    def _load_state(
        self, load: LoadConfig, global_on: bool | None, now: float, season: str | None = None
    ) -> LoadState:
        """Engine input for one load."""
        if load.grid_feed:
            return self._feed_state(load, global_on, now, season)
        memory = self.memory[load.id]
        state = self._state(load.entity_id)
        is_on = load_is_on(state)
        day_start = _occurrence(load.day_start, dt_util.utc_from_timestamp(now), after=False).timestamp()
        memory.new_day(self._today, day_start, self._midnight)
        was_on = memory.last_seen
        # In shadow mode nothing is switched by us, so every switch-off would look external.
        # Nor is a switch-off external while the load is not managed, or when it is the
        # first state seen after it was included again.
        memory.observe(
            is_on, state, detect_off=not self.shadow and memory.managed and not memory.adopting,
            midnight=self._midnight, on_demand=load.on_demand, solar=self.solar, now=now,
            since=None if memory.managed_since is None else memory.managed_since + ADOPT_WINDOW,
        )
        if is_on is not None:
            memory.adopting = False
        self._update_block(load, memory, now)
        if load.circuit_sensor and was_on is not None and is_on is not None and is_on != was_on:
            # Any switch, by SolarSplit or not: measure the jump of its circuit.
            self.learner.change(load.circuit_sensor, Change(load.id, memory.last_change, is_on), load.nominal_w)
        if load.on_demand and memory.request and is_on and state is not None:
            # What the person set, restored when SolarSplit switches it back on.
            memory.request_settings = climate_settings(state)
        if load.auto_manage and not memory.managed and (
            (was_on and is_on is False) or (memory.rearm_at is not None and now >= memory.rearm_at)
        ):
            self.set_managed(load.id, True)
        manual = load.respect_manual and not load.on_demand and is_on is not None and (
            (memory.commanded is not None and is_on != memory.commanded)
            # Switched on by someone at night and still on when the sun is back: a manual load.
            or (memory.night_on and is_on and self.solar)
        )
        # In shadow mode nothing was switched by us: simulate owning every load that is on,
        # unless it went on without solar production (SolarSplit would not have done that).
        owned = bool(is_on) and memory.on_with_sun if self.shadow else memory.commanded is True
        eligible = load.condition_entity is None or entity_has_state(
            self._state(load.condition_entity), load.condition_state
        )
        objective = self.objectives[load.id] = self._objective(load, memory, now)
        has_target = objective.has_maximum if objective.external else load.has_target
        hours, target = (objective.done, objective.maximum) if has_target else (None, None)
        target_done = memory.target_done == objective.key
        if has_target and None in (hours, target) and not target_done and eligible:
            eligible = None  # unknown progress: left as it is
        actual_w = read_watts(self._state(load.power_sensor))
        nominal = load.nominal_w
        if load.power_sensor is None and load.circuit_sensor is not None:
            # Its own meter always wins; otherwise the power learned from its circuit.
            nominal = learned_power(memory.learned) or nominal
            circuit = self._circuits.get(load.circuit_sensor)
            if load.is_climate and is_on and circuit is not None:
                # A compressor's power varies: never count less than its share of the circuit.
                share = circuit / max(self._circuit_on.get(load.circuit_sensor, 1), 1)
                actual_w = max(nominal, share)
        regulator = None
        switched_off = memory.switched_off and not self.shadow and is_on is False
        if load.regulable:
            # SolarSplit never switches it: its switch only says whether it can draw power
            # (off: a safety cut, for example). Its power must be known, never taken as 0 W.
            kind = LoadKind.REGULABLE
            auto = entity_has_state(self._state(load.mode_entity), load.auto_state)
            current = read_number(self._state(load.limit_entity))
            if current is not None and current >= load.limit_max:
                memory.lowered = False  # back at its maximum, whoever put it there
            available = None not in (is_on, auto, current, actual_w)
            regulator = Regulator(
                auto=bool(auto), current=current or 0.0, minimum=load.limit_min, maximum=load.limit_max,
                threshold=load.limit_threshold, interval=load.limit_interval,
                written=memory.limit_written, lowered=memory.lowered,
                output=read_number(self._state(load.output_entity)),
            )
            manual, switched_off = False, is_on is False
        else:
            variable = load.variable_entity is not None and entity_is_on(self._state(load.variable_entity))
            kind = LoadKind.VARIABLE if variable else LoadKind.RELAY
            # Unknown data is unknown, never 0 W: a variable load whose power or regulation
            # entity cannot be read is left as it is.
            available = is_on is not None and variable is not None and not (
                variable and load.power_sensor is not None and actual_w is None
            )
        # Unknown urgency is not urgency: the normal order is the safe one.
        urgent = load.urgency_entity is not None and entity_is_on(self._state(load.urgency_entity)) is True
        urgency_priority = load.urgency_priority if load.urgency_entity else None
        saturated_since = memory.saturated_since
        accepts: bool | None = None
        rated_w: float | None = None
        if load.id in self.heater_ids:
            # Cooperative: TankWise's own urgency replaces the urgency entity, and it says
            # whether the tank takes heat. A TankWise that does not say it (older) still
            # says when the tank is full: saturated now, without waiting to see it in the
            # surplus.
            if (level := self._peer_urgency()) is not None:
                urgent, urgency_priority = level == URGENCY_CRITICAL, load.urgency_priority
            accepts, rated_w = self._peer_accepts(), self._peer_rated()
            if accepts is None and self._peer_full():
                saturated_since = min(saturated_since or now, now - self.engine_config.saturation_time)
        hot_water = load.id in self.heater_ids and self._urgency_of(self._heater_session)[1]
        # A grid allowance in force, and the participant wanting no sun. The allowance wins:
        # what the participant asks from the grid is never blocked.
        allowance_w = self.allowance.watts if self.allowance is not None and load.id == self.heater_first else 0.0
        opt_out = load.id in self.heater_ids and self.opt_out is not None and self.allowance is None
        rank = 0
        stop = run = hold = False
        if load.switched:
            requests = self.requests[load.id]
            stop = memory.stopped is not None
            if (session := self.switched.get(load.id)) is not None:
                # Cooperative: the participant's urgency replaces the urgency entity, and
                # its requests switch the load whatever the surplus.
                level, hot = self._urgency_of(session)
                if level is not None:
                    urgent, urgency_priority, hot_water = level == URGENCY_CRITICAL, load.urgency_priority, hot
                need = self._load_need(load)
                self._policies[load.id] = str((need or {}).get("policy") or "")
                run, hold = requests.running(now), requests.holding(now) is not None
        order = self.settings[CONF_COOPERATIVE_ORDER]
        if load.id in self.switched:
            rank = 2 if order == ORDER_REGULABLE_FIRST else 0
        elif load.id in self.heater_ids:
            rank = 0 if order == ORDER_REGULABLE_FIRST else 2
        else:
            rank = 1
        if not self.switched or not self.heater_ids:
            rank = 0  # the order only tells a switched participant's load from a regulable one's
        return LoadState(
            id=load.id,
            priority=load.priority,
            nominal_w=nominal,
            is_on=bool(is_on),
            actual_w=actual_w,
            kind=kind,
            managed=memory.managed,
            available=available,
            manual=manual,
            switched_off=switched_off,
            owned=owned,
            global_ok=True if not load.respect_global else global_on,
            eligible=eligible,
            no_skip=load.no_skip,
            min_on=load.min_on,
            min_off=load.min_off,
            on_delay=load.on_delay,
            off_delay=load.off_delay,
            last_change=memory.last_change,
            on_since=memory.on_since,
            off_since=memory.off_since,
            regulator=regulator,
            hours_today=hours,
            target_hours=target,
            target_done=target_done,
            in_season=self._in_season(load, season),
            on_demand=load.on_demand,
            request=memory.request,
            request_first=load.request_first,
            solar=self.solar,
            min_pending=objective.open(now),
            min_priority=load.min_priority or None,
            urgent=urgent,
            urgency_priority=urgency_priority,
            saturated_since=saturated_since,
            accepts=accepts,
            rated_w=rated_w,
            stop=stop,
            run=run,
            hold=hold,
            requested=memory.requested,
            hot_water=hot_water,
            rank=rank,
            allowance_w=allowance_w,
            opt_out=opt_out,
        )

    def _feed_state(self, load: LoadConfig, global_on: bool | None, now: float, season: str | None) -> LoadState:
        """Engine input for a grid-feed load: never switched, known only by the power it draws."""
        memory = self.memory[load.id]
        meter = self._state(load.power_sensor)
        actual_w = read_watts(meter)
        # "On" is drawing power: it counts its time on today, like any other load.
        drawing = None if actual_w is None else actual_w > self.engine_config.feed_idle
        day_start = _occurrence(load.day_start, dt_util.utc_from_timestamp(now), after=False).timestamp()
        memory.new_day(self._today, day_start, self._midnight)
        was_drawing = memory.last_seen
        memory.observe(drawing, meter, detect_off=False, midnight=self._midnight, solar=self.solar, now=now)
        if load.auto_manage and not memory.managed and (
            (was_drawing and drawing is False) or (memory.rearm_at is not None and now >= memory.rearm_at)
        ):
            self.set_managed(load.id, True)
        self.objectives[load.id] = self._objective(load, memory, now)
        # Available for surplus: the usage condition and the availability entity (the car is
        # plugged in, the charger is in its eco mode). Unknown is unknown: nothing is reserved.
        conditions = [
            entity_has_state(self._state(entity), state)
            for entity, state in (
                (load.condition_entity, load.condition_state), (load.available_entity, load.available_state),
            ) if entity is not None
        ]
        eligible = False if False in conditions else None if None in conditions else True
        # The voltage sensor turns the currents into power; while it is unknown the fixed voltage does.
        volts = read_number(self._state(load.feed_voltage_sensor)) or load.feed_voltage
        minimum = load.feed_min_power or load.feed_min_current * volts
        maximum = max(load.feed_max_power or load.feed_max_current * volts, minimum)
        return LoadState(
            id=load.id,
            priority=load.priority,
            nominal_w=maximum,
            is_on=bool(drawing),
            actual_w=actual_w,
            kind=LoadKind.GRID_FEED,
            managed=memory.managed,
            # Unknown data is unknown, never 0 W; and without MQTT it cannot be told anything.
            available=actual_w is not None and self._mqtt_ready(),
            global_ok=True if not load.respect_global else global_on,
            eligible=eligible,
            last_change=memory.last_change,
            in_season=self._in_season(load, season),
            solar=self.solar,
            # Unknown urgency is not urgency: the normal order is the safe one.
            urgent=load.urgency_entity is not None and entity_is_on(self._state(load.urgency_entity)) is True,
            urgency_priority=load.urgency_priority if load.urgency_entity else None,
            saturated_since=memory.saturated_since,
            saturated_w=memory.saturated_w,
            feed=GridFeed(minimum, maximum),
        )

    def _mqtt_ready(self) -> bool:
        """Whether Home Assistant's MQTT integration is set up: its publish service exists."""
        return self.hass.services.has_service(MQTT_DOMAIN, "publish")

    async def _async_publish_feeds(
        self, now: float, reserving: bool, meas: Measurements | None, decision: Decision, states: list[LoadState]
    ) -> dict[str, FeedView]:
        """Publish the grid every grid-feed load is told: the real one plus what the loads ahead still claim.

        Only the real grid, with nothing reserved, while the load is not walked by the engine
        (not available, not managed, no solar production, loop paused) and in a maintenance
        window: the load then behaves as it would alone. Nothing at all while the grid is
        unknown, so the load's own watchdog acts, nor in shadow mode, nor without MQTT.
        """
        names = {load.id: load.name for load in self.loads}
        views: dict[str, FeedView] = {}
        for load, state in zip(self.loads, states, strict=True):
            if not load.grid_feed:
                continue
            mqtt = self._mqtt_ready()
            self._mqtt_issue(load, missing=not mqtt)
            grid = decision.feeds.get(load.id)
            reserved = grid is not None and self.window is None and reserving
            real = None if meas is None else -meas.net_now
            reserve = grid.reserve if reserved else 0.0
            # The import a grid allowance covers is not told: the load would give way to it.
            allowed = grid.allowed if reserved else 0.0
            virtual = None if real is None else real + reserve - allowed
            publishing = virtual is not None and mqtt and not self.shadow and bool(load.feed_topic)
            views[load.id] = FeedView(
                real, reserve, {names[i]: round(watts) for i, watts in grid.sources} if reserved else {},
                virtual, publishing, state.feed.minimum, state.available and state.eligible is True,
            )
            sent = self._feed_sent.get(load.id)
            interval = max(load.feed_interval, self.settings[CONF_CYCLE_INTERVAL])
            if not publishing or (sent is not None and now - sent < interval - FEED_SLACK):
                continue
            try:
                await self.hass.services.async_call(
                    MQTT_DOMAIN, "publish",
                    {"topic": load.feed_topic, "payload": str(round(virtual)), "retain": load.feed_retain},
                    blocking=True,
                )
            except (HomeAssistantError, vol.Invalid) as err:
                if load.id not in self._feed_failed:
                    _LOGGER.warning("Could not publish the grid of %s to %s: %s", load.name, load.feed_topic, err)
                self._feed_failed.add(load.id)
                continue
            self._feed_failed.discard(load.id)
            self._feed_sent[load.id] = now
        return views

    def _mqtt_issue(self, load: LoadConfig, missing: bool) -> None:
        """A repair issue while a grid-feed load cannot publish because MQTT is not set up."""
        issue_id = f"{ISSUE_MQTT}_{load.id}"
        if not missing:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self.hass, DOMAIN, issue_id, is_fixable=False, severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_MQTT, translation_placeholders={"load": load.name},
        )

    def _block_until(self, load: LoadConfig, memory: LoadMemory) -> float | None:
        """When a load's external-off block ends by itself: the next start of its objective's day.

        None when it is not blocked, or when the block is kept across days.
        """
        if not memory.switched_off or memory.blocked_since is None or not load.clear_block:
            return None
        return _occurrence(load.day_start, dt_util.utc_from_timestamp(memory.blocked_since), after=True).timestamp()

    def _update_block(self, load: LoadConfig, memory: LoadMemory, now: float) -> None:
        """Date a load's external-off block, end it when its objective's day changes, and tell the user.

        Only for the loads SolarSplit switches: a regulable load is blocked by its own
        switch for as long as it is off, and never longer. The block ends like including
        the load again: its state is adopted, so it is neither manual nor ours.
        """
        if not memory.switched_off:
            memory.blocked_since = None
        elif memory.blocked_since is None:
            # A block saved by a version that did not date it: since its last change.
            memory.blocked_since = memory.last_change if memory.last_change is not None else now
        until = self._block_until(load, memory) if load.switched else None
        if until is not None and now >= until:
            _LOGGER.info("The external switch-off block of %s ended with the day change", load.name)
            memory.switched_off, memory.blocked_since, memory.commanded = False, None, None
        self._block_issue(load, memory)

    def _block_view(self, load: LoadConfig) -> tuple[float | None, float | None]:
        """Since when a load is blocked by an external switch-off and when that ends, as the entities show it."""
        memory = self.memory[load.id]
        if not (load.switched and memory.switched_off and memory.managed and not self.shadow):
            return None, None
        return memory.blocked_since, self._block_until(load, memory)

    def _block_issue(self, load: LoadConfig, memory: LoadMemory) -> None:
        """A repair issue while a load is blocked because something else switched it off."""
        issue_id = f"{ISSUE_SWITCHED_OFF}_{load.id}"
        since, until = self._block_view(load)
        if since is None:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        placeholders = {"load": load.name, "since": _clock(since)}
        if until is not None:
            placeholders["until"] = _clock(until)
        ir.async_create_issue(
            self.hass, DOMAIN, issue_id, is_fixable=False, severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_SWITCHED_OFF if until is not None else ISSUE_SWITCHED_OFF_KEPT,
            translation_placeholders=placeholders,
        )

    def clear_issues(self) -> None:
        """Remove the repair issues of the loads (on unload)."""
        for load in self.loads:
            ir.async_delete_issue(self.hass, DOMAIN, f"{ISSUE_SWITCHED_OFF}_{load.id}")
            ir.async_delete_issue(self.hass, DOMAIN, f"{ISSUE_SAFETY_STOP}_{load.id}")
            if load.grid_feed:
                ir.async_delete_issue(self.hass, DOMAIN, f"{ISSUE_MQTT}_{load.id}")
        for issue_id in EXPORT_ISSUES:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        ir.async_delete_issue(self.hass, DOMAIN, ISSUE_GRID_DIFFERENCE)

    async def _async_update_forecast(self, now: float) -> None:
        """Read the solar forecast of the chosen entries every few minutes; None without one."""
        entries = self.settings[CONF_FORECAST_ENTRIES]
        if not entries:
            self.forecast = None
            return
        # Until it arrives (it takes a few minutes after a start) it is read every cycle,
        # so the plan is made again as soon as it does.
        if (
            self.forecast is not None and self._forecast_read is not None
            and now - self._forecast_read < FORECAST_REFRESH
        ):
            return
        self._forecast_read = now
        self.forecast = await async_read_forecast(self.hass, entries)

    def _planning_forecast(self) -> dict[float, float] | None:
        """The forecast the plan and the surplus forecast count on: corrected hour by hour, if the option is on.

        The only place where the correction is applied. `self.forecast` stays the original
        one: the possible production, the forecast factor and the estimated curtailment
        use that, and so does what the correction itself learns from.
        """
        if self.forecast is None or not self.settings[CONF_FORECAST_CORRECTION]:
            return self.forecast
        return self.correction.corrected(self.forecast, dt_util.get_default_time_zone())

    def _plan(self, now: float, states: list[LoadState]) -> None:
        """Plan the grid hours of the loads whose minimum is missing, when what it depends on changes.

        It is replanned every hour, when a price sensor or the solar forecast updates, and when the set of
        loads to plan, their priority, power, minimum or deadline change; not when
        the hours done move, so a plan holds within the hour.
        """
        requests: list[Request] = []
        for load, state in zip(self.loads, states, strict=True):
            objective = self.objectives[load.id]
            if not (state.min_pending and state.managed and state.kind is LoadKind.RELAY):
                continue
            requests.append(Request(
                load.id, state.plan_priority, state.nominal_w, objective.pending or 0.0,
                objective.deadline or now,
            ))
        hour = dt_util.as_local(dt_util.utc_from_timestamp(now)).replace(minute=0, second=0, microsecond=0)
        buy = self._state(self.settings[CONF_BUY_PRICE_SENSOR])
        sell = self._state(self.settings[CONF_SELL_PRICE_SENSOR])
        key = (
            hour.timestamp(),
            None if buy is None else buy.last_updated, None if sell is None else sell.last_updated,
            None if self.forecast is None else tuple(sorted(self.forecast.items())),
            tuple(
                (r.load_id, r.priority, round(r.power_w), r.deadline, self.objectives[r.load_id].minimum)
                for r in requests
            ),
            # The hourly factors only change when an hour closes: no replan within the hour.
            self.correction.factors if self.settings[CONF_FORECAST_CORRECTION] else None,
        )
        if key == self._plan_key:
            return
        self._plan_key = key
        if not requests:
            self.plans = {}
            return
        today = hour.date()
        forecast = self._planning_forecast()
        covered = {dt_util.as_local(dt_util.utc_from_timestamp(t)).date() for t in forecast or {}}
        slots: list[Slot] = []
        start = hour
        while start.timestamp() < max(r.deadline for r in requests):
            buy_price, estimated = _price_at(buy, start, today)
            sell_price, _ = _price_at(sell, start, today)
            surplus, source = expected_surplus(
                start, forecast, covered, self.base, self.settings[CONF_BASE_LOAD], self.profile
            )
            slots.append(Slot(
                start.timestamp(), start.timestamp() + 3600, buy_price, sell_price, surplus, estimated, source,
            ))
            start = dt_util.as_local(start + timedelta(hours=1))
        for i, request in enumerate(requests):
            load = self.load(request.load_id)
            if load.window_start and load.window_end:
                preferred = frozenset(
                    slot.start for slot in slots
                    if _in_window(dt_util.as_local(dt_util.utc_from_timestamp(slot.start)),
                                  load.window_start, load.window_end)
                )
                requests[i] = replace(request, preferred=preferred)
        self.plans = plan(now, slots, requests, self.grid_cap)

    def _update_reserve(self, now: float, states: list[LoadState]) -> None:
        """Surplus the loads ahead of the water heater count on, per hour, from the plans.

        The water heater is the first regulable load in the priority walk. A load with a
        plan is ahead of it while its place in the walk is before it (its priority until
        the minimum, against the heater's priority or, while urgent, its urgency priority).
        Without a regulable load every plan counts. Only the hours the plans cover with
        the expected surplus count: grid fill takes no surplus.
        """
        regulable = sorted((state for state in states if state.regulator is not None), key=lambda s: s.order)
        reference = regulable[0] if regulable else None

        def ahead(reference: LoadState | None) -> dict[str, float]:
            return {
                state.id: state.nominal_w for state in states
                if state.id in self.plans and (reference is None or state.order < reference.order)
            }

        self.reserve = reserved_surplus(now, self.plans, ahead(reference))
        self.reserve_reference = None if reference is None else reference.id
        self.reserve_urgent = reference is not None and reference.urgent and reference.urgency_priority is not None
        calm = replace(reference, urgent=False) if self.reserve_urgent else reference
        self.reserve_if_not_urgent = (
            reserved_surplus(now, self.plans, ahead(calm)) if self.reserve_urgent else self.reserve
        )

    def _fill(self, state: LoadState, now: float) -> LoadState:
        """Mark a load whose plan counts on this hour, and a relay load it fills from the grid."""
        current = self.plans.get(state.id)
        if (
            state.min_pending and state.urgent and state.kind is LoadKind.RELAY and state.eligible is True
            and self._policies.get(state.id) == POLICY_GRID_ALLOWED and state.id in self.switched
            and not self.provisional
        ):
            # Its participant says the urgent hours may come from the grid now.
            planned = current is not None and current.planned_at(now)
            return replace(state, planned=planned, grid_fill=Reason.GRID_FILL_URGENT)
        if current is None or not current.planned_at(now) or not state.min_pending:
            return state
        state = replace(state, planned=True)
        if (
            not current.fill_at(now) or self.provisional
            or state.eligible is not True or state.kind is not LoadKind.RELAY
        ):
            return state
        return replace(state, grid_fill=Reason.GRID_FILL if current.priced else Reason.GRID_FILL_NO_PRICE)

    def _startup_inputs(self) -> list[str]:
        """The entities a decision depends on, whose state must be known before the first one.

        The conditions (global condition, season, export-limited entity) and, for every
        load with its Manage switch on, its own entity and the ones that say whether it
        may run and how far its objective is. Not the meters (grid, PV, power sensors),
        the prices nor the forecast: without them nothing is decided anyway, and no load
        is shown as blocked.
        """
        settings = self.settings
        inputs = [settings[CONF_GLOBAL_CONDITION], settings[CONF_SEASON_ENTITY]]
        if self.export_mode != EXPORT_MODE_MANAGE:
            inputs.append(settings[CONF_ZERO_INJECTION_ENTITY])
        for load in self.loads:
            if not self.memory[load.id].managed:
                continue
            inputs += [
                load.entity_id, load.condition_entity, load.hours_sensor, load.deadline_entity,
                load.urgency_entity, load.available_entity,
                load.min_entity if load.has_minimum else None,
                load.target_entity if load.has_target else None,
            ]
            if load.regulable:
                inputs += [load.mode_entity, load.limit_entity]
        return list(dict.fromkeys(entity_id for entity_id in inputs if entity_id))

    def _startup_pending(self) -> list[str]:
        """The input entities that have no usable state yet."""
        return [
            entity_id for entity_id in self._startup_inputs()
            if (state := self._state(entity_id)) is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)
        ]

    def _still_starting(self, now: float) -> bool:
        """Whether the start-up window is open: it closes for good, and says what it could not wait for."""
        if not self.starting:
            return False
        pending = self._startup_pending()
        if pending and now - self._started < STARTUP_WAIT:
            return True
        self.starting = False
        if pending:
            _LOGGER.warning(
                "Still without a state %d s after the start, used as they are: %s",
                STARTUP_WAIT, ", ".join(pending),
            )
        return False

    def _starting_result(self, now: float) -> CycleResult:
        """A cycle of the start-up window: nothing is read into the memory, decided, switched or measured."""
        loads = {}
        self.unmanaged = {load.id: NOT_UNAVAILABLE for load in self.loads}
        for load in self.loads:
            memory = self.memory[load.id]
            state = None if load.grid_feed else self._state(load.entity_id)
            loads[load.id] = LoadView(
                LOAD_STARTING, Reason.STARTING, None if state is None else load_is_on(state),
                read_watts(self._state(load.power_sensor)) or 0.0,
                on_today=memory.on_time(now, self._midnight) / 3600, effective_priority=load.priority,
            )
        return CycleResult(
            time=now, mode=MODE_STARTING, shadow=self.shadow, export_w=None, import_w=None, assigned_w=0,
            decision=Decision(None, reason=Reason.STARTING), loads=loads,
            grid_source=self.grid_source, backup_switches=self.backup_switches,
        )

    async def _async_update_data(self) -> CycleResult:
        """Run one control cycle."""
        now = dt_util.utcnow().timestamp()
        self._today = dt_util.now().date().isoformat()
        self._midnight = dt_util.start_of_local_day().timestamp()
        if self._still_starting(now):
            # Right after a start some entities have no state yet: deciding with them would
            # show loads as blocked, and raise issues, for something that is not real.
            return self._starting_result(now)
        grid = self._grid(now)

        global_entity = self.settings[CONF_GLOBAL_CONDITION]
        global_on = True if global_entity is None else entity_is_on(self._state(global_entity))
        elapsed = 0.0 if self._last_cycle is None else min(max(now - self._last_cycle, 0.0), 120.0)
        self._last_cycle = now
        try:
            self._compare_meters(now, elapsed)
        except Exception:  # it only observes: never let it stop the control loop
            _LOGGER.exception("Could not compare the grid meters")
        # The entity that is on while something else limits the export. With a limit
        # SolarSplit manages itself it is not read: SolarSplit knows when it limits.
        zero_entity = None if self.export_mode == EXPORT_MODE_MANAGE else self.settings[CONF_ZERO_INJECTION_ENTITY]
        zero_injection = False if zero_entity is None else entity_is_on(self._state(zero_entity))
        pause_reason = Reason.PAUSED
        if not self.active:
            mode = MODE_PAUSED
        elif zero_injection is None:
            mode, pause_reason = MODE_PAUSED, Reason.MODE_UNKNOWN
        elif zero_injection:
            mode = MODE_ZERO_INJECTION
        else:
            mode = MODE_NORMAL
        self.solar = self._solar_production(now)
        if not self.solar and (
            mode == MODE_NORMAL or (mode == MODE_ZERO_INJECTION and self.export_mode == EXPORT_MODE_FOLLOW)
        ):
            # Without solar production there is nothing to limit nor to probe.
            mode = MODE_NO_SOLAR

        self.window = self._update_maintenance(now)
        self._update_sessions()
        self._update_requests(now)
        self._update_heater_requests(now)
        self._read_circuits(now)
        season = self._season()
        states = [self._load_state(load, global_on, now, season) for load in self.loads]
        meas = None
        if grid is not None:
            export_w, import_w, averages = self._smoothed(now, *grid, {s.id: s.consumption for s in states})
            meas = Measurements(export_w, import_w, *grid)
            states = [replace(s, average_w=averages[s.id]) for s in states]
        await self._async_update_forecast(now)
        # With forecast entries, a plan made without the forecast after a start is provisional:
        # it may book grid hours the sun will cover. No grid fill until the forecast arrives,
        # or for FORECAST_WAIT at most.
        self.provisional = bool(self.settings[CONF_FORECAST_ENTRIES]) and self.forecast is None and (
            now - self._started < FORECAST_WAIT
        )
        # An hour of production against the forecast is closed when the next one starts: the
        # hourly factors change here and nowhere else.
        local_hour = dt_util.as_local(dt_util.utc_from_timestamp(now)).replace(minute=0, second=0, microsecond=0)
        self.correction.close(local_hour.timestamp())
        self._plan(now, states)
        states = [self._fill(state, now) for state in states]
        self._update_reserve(now, states)
        # No load is switched during a maintenance window, whatever opened it (the entity, or
        # a device of a load that is unavailable or has restarted), nor right after the grid
        # reading changed of sensor; the delays start again afterwards.
        hold = None
        if self.window is not None and self.window.blocking:
            hold = Reason.MAINTENANCE
        elif self._source_hold(now):
            hold = Reason.SOURCE_CHANGE
        pv_w = read_watts(self._state(self.settings[CONF_PV_SENSOR]))
        confirm = self._export_confirmation()
        if self.export_mode == EXPORT_MODE_MANAGE and not self.shadow and self._export_may_act():
            await self._async_export_confirm(now, confirm)
        export, order, offered, sharing = self._export_decide(
            now, mode, bool(zero_injection), grid, meas, pv_w, elapsed,
            sum(state.consumption for state in states if state.controlled),
            confirm, self._absorbing(states),
        )
        # The actuator is often an automation or a script: nothing is written before Home
        # Assistant has started (they would not run yet), nor once it is stopping.
        if order is not None and self._export_may_act():
            await self._async_export_apply(order, now)
        if export.limited and mode == MODE_NORMAL:
            mode = MODE_ZERO_INJECTION
        # While the export is limited the engine keeps sharing: with the real grid during a
        # release to measure, or with the estimated curtailment offered on top of it.
        active = mode in (MODE_NORMAL, MODE_NO_SOLAR) or (mode == MODE_ZERO_INJECTION and sharing)
        engine_meas = meas
        if meas is not None and offered > 0:
            engine_meas = Measurements(
                meas.export_w + offered, meas.import_w,
                None if meas.export_now_w is None else meas.export_now_w + offered, meas.import_now_w,
            )
        decision = decide(
            now, engine_meas, states, self.engine_config,
            self.last_action, active=active, pause_reason=pause_reason,
            hold=hold, direct=self.active,
        )
        self._last_meas = meas
        self._export_observe(meas, states, decision)
        for load in self.loads:
            memory = self.memory[load.id]
            memory.on_since = decision.on_since.get(load.id)
            memory.off_since = decision.off_since.get(load.id)
            # In a maintenance window a regulable load's draw is not trusted: never saturated.
            memory.saturated_since = None if self.window else decision.saturated_since.get(load.id)
            memory.saturated_w = None if self.window else decision.saturated_w.get(load.id)
            memory.requested = load.id in decision.requested
            if load.id in decision.target_reached:
                memory.target_done = self.objectives[load.id].key
        for state in states:
            if state.regulator is not None and state.controlled and self.solar:
                # The import a grid allowance covers is grid energy, not sun.
                # With the grid unknown, all of the allowance is taken as grid.
                grid_w = state.allowed(meas.import_w if meas is not None else math.inf, state.consumption)
                self.memory[state.id].solar_today += (state.consumption - grid_w) * elapsed / 3_600_000
        if meas is not None and self.window is None:
            # What managed loads could use, even the power of grid fill: the hour's surplus.
            used = sum(state.consumption for state in states if state.controlled or state.filling)
            local = dt_util.as_local(dt_util.utc_from_timestamp(now))
            self.profile.add(self._today, local.hour, meas.export_w - meas.import_w + used)
            if pv_w is not None:
                # The house's base load: what it uses without any of SolarSplit's loads.
                loads = sum(state.consumption for state in states if state.available)
                self.base.add(self._today, local.hour, pv_w + meas.import_w - meas.export_w - loads)

        for load_id, value in decision.writes.items():
            await self._async_write_limit(self.load(load_id), value, now)
        if decision.action is not Action.NONE and decision.load_id is not None:
            # Kept for the entities and the card: the decision sensor goes back to `none` a cycle later.
            self.last_switch = {
                "action": decision.action.value, "load": decision.load_id, "reason": decision.reason.value,
                "time": now, "shadow": self.shadow,
            }
        if decision.action is not Action.NONE and not self.shadow:
            await self._async_execute(decision, now)
        feeds = await self._async_publish_feeds(now, active and mode != MODE_NO_SOLAR, meas, decision, states)
        self._save_memory_if_due(now)
        try:
            self._after_requests(now, states, decision)
            self._publish_coordination(now, mode, meas, states)
            self._publish_switched(now, states, decision)
        except Exception:  # never let the messages stop the control loop
            _LOGGER.exception("Could not publish the coordination data")
        try:
            self._record_metrics(now, elapsed, meas, states, decision, export)
            self._metrics_failed = False
        except Exception:  # measuring never stops nor changes the control loop
            if not self._metrics_failed:
                _LOGGER.exception("Could not record the metrics of this cycle")
            self._metrics_failed = True

        return CycleResult(
            time=now, mode=mode, shadow=self.shadow,
            export_w=meas.export_w if meas else None, import_w=meas.import_w if meas else None,
            assigned_w=self._assigned_power(states),
            decision=decision,
            maintenance=self.window,
            grid_source=self.grid_source,
            backup_switches=self.backup_switches,
            grid_difference=self.meter_difference.value,
            export=export,
            loads={
                s.id: self._view(
                    s, decision, self.memory[s.id].on_time(now, self._midnight) / 3600,
                    self.objectives.get(s.id), self.plans.get(s.id), feeds.get(s.id),
                    *self._block_view(self.load(s.id)), *self._request_view(s.id, now),
                )
                for s in states
            },
        )

    # ------------------------------------------------------------------
    # Export control (docs/export-control.md)
    # ------------------------------------------------------------------

    def _export_decide(
        self, now: float, mode: str, follow_on: bool, grid: tuple[float, float] | None,
        meas: Measurements | None, pv_w: float | None, elapsed: float, taken_w: float = 0.0,
        confirm: str | None = None, absorbing: bool | None = None,
    ) -> tuple[ExportView, ManageOutput | None, float, bool]:
        """Export control for this cycle.

        Returns what the entities show, the order for the actuator (only with a limit
        SolarSplit manages, outside shadow mode and while the actuator works), the W of
        estimated curtailment the engine may hand out as surplus, and whether the engine
        keeps sharing while the export is limited. `taken_w` is what the managed loads
        draw of the surplus now, `confirm` what the confirmation entity says (None without
        one) and `absorbing` whether a regulable or grid-feed load is taking surplus.
        """
        self._export_issue()
        forecast_w = forecast_power(self.forecast, now)
        factor = self.forecast_factor.value
        possible = None if forecast_w is None else forecast_w * factor
        estimate = curtailment(possible, pv_w)
        view = ExportView(possible_w=possible, factor=factor)
        order: ManageOutput | None = None
        offered, sharing = 0.0, False
        learn = True
        if self.export_mode == EXPORT_MODE_MANAGE:
            config = self._export_config
            if now < self._export_fault_until:
                # The actuator failed: nothing is limited until it is tried again; the
                # release is still owed if it could not be given.
                order = ManageOutput(PHASE_FREE, REASON_NONE, config.percent_max if config.percent else None)
            else:
                hour = dt_util.as_local(dt_util.utc_from_timestamp(now)).replace(minute=0, second=0, microsecond=0)
                condition_entity = self.settings[CONF_EXPORT_CONDITION]
                percent_now = None
                if config.percent:
                    percent_now = read_number(self._state(self.settings[CONF_EXPORT_NUMBER]))
                order = manage_step(config, self._export_state, ManageInput(
                    now=now, select=self.export_select, enabled=self.active, solar=self.solar,
                    export_w=None if grid is None else grid[0], import_w=None if grid is None else grid[1],
                    price=_price_now(self._state(self.settings[CONF_SELL_PRICE_SENSOR]), hour),
                    condition=True if condition_entity is None else entity_is_on(self._state(condition_entity)),
                    takeable_w=self._export_takeable, wanting=self._export_wanting, probe_w=self._export_probe_w,
                    pv_w=pv_w, percent_now=percent_now,
                ))
                if order.cause is not None:
                    level = logging.INFO if order.cause in (CAUSE_NO_SOLAR, CAUSE_PAUSED) else logging.WARNING
                    _LOGGER.log(level, "The export limit is released: %s", order.cause)
            if self.shadow:
                # Shadow mode never touches the inverter: it only says what it would do.
                view = replace(view, would_limit=order.phase != PHASE_FREE, phase=order.phase)
                order = None
            else:
                held = None
                if order.limited:
                    # What the limit holds back: what was exported when it was set, less what
                    # the loads have taken since or, with a limit in %, the production
                    # possible less the real one.
                    measured = None if config.percent else self._export_state.measured_w
                    if measured is not None:
                        if self._export_snapshot[0] != self._export_state.window_end:
                            self._export_snapshot = (self._export_state.window_end, taken_w)
                        measured = max(measured - max(taken_w - self._export_snapshot[1], 0.0), 0.0)
                    held = measured if measured is not None else estimate
                if order.limited and self.settings[CONF_EXPORT_USE_CURTAILED]:
                    # Loads first, curtailment after: the sun the limit holds back is offered
                    # to the engine as surplus, so a load that waits takes it. The estimate
                    # that follows the production now is the one to trust (it sees the sun
                    # grow under the limit, and falls by itself once a load takes it); without
                    # it, what was measured. Never during a release to measure: the grid
                    # shows the real surplus then. The probing ramps the offer and withdraws
                    # it if the grid imports, as in follow mode.
                    source = estimate if estimate is not None else held
                    offered = probe_step(
                        self._probe_config, self._probe, now, source if order.phase == PHASE_LIMITED else None,
                        None if meas is None else meas.import_w, self.last_action,
                    )
                    if meas is not None:
                        # On top of what the grid still shows exported (the smoothing window
                        # right after the limit, the target of a limit in %), never twice.
                        offered = max(offered - meas.export_w, 0.0)
                else:
                    probe_reset(self._probe)
                view = replace(
                    view, limited=order.limited, reason=order.reason, phase=order.phase, percent=order.percent,
                    curtailed_w=held if order.limited else 0.0, offered_w=offered,
                    retry_at=self._probe.backoff_until if self._probe.backoff_until > now else None,
                )
                sharing = True
                pending = self.export_pending
                if order.phase == PHASE_FREE and confirm == CONFIRM_LIMITED:
                    # The inverter is still limited: released by SolarSplit and not done yet,
                    # or limited by something else. Never shown as free, and what it holds
                    # back is never offered to the loads: the grid shows the real surplus.
                    releasing = pending is not None or self.export_commanded is True
                    view = replace(
                        view, limited=True, curtailed_w=estimate, offered_w=0.0,
                        reason=REASON_RELEASING if releasing else REASON_FOLLOW,
                        phase=PHASE_RELEASING if releasing else PHASE_LIMITED,
                    )
                suspected = self._export_suspect(now, view, confirm, grid, pv_w, possible, absorbing)
                view = replace(
                    view, confirmation=confirm, suspected=suspected,
                    pending_since=None if pending is None else pending.since,
                    attempts=0 if pending is None else pending.attempts,
                )
                # The production teaches nothing while it may be held back: only with the
                # export free (never in a release to measure, shorter than the inverter's
                # answer), with the confirmation entity, if any, saying so, and with no
                # limit suspected.
                learn = view.phase == PHASE_FREE and confirm in (None, CONFIRM_FREE) and not self._suspect.watching
        else:
            limited = follow_on
            held: float | None = 0.0
            if limited:
                held = estimate if self.solar else 0.0
            if self.export_mode == EXPORT_MODE_FOLLOW and limited and mode == MODE_ZERO_INJECTION:
                # Probing needs the estimate; without it the loop only pauses, as it always did.
                sharing = estimate is not None
                offered = probe_step(
                    self._probe_config, self._probe, now, estimate, None if meas is None else meas.import_w,
                    self.last_action,
                )
            else:
                probe_reset(self._probe)
            view = replace(
                view, limited=limited, reason=REASON_FOLLOW if limited else REASON_NONE, curtailed_w=held,
                offered_w=offered,
                retry_at=self._probe.backoff_until if self._probe.backoff_until > now else None,
            )
        # The production can be compared with the forecast only while nothing may hold it
        # back and both are known: a reading that is missing is not 0 W.
        comparable = (
            learn and not view.limited and self.window is None and pv_w is not None and forecast_w is not None
        )
        if comparable and self.solar and mode in (MODE_NORMAL, MODE_PAUSED):
            # Hours without a limit teach how the real production compares with the forecast.
            self.forecast_factor.add(self._today, pv_w, forecast_w, elapsed)
        if comparable and mode in (MODE_NORMAL, MODE_PAUSED, MODE_NO_SOLAR):
            # The hourly correction learns in the cycles without solar production too: little
            # or nothing produced in an hour the forecast gives sun to (a shadow at dawn) is
            # what it has to learn, not time left unmeasured. The hour's production against
            # the Wh the original forecast gives that hour (not the interpolated power); an
            # hour the forecast does not list, or gives nothing to (the night), is not kept.
            local = dt_util.as_local(dt_util.utc_from_timestamp(now))
            start = local.replace(minute=0, second=0, microsecond=0).timestamp()
            hour_wh = (self.forecast or {}).get(start)
            if hour_wh is not None and hour_wh > 0:
                self.correction.add(start, local.date().isoformat(), local.hour, pv_w, hour_wh, elapsed)
        return view, order, offered, sharing

    def _export_observe(self, meas: Measurements | None, states: list[LoadState], decision: Decision) -> None:
        """What the next cycle's export decision needs from this one: what the loads could still take."""
        if self.export_mode != EXPORT_MODE_MANAGE:
            return
        try:
            samples = sorted(load_samples(states, decision, self.engine_config), key=lambda sample: sample.order)
            export_now = 0.0 if meas is None else max(meas.net_now, 0.0)
            self._export_takeable = spill_split(export_now, samples, self.engine_config.safety_margin)[0]
            wanting = [sample for sample in samples if sample.room_w > 0]
            self._export_wanting = frozenset(sample.id for sample in wanting)
            self._export_probe_w = (wanting[0].need_w or wanting[0].room_w) if wanting else 0.0
        except Exception:  # never let it stop the control loop: nothing can take, nothing wants
            _LOGGER.exception("Could not work out what the loads could take of the export")
            self._export_takeable, self._export_wanting, self._export_probe_w = 0.0, frozenset(), 0.0

    def _export_issue(self) -> None:
        """A repair issue while follow mode cannot estimate the curtailment (no PV sensor, or no forecast)."""
        if self._export_issue_checked:
            return
        self._export_issue_checked = True
        if self.export_mode == EXPORT_MODE_FOLLOW and (
            self.settings[CONF_PV_SENSOR] is None or not self.settings[CONF_FORECAST_ENTRIES]
        ):
            ir.async_create_issue(
                self.hass, DOMAIN, ISSUE_EXPORT_ESTIMATE, is_fixable=False, severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_EXPORT_ESTIMATE,
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_EXPORT_ESTIMATE)

    async def _async_export_apply(self, order: ManageOutput, now: float) -> None:
        """Tell the actuator what `order` asks for, and check that it did it.

        Only a change is written. An actuator SolarSplit never limited is never released:
        it is not its to touch. If it fails (an entity that cannot be used, a service that
        raises, a switch or a number that does not hold what was written), the export is
        released, nothing is limited for EXPORT_RETRY, and a repair issue says so.
        """
        percent = self.settings[CONF_EXPORT_ACTUATOR] == EXPORT_ACTUATOR_NUMBER_PERCENT
        try:
            if percent:
                await self._async_export_percent(order, now)
            elif order.limit != (self.export_commanded is True):
                if order.limit or self.export_commanded is True:
                    await self._async_export_command(order.limit, now)
                    _LOGGER.info("Export %s (%s)", "limited" if order.limit else "released", order.reason)
                    if order.limit:
                        self._export_window_release = None
                        self._export_close()  # a new limit: the release that was pending no longer matters
                    elif order.phase == PHASE_MEASURING:
                        # Shorter than the inverter's answer: nothing to confirm unless it stays released.
                        self._export_window_release = now
                    else:
                        self._export_note_release(now, order.cause or CAUSE_DECISION)
            elif order.limit:
                self._export_verify(now)
            if order.phase == PHASE_FREE and self._export_window_release is not None:
                # The limit ended during a release to measure: that release is now the real one.
                self._export_note_release(now, order.cause or CAUSE_DECISION, self._export_window_release)
                self._export_window_release = None
        except (HomeAssistantError, vol.Invalid) as err:
            _LOGGER.warning(
                "The export actuator failed (%s): the export is released and not limited for %d s (%s)",
                err, EXPORT_RETRY, CAUSE_ACTUATOR,
            )
            self._export_fault_until = now + EXPORT_RETRY
            self._export_state = ManageState()
            ir.async_create_issue(
                self.hass, DOMAIN, ISSUE_EXPORT_ACTUATOR, is_fixable=False, severity=ir.IssueSeverity.ERROR,
                translation_key=ISSUE_EXPORT_ACTUATOR, translation_placeholders={"error": str(err)},
            )
            await self.async_release_export(CAUSE_ACTUATOR)
            return
        if now >= self._export_fault_until and self._export_fault_until:
            self._export_fault_until = 0.0
        if self._export_fault_until == 0.0 and self.export_commanded is not None:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_EXPORT_ACTUATOR)

    def _export_entity(self, key: str) -> tuple[str, State]:
        """An entity of the actuator and its state; it must exist and be available."""
        entity_id = self.settings[key]
        state = self._state(entity_id)
        if entity_id is None or state is None or state.state == STATE_UNAVAILABLE:
            raise ExportActuatorError(f"{entity_id or key} is not available")
        return entity_id, state

    async def _async_export_command(self, limit: bool, now: float) -> None:
        """Limit or release the export with the actuator chosen (not a limit in %)."""
        actuator = self.settings[CONF_EXPORT_ACTUATOR]
        if actuator == EXPORT_ACTUATOR_SCRIPTS:
            entity_id, _ = self._export_entity(CONF_EXPORT_LIMIT_SCRIPT if limit else CONF_EXPORT_RELEASE_SCRIPT)
            await self.hass.services.async_call("script", "turn_on", {"entity_id": entity_id}, blocking=True)
        elif actuator == EXPORT_ACTUATOR_NUMBER_W:
            entity_id, state = self._export_entity(CONF_EXPORT_NUMBER)
            await async_set_limit(self.hass, entity_id, self._export_value(limit, state))
        else:
            entity_id, _ = self._export_entity(CONF_EXPORT_SWITCH)
            await async_switch_load(self.hass, entity_id, limit, "")
        self.export_commanded = limit
        self._export_written = now

    def _export_value(self, limit: bool, state: State) -> float:
        """The W written to the export limit: the limited value, or the free one (the entity's maximum without one)."""
        if limit:
            return float(self.settings[CONF_EXPORT_LIMITED_VALUE])
        if (free := self.settings[CONF_EXPORT_FREE_VALUE]) is not None:
            return float(free)
        try:
            return float(state.attributes["max"])
        except (KeyError, TypeError, ValueError):
            raise ExportActuatorError(f"{state.entity_id} has no maximum to release the export to") from None

    def _export_verify(self, now: float) -> None:
        """A switch or a number must still hold the limit some time after it was written."""
        if self._export_written is None or now - self._export_written < EXPORT_VERIFY:
            return
        actuator = self.settings[CONF_EXPORT_ACTUATOR]
        if actuator == EXPORT_ACTUATOR_SCRIPTS:
            return
        if actuator == EXPORT_ACTUATOR_NUMBER_W:
            entity_id, state = self._export_entity(CONF_EXPORT_NUMBER)
            value = read_number(state)
            step = float(state.attributes.get("step") or 1)
            held = value is not None and abs(value - self._export_value(True, state)) <= step
        else:
            entity_id, state = self._export_entity(CONF_EXPORT_SWITCH)
            held = entity_is_on(state) is True
        if not held:
            raise ExportActuatorError(f"{entity_id} does not hold the limit written to it")

    async def _async_export_percent(self, order: ManageOutput, now: float) -> None:
        """Write the production limit in % the loop asks for, when it moves by a step of the entity."""
        entity_id, state = self._export_entity(CONF_EXPORT_NUMBER)
        current = read_number(state)
        if current is None or order.percent is None:
            raise ExportActuatorError(f"{entity_id} cannot be read")
        top = self._export_config.percent_max
        if order.phase == PHASE_FREE and self.export_commanded is not True:
            return  # never lowered by SolarSplit: left as it is
        step = float(state.attributes.get("step") or 1)
        if abs(order.percent - current) < step and not (order.percent >= top > current):
            return
        written = await async_set_limit(self.hass, entity_id, order.percent)
        lowered = written < top
        if lowered != (self.export_commanded is True):
            _LOGGER.info("Export %s (%s)", "limited" if lowered else "released", order.reason)
            if not lowered:
                self._export_note_release(now, order.cause or CAUSE_DECISION)
        if lowered:
            self._export_close()
        self.export_commanded = lowered
        self._export_written = now

    async def async_release_export(self, cause: str) -> bool:
        """Release a limit SolarSplit set: on unload, when Home Assistant stops, and when the actuator fails.

        The inverter is never left limited with nobody watching it. Returns whether a
        release was ordered (now, or moments ago for a release to measure still in course).
        """
        if self.export_mode != EXPORT_MODE_MANAGE or self.shadow:
            return False
        now = dt_util.utcnow().timestamp()
        if self.export_commanded is not True:
            if self._export_window_release is None:
                return False
            # Released to measure moments ago, and it will not be limited again by this run.
            self._export_note_release(now, cause, self._export_window_release)
            self._export_window_release = None
            self._export_state = ManageState()
            return True
        try:
            if self.settings[CONF_EXPORT_ACTUATOR] == EXPORT_ACTUATOR_NUMBER_PERCENT:
                entity_id, _ = self._export_entity(CONF_EXPORT_NUMBER)
                await async_set_limit(self.hass, entity_id, self._export_config.percent_max)
                self.export_commanded = False
            else:
                await self._async_export_command(False, now)
        except (HomeAssistantError, vol.Invalid) as err:
            _LOGGER.error("Could not release the export (%s): %s", cause, err)
            return False
        self._export_state = ManageState()
        self._export_note_release(now, cause)
        _LOGGER.warning("The export limit is released: %s", cause)
        return True

    async def async_release_before_stop(self) -> None:
        """Home Assistant is about to stop: release the limit while everything still works.

        It runs as a shutdown job, before the stop event. At that event integrations
        close their connections (a Modbus client, for instance) and scripts are stopped,
        so an actuator that is an automation or a script would do nothing, in silence.
        Home Assistant does not wait for what the order started either: the wait here
        gives it time to end. It is cut short only when the confirmation entity said
        limited before the order and says free afterwards: that change is the release
        arriving. An entity that already said free proves nothing (a limit set moments
        ago may not show yet), so then, with no state or without an entity, the whole
        wait is kept. From here on no cycle touches the actuator.
        """
        self.stopping = True
        seen_limited = self._export_confirmation() == CONFIRM_LIMITED
        if not await self.async_release_export(CAUSE_STOP):
            return
        for _ in range(max(round(EXPORT_STOP_WAIT / EXPORT_STOP_POLL), 0)):
            if seen_limited and self._export_confirmation() == CONFIRM_FREE:
                break
            await asyncio.sleep(EXPORT_STOP_POLL)

    def _export_may_act(self) -> bool:
        """Whether the actuator may be written now: Home Assistant has started and is not stopping."""
        return self.hass.state is CoreState.running and not self.stopping

    def _export_confirmation(self) -> str | None:
        """What the confirmation entity says of the inverter's limiter; None in other modes or without one."""
        entity_id = self.settings[CONF_EXPORT_CONFIRM_ENTITY]
        if self.export_mode != EXPORT_MODE_MANAGE or entity_id is None:
            return None
        state = self._state(entity_id)
        return confirmation(None if state is None else state.state, self.settings[CONF_EXPORT_CONFIRM_FREE])

    def _export_note_release(self, now: float, cause: str, since: float | None = None) -> None:
        """A limit SolarSplit set has just been released: it stays pending until the inverter shows it.

        Without a confirmation entity nothing can show it: only a release made because
        Home Assistant stops is kept, to be repeated once after the start.
        """
        if self.export_pending is not None:
            return
        if self.settings[CONF_EXPORT_CONFIRM_ENTITY] is None and cause != CAUSE_STOP:
            return
        self.export_pending = PendingRelease(since=now if since is None else since, cause=cause)

    def _export_close(self) -> None:
        """Nothing is pending any more: confirmed, or replaced by a new limit."""
        self.export_pending = None
        self._export_boot = False
        self._export_confirmed = None
        ir.async_delete_issue(self.hass, DOMAIN, ISSUE_EXPORT_RELEASE)
        ir.async_delete_issue(self.hass, DOMAIN, ISSUE_EXPORT_CONFIRM)

    def _export_notice(self, issue_id: str, **placeholders: str) -> None:
        entity_id = self.settings[CONF_EXPORT_CONFIRM_ENTITY]
        ir.async_create_issue(
            self.hass, DOMAIN, issue_id, is_fixable=False, severity=ir.IssueSeverity.WARNING,
            translation_key=issue_id, translation_placeholders={"entity": entity_id or "", **placeholders},
        )

    def _export_actuator_ready(self) -> bool:
        """Whether the entity a release is written to exists and is available."""
        key = {
            EXPORT_ACTUATOR_SCRIPTS: CONF_EXPORT_RELEASE_SCRIPT, EXPORT_ACTUATOR_NUMBER_W: CONF_EXPORT_NUMBER,
            EXPORT_ACTUATOR_NUMBER_PERCENT: CONF_EXPORT_NUMBER,
        }.get(self.settings[CONF_EXPORT_ACTUATOR], CONF_EXPORT_SWITCH)
        try:
            self._export_entity(key)
        except ExportActuatorError:
            return False
        return True

    async def _async_export_confirm(self, now: float, reading: str | None) -> None:
        """Follow a pending release until the inverter shows it, repeating it while it does not.

        With a confirmation entity: free closes it; still limited after the wait, the
        release is ordered again (waiting twice as long every time, up to an hour) and a
        repair issue says so; no state for the whole wait is only reported, never
        repeated blind. A release made because Home Assistant stopped is looked at as
        soon as it has started and the actuator is available: still limited, it is
        repeated at once; without an entity it is repeated once and closed.
        """
        pending = self.export_pending
        if pending is None:
            self._export_foreign(now, reading)
            return
        self._export_foreign(now, None)
        if reading != CONFIRM_UNKNOWN:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_EXPORT_CONFIRM)
        if reading is None:
            if self._export_boot:
                if not self._export_actuator_ready():
                    return
                await self._async_export_repeat(now)
            self._export_close()
            return
        report = True
        if self._export_boot:
            if not self._export_actuator_ready():
                return
            if self._export_boot_at is None:
                self._export_boot_at = pending.tried = now  # the wait for an entity with no state starts now
            if reading == CONFIRM_UNKNOWN and now - self._export_boot_at < self._export_confirm_timeout:
                return
            self._export_boot = False
            action = {CONFIRM_FREE: RELEASE_CONFIRMED, CONFIRM_LIMITED: RELEASE_RETRY}.get(reading, RELEASE_UNKNOWN)
            report = False
        else:
            action = release_step(pending, now, reading, self._export_confirm_timeout)
        if action == RELEASE_CONFIRMED:
            _LOGGER.info("The release of the export is confirmed after %d order(s)", pending.attempts)
            self._export_close()
            self._export_confirmed = (pending, now)
        elif action == RELEASE_RETRY:
            _LOGGER.warning(
                "The export is still limited %d s after it was released (%s): released again (order %d)",
                now - pending.since, pending.cause, pending.attempts + 1,
            )
            pending.tried = now
            pending.attempts += 1
            if report:
                pending.reported = True
                self._export_notice(ISSUE_EXPORT_RELEASE)
            await self._async_export_repeat(now)
        elif action == RELEASE_UNKNOWN:
            self._export_notice(ISSUE_EXPORT_CONFIRM)
        elif pending.reported and reading == CONFIRM_LIMITED:
            self._export_notice(ISSUE_EXPORT_RELEASE)  # kept across a reload

    def _export_foreign(self, now: float, reading: str | None) -> None:
        """A repair issue while the inverter is limited and SolarSplit neither limited it nor is releasing it.

        It is somebody else's limit: the actuator is never written for it.
        """
        ours = self.export_commanded is True or self._export_window_release is not None
        if ours:
            self._export_confirmed = None
        if reading != CONFIRM_LIMITED or ours:
            self._export_foreign_since = None
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_EXPORT_FOREIGN)
            return
        if self._export_confirmed is not None:
            # An entity that lags said free because it had not shown SolarSplit's limit yet,
            # and shows it now: that release was never confirmed, and is pending again.
            released, confirmed_at = self._export_confirmed
            self._export_confirmed = None
            if now - confirmed_at <= self._export_confirm_timeout:
                self.export_pending = released
                return
        if self._export_foreign_since is None:
            self._export_foreign_since = now
        if now - self._export_foreign_since >= self._export_confirm_timeout:
            self._export_notice(ISSUE_EXPORT_FOREIGN)

    async def _async_export_repeat(self, now: float) -> bool:
        """Order the release again, in a way that really changes something.

        A script or a `number` entity is simply told again. A switch or an input_boolean
        that is already off, or an input_number that already holds the free value, would
        change nothing and trigger nothing: they get a pulse instead (limited, a pause for
        what that starts to end, and free again).
        """
        actuator = self.settings[CONF_EXPORT_ACTUATOR]
        try:
            if actuator == EXPORT_ACTUATOR_SCRIPTS:
                entity_id, _ = self._export_entity(CONF_EXPORT_RELEASE_SCRIPT)
                await self.hass.services.async_call("script", "turn_on", {"entity_id": entity_id}, blocking=True)
            elif actuator in (EXPORT_ACTUATOR_NUMBER_W, EXPORT_ACTUATOR_NUMBER_PERCENT):
                entity_id, state = self._export_entity(CONF_EXPORT_NUMBER)
                step = float(state.attributes.get("step") or 1)
                if actuator == EXPORT_ACTUATOR_NUMBER_PERCENT:
                    free = self._export_config.percent_max
                    other = free - step
                else:
                    free = self._export_value(False, state)
                    other = self._export_value(True, state)
                    if abs(other - free) < step:
                        other = free - step
                current = read_number(state)
                if entity_id.startswith("input_number.") and current is not None and abs(current - free) < step:
                    await self._async_export_pulse(
                        lambda: async_set_limit(self.hass, entity_id, other),
                        lambda: async_set_limit(self.hass, entity_id, free),
                    )
                else:
                    await async_set_limit(self.hass, entity_id, free)
            else:
                entity_id, state = self._export_entity(CONF_EXPORT_SWITCH)
                if entity_is_on(state) is False:
                    await self._async_export_pulse(
                        lambda: async_switch_load(self.hass, entity_id, True, ""),
                        lambda: async_switch_load(self.hass, entity_id, False, ""),
                    )
                else:
                    await async_switch_load(self.hass, entity_id, False, "")
        except (HomeAssistantError, vol.Invalid) as err:
            _LOGGER.warning("Could not release the export again: %s", err)
            return False
        self.export_commanded = False
        self._export_written = now
        return True

    async def _async_export_pulse(self, limit: Any, release: Any) -> None:
        """Limit and release again, so the release is a real change.

        A pulse cut half way must never leave the limit set. From before its first half
        the limit counts as SolarSplit's, and that is saved: whatever interrupts it (an
        error, a reload, a stop, a crash), the release is still owed and is given by
        this very call, by the unload, by the stop or by the next start.
        """
        self.export_commanded = True
        await self._store.async_save(self._memory_data())
        try:
            await limit()
            await asyncio.sleep(EXPORT_PULSE_GAP)
        finally:
            await release()
        self.export_commanded = False

    def _absorbing(self, states: list[LoadState]) -> bool | None:
        """Whether a regulable or grid-feed load is taking surplus now; None when one of them cannot be read.

        Such a load leaves the grid at 0 W by itself, like a limited inverter does.
        """
        absorbing: bool | None = False
        for state in states:
            if state.regulator is None and state.feed is None:
                continue
            if state.actual_w is None:
                absorbing = None
            elif state.actual_w > EXPORT_ABSORBING:
                return True
        return absorbing

    def _export_suspect(
        self, now: float, view: ExportView, confirm: str | None, grid: tuple[float, float] | None,
        pv_w: float | None, possible_w: float | None, absorbing: bool | None,
    ) -> bool:
        """A repair issue while the export looks limited and nothing can confirm it.

        Only without a confirmation entity and with the export free for SolarSplit: the
        grid pinned at 0 W with the production far below the possible one, for a long
        while. It only reports: the actuator is not written.
        """
        match = None
        if confirm is None and view.phase == PHASE_FREE and self.solar and self.window is None:
            match = suspect_match(None if grid is None else grid[0] - grid[1], pv_w, possible_w, absorbing)
        suspected = suspect_step(self._suspect, now, match)
        if suspected != self._export_suspected:
            self._export_suspected = suspected
            if suspected:
                _LOGGER.warning("The export looks limited, and SolarSplit did not limit it")
                self._export_notice(ISSUE_EXPORT_SUSPECTED)
            else:
                ir.async_delete_issue(self.hass, DOMAIN, ISSUE_EXPORT_SUSPECTED)
        return suspected

    # ------------------------------------------------------------------
    # Requests of the switched participants (docs/coordination-protocol.md)
    # ------------------------------------------------------------------

    def _not_managed(self, load: LoadConfig) -> str | None:
        """Why SolarSplit does not switch a load now; None: it does."""
        memory = self.memory[load.id]
        if self.shadow:
            return NOT_SHADOW
        if not self.active:
            return NOT_PAUSED
        if not memory.managed:
            return NOT_UNMANAGED
        return self.unmanaged.get(load.id)

    def _result(
        self, session_id: str, request: str, request_id: str | None, status: str, reason: str | None = None,
        until: float | None = None, trimmed: bool | None = None, watts: float | None = None,
    ) -> None:
        """Answer a request (`request_result`)."""
        if (session := self.coordination.sessions.get(session_id)) is None:
            return
        payload: dict[str, Any] = {
            "request": request, "id": request_id, "status": status, "reason": reason, "until": _iso(until),
        }
        if trimmed is not None:
            payload["trimmed"] = trimmed
        if watts is not None:
            payload["watts"] = round(watts)
        session.send(MESSAGE_REQUEST_RESULT, payload)

    def _end_requests(self, load_id: str, reason: str, *, runs: bool = True, holds: bool = True,
                      keep_frost: bool = False) -> None:
        """End the run requests and the holds of a load, and tell who asked."""
        requests = self.requests[load_id]
        if runs:
            for run in list(requests.runs.values()):
                if keep_frost and run.reason == RUN_FROST:
                    continue
                del requests.runs[run.id]
                self._result(run.session, MESSAGE_RUN_REQUEST, run.id, "ended", reason)
        if holds:
            for hold in list(requests.holds.values()):
                del requests.holds[hold.id]
                self._result(hold.session, MESSAGE_HOLD, hold.id, "ended", reason)

    @callback
    def _on_session_reset(self, session: Session) -> None:
        """A hello renewed a session: its requests are dropped, the participant sends them again."""
        for requests in self.requests.values():
            requests.runs = {k: run for k, run in requests.runs.items() if run.session != session.entry_id}
            requests.holds = {k: hold for k, hold in requests.holds.items() if hold.session != session.entry_id}
        if self.allowance is not None and self.allowance.session == session.entry_id:
            self.allowance = None
        if self.opt_out is not None and self.opt_out.session == session.entry_id:
            self.opt_out = None

    # ------------------------------------------------------------------
    # Requests of the participant on a regulable load (the water heater)
    # ------------------------------------------------------------------

    def _heater_reject(self) -> str | None:
        """Why SolarSplit cannot carry out a request about the water heater now; None: it can."""
        load = None if self.heater_first is None else self.load(self.heater_first)
        if load is None:
            return "not_supported"
        if self.shadow:
            return NOT_SHADOW
        if not self.active:
            return NOT_PAUSED
        if not self.memory[load.id].managed:
            return NOT_UNMANAGED
        if self.unmanaged.get(load.id) == NOT_UNAVAILABLE:
            return NOT_UNAVAILABLE
        return None

    def _allowance_room(self, current: GridAllowance | None) -> float | None:
        """W of import a grid allowance may take within the house's power limit; None: no limit known.

        The import the allowance in force already makes is the heater's own, so it does
        not count against it: only what the rest of the house imports does.
        """
        cap, meas = self.grid_cap, self._last_meas
        if cap is None or meas is None:
            return None
        own = 0.0
        if current is not None:
            load = None if self.heater_first is None else self.load(self.heater_first)
            drawn = None if load is None else read_watts(self._state(load.power_sensor))
            own = min(current.watts, meas.import_w, meas.import_w if drawn is None else max(drawn, 0.0))
        return cap - (meas.import_w - own)

    def _end_allowance(self, reason: str) -> None:
        """End the grid allowance in force and tell the participant."""
        if (allowance := self.allowance) is None:
            return
        self.allowance = None
        self._result(allowance.session, MESSAGE_GRID_ALLOWANCE, allowance.id, "ended", reason)

    def _end_opt_out(self, reason: str) -> None:
        """End the participant's refusal of the sun and tell it."""
        if (opt_out := self.opt_out) is None:
            return
        self.opt_out = None
        self._result(opt_out.session, MESSAGE_SOLAR_OPT_OUT, None, "ended", reason)

    def _update_heater_requests(self, now: float) -> None:
        """At the start of a cycle: end the heater's requests that are over or lost their session."""
        session = self._heater_session
        live = None if session is None else session.entry_id
        if (allowance := self.allowance) is not None:
            if allowance.session != live:
                self.allowance = None  # the session is gone: nobody to tell
            elif allowance.until <= now:
                self._end_allowance(END_EXPIRED)
            elif (reason := self._heater_reject()) is not None:
                self._end_allowance(reason)
        if (opt_out := self.opt_out) is not None:
            if opt_out.session != live:
                self.opt_out = None
            elif opt_out.until is not None and opt_out.until <= now:
                self._end_opt_out(END_EXPIRED)
            elif (reason := self._heater_reject()) is not None:
                self._end_opt_out(reason)

    def _on_heater_request(self, session: Session, kind: str, payload: dict[str, Any]) -> None:
        """A grid allowance or a refusal of the sun from the participant on the water heater."""
        now = dt_util.utcnow().timestamp()
        request_id = payload.get("id") if isinstance(payload.get("id"), str) else None
        heater = self._heater_session
        if heater is None or heater.entry_id != session.entry_id:
            self._result(session.entry_id, kind, request_id, "rejected", "not_supported")
            return
        self._update_sessions()  # which load it is, also before the first cycle of the session
        reject = self._heater_reject()

        def answer(status: str, reason: str | None = None, **more: Any) -> None:
            self._result(session.entry_id, kind, request_id, status, reason, **more)

        if kind == MESSAGE_SOLAR_OPT_OUT:
            request_id = None
            active, until = payload.get("active"), _timestamp(payload.get("until"))
            if not isinstance(active, bool):
                answer("rejected", "invalid")
            elif not active:
                self._end_opt_out(END_RELEASED)
            elif until is not None and until <= now:
                if self.opt_out is not None:
                    self._end_opt_out(END_EXPIRED)
                else:
                    answer("rejected", END_EXPIRED)
            elif reject is not None:
                self.opt_out = None
                answer("rejected", reject)
            else:
                reason = payload.get("reason")
                self.opt_out = OptOut(reason if isinstance(reason, str) else None, until, session.entry_id)
                answer("accepted", until=until)
            return
        action = payload.get("action")
        current = self.allowance if self.allowance is not None and self.allowance.id == request_id else None
        watts, until = _number_of(payload.get("watts")), _timestamp(payload.get("until"))
        if request_id is None:
            answer("rejected", "invalid")
        elif action == "release":
            if current is not None:
                self._end_allowance(END_RELEASED)
        elif action != "grant" or watts is None or watts <= 0 or until is None:
            answer("rejected", "invalid")
        elif until <= now:
            self.allowance = None if current is not None else self.allowance
            answer("ended" if current is not None else "rejected", END_EXPIRED)
        elif reject is not None:
            self.allowance = None if current is not None else self.allowance
            answer("ended" if current is not None else "rejected", reject)
        else:
            room = self._allowance_room(current)
            accepted = watts if room is None else min(watts, room)
            if accepted < ALLOWANCE_MIN:
                # The house's power limit leaves no room for it.
                self.allowance = None if current is not None else self.allowance
                answer("ended" if current is not None else "rejected", END_GRID_LIMIT)
            else:
                self.allowance = GridAllowance(request_id, watts, float(round(accepted)), until, session.entry_id)
                answer("accepted", until=until, trimmed=accepted < watts, watts=accepted)

    def _update_requests(self, now: float) -> None:
        """At the start of a cycle: end the requests that are over, lost their session or lose the arbitration."""
        for load in self.loads:
            requests = self.requests[load.id]
            if not requests.runs and not requests.holds:
                continue
            session = self.switched.get(load.id)
            for run in list(requests.runs.values()):
                if session is None or run.session != session.entry_id:
                    del requests.runs[run.id]  # the session is gone: nobody to tell
                elif run.until <= now:
                    del requests.runs[run.id]
                    self._result(run.session, MESSAGE_RUN_REQUEST, run.id, "ended", run.ends)
            for hold in list(requests.holds.values()):
                if session is None or hold.session != session.entry_id:
                    del requests.holds[hold.id]
                elif hold.until <= now:
                    del requests.holds[hold.id]
                    self._result(hold.session, MESSAGE_HOLD, hold.id, "ended", END_EXPIRED)
            if self.memory[load.id].stopped is not None:
                self._end_requests(load.id, END_SAFETY_STOP)
            elif (reason := self._not_managed(load)) is not None:
                self._end_requests(load.id, reason)
            elif self._hot_water and load.id not in self.heater_ids:
                # Hot water at risk goes first: holds are broken, and only a frost run stays.
                self._end_requests(load.id, END_HOT_WATER, keep_frost=True)

    def _over_limit(self, load: LoadConfig) -> bool:
        """Whether switching the load on now would take the import over the house's power limit."""
        cap, meas = self.grid_cap, self._last_meas
        if cap is None or meas is None:
            return False
        extra = 0.0 if load_is_on(self._state(load.entity_id)) else load.nominal_w
        return meas.import_w + extra > cap

    @callback
    def _on_request(self, session: Session, kind: str, payload: dict[str, Any]) -> None:
        """A participant's request arrived: accept it or say why not, and run a cycle."""
        if not session.cooperative:
            return
        if kind in (MESSAGE_GRID_ALLOWANCE, MESSAGE_SOLAR_OPT_OUT):
            self._on_heater_request(session, kind, payload)
            self.hass.async_create_task(self.async_refresh(), eager_start=False)
            return
        request_id = payload.get("id") if isinstance(payload.get("id"), str) else None
        action = payload.get("action")
        if (load := self._switched_load(session)) is None:
            self._result(session.entry_id, kind, request_id, "rejected", "not_supported")
            return
        self.switched.setdefault(load.id, session)
        now = dt_util.utcnow().timestamp()
        memory, requests = self.memory[load.id], self.requests[load.id]
        reject = self._not_managed(load)
        hot_water = self._hot_water_critical() and load.id not in self.heater_ids

        def answer(status: str, reason: str | None = None, until: float | None = None,
                   trimmed: bool | None = None) -> None:
            self._result(session.entry_id, kind, request_id, status, reason, until, trimmed)

        if kind == MESSAGE_SAFETY_STOP:
            request_id = None
            if action == "release":
                if memory.stopped is not None:
                    self._clear_stop(load, END_RELEASED)
            elif action != "stop":
                answer("rejected", "invalid")
            elif reject in (NOT_SHADOW, NOT_PAUSED, NOT_UNMANAGED, NOT_UNAVAILABLE):
                answer("rejected", reject)  # SolarSplit does not switch it: the participant stops it itself
            else:
                reason = payload.get("reason")
                memory.stopped = reason if isinstance(reason, str) and reason else "safety"
                memory.stopped_by, memory.stopped_at = session.domain, now
                _LOGGER.warning("Safety stop of %s asked by %s: %s", load.name, session.domain, memory.stopped)
                self._end_requests(load.id, END_SAFETY_STOP)
                self._stop_issue(load)
                self.save_memory()
                answer("accepted")
        elif request_id is None:
            answer("rejected", "invalid")
        elif kind == MESSAGE_RUN_REQUEST:
            duration, reason = _number_of(payload.get("duration_s")), payload.get("reason")
            if action == "cancel":
                if requests.runs.pop(request_id, None) is not None:
                    answer("ended", END_CANCELLED)
            elif action != "start" or duration is None or duration <= 0 or not isinstance(reason, str):
                answer("rejected", "invalid")
            elif memory.stopped is not None:
                answer("rejected", END_SAFETY_STOP)
            elif reject is not None:
                answer("rejected", reject)
            elif hot_water and reason != RUN_FROST:
                answer("rejected", END_HOT_WATER)
            elif self._over_limit(load):
                answer("rejected", END_GRID_LIMIT)
            else:
                until, ends = now + duration, END_COMPLETED
                expires = _timestamp(payload.get("expires"))
                if expires is not None and expires < until:
                    until, ends = expires, END_EXPIRED
                if until <= now:
                    answer("rejected", END_EXPIRED)
                else:
                    requests.runs[request_id] = RunRequest(request_id, reason, until, session.entry_id, ends)
                    answer("accepted", until=until)
        elif kind == MESSAGE_HOLD:
            until = _timestamp(payload.get("until"))
            if action == "release":
                if requests.holds.pop(request_id, None) is not None:
                    answer("ended", END_RELEASED)
            elif action != "start" or until is None or until <= now:
                answer("rejected", "invalid")
            elif memory.stopped is not None:
                answer("rejected", END_SAFETY_STOP)
            elif reject is not None:
                answer("rejected", reject)
            elif hot_water:
                answer("rejected", END_HOT_WATER)
            else:
                trimmed = until > now + load.hold_max
                until = min(until, now + load.hold_max)
                reason = payload.get("reason")
                requests.holds[request_id] = Hold(
                    request_id, until, session.entry_id, reason if isinstance(reason, str) else None
                )
                answer("accepted", until=until, trimmed=trimmed)
        self.hass.async_create_task(self.async_refresh(), eager_start=False)

    def _clear_stop(self, load: LoadConfig, reason: str) -> None:
        """End a load's safety stop and tell the participant that asked for it."""
        memory = self.memory[load.id]
        memory.stopped = memory.stopped_by = memory.stopped_at = None
        self._stop_issue(load)
        self.save_memory()
        if (session := self.switched.get(load.id)) is None:
            session = next(
                (s for s in self.coordination.cooperative_sessions() if self._switched_load(s) is load), None
            )
        if session is not None:
            self._result(session.entry_id, MESSAGE_SAFETY_STOP, None, "ended", reason)

    async def async_acknowledge_stop(self, load_id: str) -> None:
        """The user acknowledges a load's safety stop: it is managed again."""
        load = self.load(load_id)
        if self.memory[load_id].stopped is not None:
            _LOGGER.info("Safety stop of %s acknowledged by the user", load.name)
            self._clear_stop(load, END_ACKNOWLEDGED)
        await self.async_refresh()

    def _stop_issue(self, load: LoadConfig) -> None:
        """A repair issue while a load is stopped for safety."""
        memory = self.memory[load.id]
        issue_id = f"{ISSUE_SAFETY_STOP}_{load.id}"
        if memory.stopped is None:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self.hass, DOMAIN, issue_id, is_fixable=False, severity=ir.IssueSeverity.ERROR,
            translation_key=ISSUE_SAFETY_STOP,
            translation_placeholders={
                "load": load.name, "reason": memory.stopped, "by": memory.stopped_by or "?",
                "since": _clock(memory.stopped_at or dt_util.utcnow().timestamp()),
            },
        )

    def _request_view(self, load_id: str, now: float) -> tuple[str | None, float | None, float | None]:
        """The safety stop, the run and the hold in force for a load, as the entities show them."""
        requests = self.requests.get(load_id)
        if requests is None:
            return None, None, None
        run = max((r.until for r in requests.runs.values() if r.until > now), default=None)
        return self.memory[load_id].stopped, run, requests.holding(now)

    def _after_requests(self, now: float, states: list[LoadState], decision: Decision) -> None:
        """After the decision: why each load is not managed, and the requests the power limit ended."""
        for load, state in zip(self.loads, states, strict=True):
            reason = decision.reasons.get(state.id)
            if not state.available:
                self.unmanaged[load.id] = NOT_UNAVAILABLE
            elif state.switched_off and not state.stop:
                self.unmanaged[load.id] = NOT_BLOCKED
            elif state.manual and not state.stop:
                self.unmanaged[load.id] = NOT_MANUAL
            else:
                self.unmanaged[load.id] = None
            if state.directed and reason is Reason.GRID_LIMIT:
                self._end_requests(load.id, END_GRID_LIMIT)
            if self.memory[load.id].stopped is not None:
                self._stop_issue(load)

    def _expected_stop(
        self, load: LoadConfig, state: LoadState, decision: Decision, now: float
    ) -> tuple[float, str] | None:
        """When a load that is on is expected to be switched off, and why; None: off, or not known."""
        if not state.is_on:
            return None
        requests = self.requests[load.id]
        reason = decision.reasons.get(load.id)
        objective = self.objectives.get(load.id)
        found: tuple[float, str] | None = None
        if reason is Reason.RUN_REQUEST:
            found = (max(run.until for run in requests.runs.values()), "request_end")
        elif state.filling:
            end = now + (objective.pending or 0.0) * 3600 if objective is not None else now
            current = self.plans.get(load.id)
            if current is not None and reason is not Reason.GRID_FILL_URGENT:
                edge = now
                for slot in current.slots:  # sorted by start
                    if slot.start <= edge < slot.end or slot.start == edge:
                        edge = slot.end
                end = min(end, edge) if edge > now else end
            found = (end, "plan_end")
        elif reason is Reason.REQUEST_END and load.id in decision.off_since:
            # The stop announced while the request ran, if it was: it is not announced twice.
            noticed = requests.noticed
            found = (decision.off_since[load.id] if noticed is None else noticed, "request_end")
        elif load.id in decision.off_since and decision.desired.get(load.id) is False:
            found = (decision.off_since[load.id] + load.off_delay, "no_surplus")
        if (
            reason is not Reason.RUN_REQUEST and objective is not None and objective.maximum is not None
            and objective.done is not None and (not objective.external or objective.has_maximum)
            and (load.has_target or objective.external)
        ):
            target = now + max(objective.maximum - objective.done, 0.0) * 3600
            if found is None or target < found[0]:
                found = (target, "target_reached")
        return found

    def _publish_switched(self, now: float, states: list[LoadState], decision: Decision) -> None:
        """Tell every switched participant who has its load, its plan and a stop that is coming."""
        by_id = {state.id: state for state in states}
        for load_id, session in self.switched.items():
            load, state, requests = self.load(load_id), by_id[load_id], self.requests[load_id]
            reason = decision.reasons.get(load_id, decision.reason)
            session.publish(
                MESSAGE_LOAD_STATE,
                {
                    "managed": self._not_managed(load) is None, "reason": self._not_managed(load),
                    "on": state.is_on if state.available else None, "cause": reason.value,
                },
                every=SEND_EVERY_QUARTER,
            )
            stop = self._expected_stop(load, state, decision, now)
            current = self.plans.get(load_id)
            session.publish(
                MESSAGE_LOAD_PLAN,
                {
                    "slots": [] if current is None else [
                        {"start": _iso(slot.start), "end": _iso(slot.end), "source": "grid" if slot.grid else "solar"}
                        for slot in current.slots if slot.end > now
                    ],
                    "running_until": None if stop is None or stop[1] == "no_surplus" else _iso(stop[0]),
                },
                every=SEND_EVERY_QUARTER, changed=_plan_changed,
            )
            if stop is None:
                requests.noticed = None
                continue
            at, why = stop
            held = requests.holding(now)
            if at - now > load.stop_notice or (held is not None and held >= at):
                continue
            if requests.noticed is not None and abs(requests.noticed - at) < PLAN_CHANGE:
                continue  # this stop was already announced
            if session.send(MESSAGE_STOP_NOTICE, {"at": _iso(max(at, now)), "reason": why}):
                requests.noticed = at

    # ------------------------------------------------------------------
    # Coordination data messages (docs/coordination-protocol.md)
    # ------------------------------------------------------------------

    def _publish_coordination(
        self, now: float, mode: str, meas: Measurements | None, states: list[LoadState]
    ) -> None:
        """Send the participants SolarSplit's data messages (only in a cooperative session).

        The solar state and the power margin go to every participant that announced them;
        the allocation and the forecast, to the one that manages the water heater.
        """
        cap = self.grid_cap
        fill = sum(state.consumption for state in states if state.filling)
        for session in self.coordination.cooperative_sessions():
            session.publish(
                MESSAGE_SOLAR_STATE, {"production": self.solar, "mode": mode, "shadow": self.shadow},
                every=SEND_EVERY_QUARTER,
            )
            session.publish(
                MESSAGE_POWER_MARGIN,
                {
                    "margin_w": None if cap is None or meas is None else round(cap - meas.import_w),
                    "grid_fill_w": round(fill),
                },
                every=SEND_EVERY_HEARTBEAT, changed=_margin_changed,
            )
        if (coordination := self._heater_session) is None:
            return
        heater = [state for state in states if state.id in self.heater_ids]
        if self.solar and heater:
            # Only with solar production: at night the heater is TankWise's alone.
            walk = sorted(states, key=lambda state: state.order)
            first = min(heater, key=lambda state: state.order)
            coordination.publish(
                MESSAGE_SOLAR_ALLOCATION,
                {
                    # The sun it takes: the import a grid allowance covers is not allocated sun.
                    "now_w": round(sum(
                        state.consumption - state.allowed(math.inf if meas is None else meas.import_w, state.consumption)
                        for state in heater if state.controlled
                    )),
                    "today_kwh": round(sum(self.memory[state.id].solar_today for state in heater), 3),
                    "priority": walk.index(first) + 1,
                },
                every=SEND_EVERY_HEARTBEAT, changed=_allocation_changed,
            )
        if coordination.can_send(MESSAGE_SURPLUS_FORECAST):
            coordination.publish(
                MESSAGE_SURPLUS_FORECAST, self._surplus_forecast(now),
                every=SEND_EVERY_HOUR, changed=_forecast_changed,
            )

    def _surplus_forecast(self, now: float) -> dict[str, Any]:
        """Expected and reserved surplus per local hour, from now to the end of tomorrow."""
        hour = dt_util.as_local(dt_util.utc_from_timestamp(now)).replace(minute=0, second=0, microsecond=0)
        end = dt_util.start_of_local_day(hour.date() + timedelta(days=2))
        forecast = self._planning_forecast()
        covered = {dt_util.as_local(dt_util.utc_from_timestamp(t)).date() for t in forecast or {}}
        hours: dict[str, dict[str, float]] = {}
        while hour < end:
            expected, _ = expected_surplus(
                hour, forecast, covered, self.base, self.settings[CONF_BASE_LOAD], self.profile
            )
            reserve = self.reserve.get(hour.timestamp())
            hours[hour.isoformat()] = {
                "expected_w": round(expected), "reserved_w": 0.0 if reserve is None else reserve.watts,
            }
            hour = dt_util.as_local(hour + timedelta(hours=1))
        return {
            "hours": hours,
            "reserved_if_not_urgent": {
                dt_util.as_local(dt_util.utc_from_timestamp(start)).isoformat(): reserve.watts
                for start, reserve in self.reserve_if_not_urgent.items()
            },
        }

    # ------------------------------------------------------------------
    # Metrics (docs/metrics.md): what the cycle measured and decided, added up. Read only.
    # ------------------------------------------------------------------

    def _record_metrics(
        self, now: float, elapsed: float, meas: Measurements | None, states: list[LoadState], decision: Decision,
        export: ExportView | None = None,
    ) -> None:
        """Hand the cycle to the metrics, and save them when a 5-minute slot closes."""
        local = dt_util.as_local(dt_util.utc_from_timestamp(now))
        loads = tuple(
            replace(sample, name=load.name, objective=self._objective_sample(load, state))
            for load, state, sample in zip(
                self.loads, states, load_samples(states, decision, self.engine_config), strict=True
            )
        )
        slot = (local.date().isoformat(), (local.hour * 60 + local.minute) // SLOT_MINUTES)
        self.metrics.record(CycleSample(
            time=now, day=slot[0], slot=slot[1], elapsed=elapsed, solar=self.solar,
            maintenance=self.window is not None,
            # The latest readings, not the smoothed ones: energy is what the meter saw.
            export_w=None if meas is None else meas.export_now_w,
            import_w=None if meas is None else meas.import_now_w,
            pv_w=read_watts(self._state(self.settings[CONF_PV_SENSOR])),
            price=self._saving_price(local),
            safety_margin=self.engine_config.safety_margin,
            loads=loads,
            export_limited=export is not None and export.limited,
            curtailed_w=None if export is None else export.curtailed_w,
        ))
        if slot != self._metrics_slot:
            # Once per 5-minute slot, and at once when the day changes; not if nothing was added.
            self._metrics_slot = slot
            if json.dumps(self.metrics.as_dict()) != self._metrics_written:
                self.save_metrics()

    def _saving_price(self, local: datetime) -> float | None:
        """What a kWh of surplus used saves now: the buy price less the sell price; None if unknown.

        Without a buy price sensor there are no savings. Without a sell price sensor the
        surplus is worth nothing exported; with one that cannot be read, the saving is unknown.
        """
        if self.settings[CONF_BUY_PRICE_SENSOR] is None:
            return None
        hour = local.replace(minute=0, second=0, microsecond=0)
        if (buy := _price_now(self._state(self.settings[CONF_BUY_PRICE_SENSOR]), hour)) is None:
            return None
        if self.settings[CONF_SELL_PRICE_SENSOR] is None:
            return buy
        sell = _price_now(self._state(self.settings[CONF_SELL_PRICE_SENSOR]), hour)
        return None if sell is None else buy - sell

    def _objective_sample(self, load: LoadConfig, state: LoadState) -> ObjectiveSample | None:
        """The load's objective for the metrics; None when it has none.

        Minimum hours before a deadline; else, for an on-demand load, its requests; else,
        with a source of urgency (its urgency entity, or TankWise in a cooperative
        session), the time out of urgency. Only the user's own choices leave it out: the
        master switch off, the load not managed, manual, or out of season. A load blocked
        by an external switch-off counts with what it has done: the block is SolarSplit's.
        The urgency of a grid-feed load only counts while it is available for surplus.
        """
        excluded = None
        if not self.active:
            excluded = EXCLUDED_PAUSED
        elif not state.managed:
            excluded = EXCLUDED_UNMANAGED
        elif state.in_season is False:
            excluded = EXCLUDED_OUT_OF_SEASON
        elif state.manual:
            excluded = EXCLUDED_MANUAL
        blocked = state.switched_off
        objective = self.objectives.get(load.id)
        if objective is not None and (load.has_minimum or (objective.external and objective.minimum is not None)):
            return ObjectiveSample(
                OBJECTIVE_HOURS, excluded, blocked, key=objective.key, start=objective.day_start, done=objective.done,
                minimum=objective.minimum, deadline=objective.deadline,
            )
        if load.on_demand:
            request = self.memory[load.id].request
            return ObjectiveSample(
                OBJECTIVE_REQUEST, excluded, blocked, active=request, held=request and state.is_on
            )
        if (
            load.urgency_entity is not None or (load.id in self.heater_ids and self._peer_urgency() is not None)
            or self._urgency_of(self.switched.get(load.id))[0] is not None
        ):
            # A charger with nothing to charge (no car, out of its surplus mode) is not urgent
            # because there is nothing to be urgent about: that time does not count.
            available = state.feed is None or state.eligible is True
            return ObjectiveSample(OBJECTIVE_URGENCY, excluded, blocked, active=state.urgent, available=available)
        return None

    async def _async_execute(self, decision: Decision, now: float) -> None:
        """Switch the load the engine chose."""
        load = self.load(decision.load_id)
        on = decision.action is Action.TURN_ON
        # An on-demand climate goes back to what the person who asked for it set.
        restore = self.memory[load.id].request_settings if on and load.on_demand else None
        try:
            await async_switch_load(self.hass, load.entity_id, on, load.hvac_mode, restore)
        except HomeAssistantError as err:
            _LOGGER.warning("Could not switch %s %s: %s", load.entity_id, "on" if on else "off", err)
            return
        self.memory[load.id].commanded = on
        self.last_action = now
        _LOGGER.debug("Switched %s %s (budget %.0f W)", load.entity_id, "on" if on else "off", decision.budget)

    async def _async_write_limit(self, load: LoadConfig, value: float, now: float) -> None:
        """Write a regulable load's power limit and remember it. Never in shadow mode.

        Every write goes through here, so this is the one place that guards it.
        """
        if self.shadow:
            return
        try:
            written = await async_set_limit(self.hass, load.limit_entity, value)
        except HomeAssistantError as err:
            _LOGGER.warning("Could not set the limit of %s to %.0f W: %s", load.limit_entity, value, err)
            return
        memory = self.memory[load.id]
        memory.limit_written = now
        memory.lowered = written < load.limit_max
        _LOGGER.debug("Set the limit of %s to %.0f W", load.limit_entity, written)

    async def async_release_limits(self) -> None:
        """Give every regulable load SolarSplit lowered its maximum back (on unload)."""
        now = dt_util.utcnow().timestamp()
        for load in self.loads:
            if load.regulable and self.memory[load.id].lowered:
                await self._async_write_limit(load, load.limit_max, now)

    async def async_release_on_start(self) -> None:
        """Before the first cycle, give back the limit of regulable loads left outside automatic mode.

        A restart must not leave a heater boost in Manual mode held at a limit SolarSplit
        set before. Only a limit the saved memory says SolarSplit lowered is written, and
        only when the mode and the limit can be read; the cycle handles the rest.
        """
        now = dt_util.utcnow().timestamp()
        for load in self.loads:
            memory = self.memory[load.id]
            if not load.regulable or not memory.lowered:
                continue
            auto = entity_has_state(self._state(load.mode_entity), load.auto_state)
            current = read_number(self._state(load.limit_entity))
            if auto is False and current is not None and current < load.limit_max:
                await self._async_write_limit(load, load.limit_max, now)

    @staticmethod
    def _view(
        state: LoadState, decision: Decision, on_today: float,
        objective: Objective | None = None, current: Plan | None = None, feed: FeedView | None = None,
        blocked_since: float | None = None, blocked_until: float | None = None,
        stopped: str | None = None, run_until: float | None = None, hold_until: float | None = None,
    ) -> LoadView:
        """Summarise a load for its state and reason entities."""
        reason = decision.reasons.get(state.id, decision.reason)
        if (fixed := _STATE_FOR.get(reason)) is not None:
            shown = fixed
        elif state.id in decision.desired and decision.desired[state.id] != state.is_on:
            shown = LOAD_WAITING
            if decision.reason is Reason.SETTLING:
                reason = Reason.SETTLING
        elif not state.is_on and reason in _BLOCKING:
            shown = LOAD_BLOCKED
        else:
            shown = LOAD_ON if state.is_on else LOAD_OFF
        return LoadView(
            shown, reason, state.is_on if state.available else None, state.consumption,
            decision.limits.get(state.id), on_today, state.effective_priority,
            state.id in decision.saturated, objective, current, feed, blocked_since, blocked_until,
            stopped, run_until, hold_until,
        )

    def heater_requests(self) -> dict[str, Any]:
        """The requests in force of the participant on the water heater, as the entities show them."""
        allowance, opt_out = self.allowance, self.opt_out
        return {
            "grid_allowance": None if allowance is None else {
                "id": allowance.id, "watts": allowance.watts, "asked_w": allowance.asked,
                "until": _iso(allowance.until),
            },
            "solar_opt_out": None if opt_out is None else {"reason": opt_out.reason, "until": _iso(opt_out.until)},
        }

    def diagnostics(self) -> dict[str, Any]:
        """Data for the downloadable diagnostics."""
        return {
            "settings": self.settings,
            "loads": [load.__dict__ for load in self.loads],
            "memory": {k: asdict(v) for k, v in self.memory.items()},
            "active": self.active,
            "last_action": self.last_action,
            "objectives": {k: asdict(v) for k, v in self.objectives.items()},
            "plans": {k: asdict(v) for k, v in self.plans.items()},
            "reserve": {f"{k:.0f}": asdict(v) for k, v in self.reserve.items()},
            "surplus_profile": self.profile.days,
            "base_profile": self.base.days,
            "forecast": self.forecast,
            "forecast_correction": {
                "enabled": bool(self.settings[CONF_FORECAST_CORRECTION]),
                "hours": self.correction.diagnostics(),
                "days": self.correction.days,
            },
            "grid_source": self.grid_source,
            "backup_switches_today": self.backup_switches,
            "grid_meter_difference": {
                "mean_w": self.meter_difference.value, "noticed": self.meter_difference.noticed,
                "valid_s": sum(seconds for _, _, seconds in self.meter_difference.samples),
            },
            "heater_requests": self.heater_requests(),
            "metrics": {"today": self.metrics.summary(), "history": self.metrics.history},
            "export": {
                "mode": self.export_mode, "select": self.export_select, "commanded": self.export_commanded,
                "pending": None if self.export_pending is None else asdict(self.export_pending),
                "confirmation": self._export_confirmation(),
                "foreign_since": self._export_foreign_since,
                "suspect": asdict(self._suspect),
                "state": {**asdict(self._export_state), "seen": sorted(self._export_state.seen)},
                "probe": asdict(self._probe),
                "forecast_factor": self.forecast_factor.days,
            },
        }


def _allocation_changed(old: dict[str, Any], new: dict[str, Any]) -> bool:
    """The heater's allocation moved enough, or its place in the walk changed."""
    return old.get("priority") != new.get("priority") or abs(
        (old.get("now_w") or 0) - (new.get("now_w") or 0)
    ) >= ALLOCATION_CHANGE


def _plan_changed(old: dict[str, Any], new: dict[str, Any]) -> bool:
    """The planned periods changed, or the expected stop moved by a minute."""
    if old.get("slots") != new.get("slots"):
        return True
    a, b = _timestamp(old.get("running_until")), _timestamp(new.get("running_until"))
    if (a is None) != (b is None):
        return True
    return a is not None and abs(a - b) >= PLAN_CHANGE


def _margin_changed(old: dict[str, Any], new: dict[str, Any]) -> bool:
    """A change of more than 200 W of the margin or of the grid fill."""
    a, b = old.get("margin_w"), new.get("margin_w")
    if (a is None) != (b is None):
        return True
    return (a is not None and abs(a - b) > MARGIN_CHANGE) or abs(
        (old.get("grid_fill_w") or 0) - (new.get("grid_fill_w") or 0)
    ) > MARGIN_CHANGE


def _forecast_changed(old: dict[str, Any], new: dict[str, Any]) -> bool:
    """An hour appears or goes, or its expected or reserved surplus moves by 100 W."""
    if set(old["hours"]) != set(new["hours"]) or set(old["reserved_if_not_urgent"]) != set(
        new["reserved_if_not_urgent"]
    ):
        return True
    for key, value in new["hours"].items():
        before = old["hours"][key]
        if any(abs(value[field] - before[field]) >= FORECAST_CHANGE for field in value):
            return True
    return any(
        abs(watts - old["reserved_if_not_urgent"][key]) >= FORECAST_CHANGE
        for key, watts in new["reserved_if_not_urgent"].items()
    )
