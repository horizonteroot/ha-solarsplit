"""Control loop: reads Home Assistant, runs the engine, stores its marks and, outside shadow mode, acts.

The coordinator never decides. It turns entity states into engine inputs, keeps
the data that must survive between cycles, and executes the engine's action.
"""

from __future__ import annotations

import json
import logging
from collections import deque
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import CONF_NAME, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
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
    CONF_CYCLE_INTERVAL,
    CONF_DAY_START,
    CONF_DEADLINE,
    CONF_DEADLINE_ENTITY,
    CONF_EXPORT_SENSOR,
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
    CONF_FORECAST_ENTRIES,
    CONF_GLOBAL_CONDITION,
    CONF_GRID_MARGIN,
    CONF_GRID_SENSOR,
    CONF_GRID_SIGN,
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
    CONF_TARGET_ENTITY,
    CONF_TARGET_HOURS,
    CONF_URGENCY_ENTITY,
    CONF_URGENCY_PRIORITY,
    CONF_VARIABLE_ENTITY,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    CONF_ZERO_INJECTION_ENTITY,
    DOMAIN,
    GRID_SIGN_EXPORT_NEGATIVE,
    GRID_SOURCE_BACKUP,
    GRID_SOURCE_NONE,
    GRID_SOURCE_PRIMARY,
    LOAD_TYPE_GRID_FEED,
    LOAD_TYPE_REGULABLE,
    LOAD_TYPE_RELAY,
    MQTT_DOMAIN,
    PEER_DOMAIN,
    SOLAR_HYSTERESIS,
)
from .coordination import (
    DATA_CAPABILITIES,
    MESSAGE_CAPACITY_NOW,
    MESSAGE_POWER_MARGIN,
    MESSAGE_SOLAR_ALLOCATION,
    MESSAGE_SOLAR_STATE,
    MESSAGE_SURPLUS_FORECAST,
    MESSAGE_URGENCY,
    URGENCY_CRITICAL,
    Coordination,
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
from .forecast import async_read_forecast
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

MODE_NORMAL = "normal"
MODE_ZERO_INJECTION = "zero_injection"
MODE_PAUSED = "paused"
MODE_NO_SOLAR = "no_solar"  # no solar production: only SolarSplit's own loads and grid fill are managed
MODES = [MODE_NORMAL, MODE_ZERO_INJECTION, MODE_PAUSED, MODE_NO_SOLAR]

LOAD_ON = "on"
LOAD_OFF = "off"
LOAD_WAITING = "waiting"  # a change is wanted but a timing rule holds it
LOAD_BLOCKED = "blocked"  # off, and not allowed to start even with surplus
LOAD_MANUAL = "manual"
LOAD_UNMANAGED = "unmanaged"
LOAD_UNAVAILABLE = "unavailable"
LOAD_EXTERNAL = "external"  # a regulable load outside its automatic mode
LOAD_STATES = [
    LOAD_ON, LOAD_OFF, LOAD_WAITING, LOAD_BLOCKED, LOAD_MANUAL, LOAD_UNMANAGED, LOAD_UNAVAILABLE, LOAD_EXTERNAL,
]

# Reasons that keep a load off whatever the surplus. Lack of surplus (no_budget,
# waiting_higher, grid_limit) is not one of them: such a load is just off.
_BLOCKING = (
    Reason.NOT_ELIGIBLE, Reason.GLOBAL_CONDITION, Reason.GLOBAL_UNKNOWN, Reason.CONDITION_UNKNOWN,
    Reason.SWITCHED_OFF, Reason.TARGET_REACHED, Reason.WAITING_REQUEST, Reason.OUT_OF_SEASON,
    Reason.SEASON_UNKNOWN,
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
    # Readings are not learned from while it lasts; if it is `blocking`, nothing is switched
    maintenance: Window | None = None
    grid_source: str = GRID_SOURCE_PRIMARY  # where the grid reading came from, or none
    backup_switches: int = 0  # times the reading moved to the backup sensor today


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
        self._started = dt_util.utcnow().timestamp()  # waiting for the forecast counts from here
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
        # Coordination with TankWise: the session, and the data messages. In a cooperative
        # session TankWise's urgency replaces the heater's urgency entity, and a full tank
        # lets the loads behind the heater have the sun at once.
        self.coordination = Coordination(
            hass, domain=DOMAIN, peer_domain=PEER_DOMAIN, entry_id=entry.entry_id,
            cooperative=bool(self.settings[CONF_COOPERATIVE_MODE]),
            regulator_entities=self._regulator_entities,
            maintenance=lambda: self.window is not None,
            capabilities=DATA_CAPABILITIES,
        )
        self.heater_ids: set[str] = set()  # regulable loads on TankWise's heater, in this cycle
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

    def _regulator_entities(self) -> list[str]:
        """Entities of the regulable loads' regulators, announced to TankWise to tell the same heater."""
        return [
            entity
            for load in self.loads if load.regulable
            for entity in (load.limit_entity, load.mode_entity, load.output_entity) if entity
        ]

    def _peer_heater_ids(self) -> set[str]:
        """Regulable loads on the water heater TankWise manages; empty outside a cooperative session.

        A load is on it when one of its regulator entities is one TankWise announced, or
        belongs to the same device. If TankWise names the same heater but no load matches
        that way (it announced other entities of it), the first regulable load is taken.
        """
        peer = self.coordination.peer
        if self.coordination.state != "cooperative" or peer is None:
            return set()
        theirs = set(peer.regulator_entities)
        registry = er.async_get(self.hass)

        def device(entity_id: str) -> str | None:
            entry = registry.async_get(entity_id)
            return None if entry is None else entry.device_id

        their_devices = {d for d in map(device, theirs) if d}
        regulable = [load for load in self.loads if load.regulable]
        found = set()
        for load in regulable:
            ours = {e for e in (load.limit_entity, load.mode_entity, load.output_entity) if e}
            if ours & theirs or {d for d in map(device, ours) if d} & their_devices:
                found.add(load.id)
        if not found and regulable:
            found.add(min(regulable, key=lambda load: (load.priority, load.id)).id)
        return found

    def _peer_urgency(self) -> str | None:
        """TankWise's urgency level in a cooperative session; None: not known (the entity rules)."""
        message = self.coordination.received(MESSAGE_URGENCY)
        level = None if message is None else message.get("level")
        return level if isinstance(level, str) else None

    def _peer_full(self) -> bool:
        """TankWise says the heater can take nothing now (thermostat cut, tank full)."""
        message = self.coordination.received(MESSAGE_CAPACITY_NOW)
        if message is None:
            return False
        try:
            return float(message.get("max_w")) <= 0
        except (TypeError, ValueError):
            return False

    def _peer_accepts(self) -> bool | None:
        """Whether TankWise says the tank takes heat now; None: not said (older, no data)."""
        message = self.coordination.received(MESSAGE_CAPACITY_NOW)
        accepts = None if message is None else message.get("accepts_heat")
        return accepts if isinstance(accepts, bool) else None

    def _peer_rated(self) -> float | None:
        """The learned power of the heater's element, from TankWise; None: not said."""
        message = self.coordination.received(MESSAGE_CAPACITY_NOW)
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
            self.metrics.restore(await self._metrics_store.async_load())
        except Exception:  # the metrics never stop the loop: they start again from nothing
            _LOGGER.exception("Could not restore the saved metrics")
            self.metrics = Metrics(self.metrics.use_weight, self.metrics.objectives_weight)
        if (data := await self._store.async_load()) is None:
            return
        self.active = data.get("active", True)
        self.last_action = data.get("last_action")
        self.last_switch = data.get("last_switch")
        self.label_id = data.get("label_id")
        self.profile = HourlyProfile(data.get("surplus", {}))
        self.base = HourlyProfile(data.get("base", {}))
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
            "surplus": self.profile.days,
            "base": self.base.days,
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
                memory.target_done, memory.day_start, memory.rearm_at,
                None if objective is None else (objective.minimum, objective.maximum, objective.deadline),
            ))
        return (self.active, self._today, tuple(loads))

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
        hours, target = (objective.done, objective.maximum) if load.has_target else (None, None)
        target_done = memory.target_done == objective.key
        if load.has_target and None in (hours, target) and not target_done and eligible:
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
        self, now: float, mode: str, meas: Measurements | None, decision: Decision, states: list[LoadState]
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
            reserved = grid is not None and self.window is None and mode == MODE_NORMAL
            real = None if meas is None else -meas.net_now
            reserve = grid.reserve if reserved else 0.0
            virtual = None if real is None else real + reserve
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
            if load.grid_feed:
                ir.async_delete_issue(self.hass, DOMAIN, f"{ISSUE_MQTT}_{load.id}")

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
        )
        if key == self._plan_key:
            return
        self._plan_key = key
        if not requests:
            self.plans = {}
            return
        today = hour.date()
        covered = {dt_util.as_local(dt_util.utc_from_timestamp(t)).date() for t in self.forecast or {}}
        slots: list[Slot] = []
        start = hour
        while start.timestamp() < max(r.deadline for r in requests):
            buy_price, estimated = _price_at(buy, start, today)
            sell_price, _ = _price_at(sell, start, today)
            surplus, source = expected_surplus(
                start, self.forecast, covered, self.base, self.settings[CONF_BASE_LOAD], self.profile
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
        if current is None or not current.planned_at(now) or not state.min_pending:
            return state
        state = replace(state, planned=True)
        if (
            not current.fill_at(now) or self.provisional
            or state.eligible is not True or state.kind is not LoadKind.RELAY
        ):
            return state
        return replace(state, grid_fill=Reason.GRID_FILL if current.priced else Reason.GRID_FILL_NO_PRICE)

    async def _async_update_data(self) -> CycleResult:
        """Run one control cycle."""
        now = dt_util.utcnow().timestamp()
        self._today = dt_util.now().date().isoformat()
        self._midnight = dt_util.start_of_local_day().timestamp()
        grid = self._grid(now)

        global_entity = self.settings[CONF_GLOBAL_CONDITION]
        global_on = True if global_entity is None else entity_is_on(self._state(global_entity))
        zero_entity = self.settings[CONF_ZERO_INJECTION_ENTITY]
        zero_injection = False if zero_entity is None else entity_is_on(self._state(zero_entity))
        pause_reason = Reason.PAUSED
        if not self.active:
            mode = MODE_PAUSED
        elif zero_injection is None:
            mode, pause_reason = MODE_PAUSED, Reason.MODE_UNKNOWN
        elif zero_injection:
            mode = MODE_ZERO_INJECTION  # probing is not implemented yet: the engine stays paused
        else:
            mode = MODE_NORMAL
        self.solar = self._solar_production(now)
        if mode == MODE_NORMAL and not self.solar:
            mode = MODE_NO_SOLAR

        self.window = self._update_maintenance(now)
        self.heater_ids = self._peer_heater_ids()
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
        self._plan(now, states)
        states = [self._fill(state, now) for state in states]
        self._update_reserve(now, states)
        # No load is switched while the maintenance entity is on or within its margin, nor
        # right after the grid reading changed of sensor; the delays start again afterwards.
        hold = None
        if self.window is not None and self.window.blocking:
            hold = Reason.MAINTENANCE
        elif self._source_hold(now):
            hold = Reason.SOURCE_CHANGE
        decision = decide(
            now, meas, states, self.engine_config,
            self.last_action, active=mode in (MODE_NORMAL, MODE_NO_SOLAR), pause_reason=pause_reason,
            hold=hold,
        )
        for load in self.loads:
            memory = self.memory[load.id]
            memory.on_since = decision.on_since.get(load.id)
            memory.off_since = decision.off_since.get(load.id)
            # In a maintenance window a regulable load's draw is not trusted: never saturated.
            memory.saturated_since = None if self.window else decision.saturated_since.get(load.id)
            memory.saturated_w = None if self.window else decision.saturated_w.get(load.id)
            if load.id in decision.target_reached:
                memory.target_done = self.objectives[load.id].key
        elapsed = 0.0 if self._last_cycle is None else min(max(now - self._last_cycle, 0.0), 120.0)
        self._last_cycle = now
        for state in states:
            if state.regulator is not None and state.controlled and self.solar:
                self.memory[state.id].solar_today += state.consumption * elapsed / 3_600_000
        if meas is not None and self.window is None:
            # What managed loads could use, even the power of grid fill: the hour's surplus.
            used = sum(state.consumption for state in states if state.controlled or state.filling)
            local = dt_util.as_local(dt_util.utc_from_timestamp(now))
            self.profile.add(self._today, local.hour, meas.export_w - meas.import_w + used)
            if (pv := read_watts(self._state(self.settings[CONF_PV_SENSOR]))) is not None:
                # The house's base load: what it uses without any of SolarSplit's loads.
                loads = sum(state.consumption for state in states if state.available)
                self.base.add(self._today, local.hour, pv + meas.import_w - meas.export_w - loads)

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
        feeds = await self._async_publish_feeds(now, mode, meas, decision, states)
        self._save_memory_if_due(now)
        try:
            self._publish_coordination(now, mode, meas, states)
        except Exception:  # never let the messages stop the control loop
            _LOGGER.exception("Could not publish the coordination data")
        try:
            self._record_metrics(now, elapsed, meas, states, decision)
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
            loads={
                s.id: self._view(
                    s, decision, self.memory[s.id].on_time(now, self._midnight) / 3600,
                    self.objectives.get(s.id), self.plans.get(s.id), feeds.get(s.id),
                    *self._block_view(self.load(s.id)),
                )
                for s in states
            },
        )

    # ------------------------------------------------------------------
    # Coordination data messages (docs/coordination-protocol.md, phase 3)
    # ------------------------------------------------------------------

    def _publish_coordination(
        self, now: float, mode: str, meas: Measurements | None, states: list[LoadState]
    ) -> None:
        """Send TankWise SolarSplit's data messages (only in a cooperative session)."""
        coordination = self.coordination
        if coordination.peer is None:
            return
        coordination.publish(
            MESSAGE_SOLAR_STATE, {"production": self.solar, "mode": mode, "shadow": self.shadow},
            every=SEND_EVERY_QUARTER,
        )
        cap = self.grid_cap
        fill = sum(state.consumption for state in states if state.filling)
        coordination.publish(
            MESSAGE_POWER_MARGIN,
            {
                "margin_w": None if cap is None or meas is None else round(cap - meas.import_w),
                "grid_fill_w": round(fill),
            },
            every=SEND_EVERY_HEARTBEAT, changed=_margin_changed,
        )
        heater = [state for state in states if state.id in self.heater_ids]
        if self.solar and heater:
            # Only with solar production: at night the heater is TankWise's alone.
            walk = sorted(states, key=lambda state: state.order)
            first = min(heater, key=lambda state: state.order)
            coordination.publish(
                MESSAGE_SOLAR_ALLOCATION,
                {
                    "now_w": round(sum(state.consumption for state in heater if state.controlled)),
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
        covered = {dt_util.as_local(dt_util.utc_from_timestamp(t)).date() for t in self.forecast or {}}
        hours: dict[str, dict[str, float]] = {}
        while hour < end:
            expected, _ = expected_surplus(
                hour, self.forecast, covered, self.base, self.settings[CONF_BASE_LOAD], self.profile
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
        self, now: float, elapsed: float, meas: Measurements | None, states: list[LoadState], decision: Decision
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
        if load.has_minimum and (objective := self.objectives.get(load.id)) is not None:
            return ObjectiveSample(
                OBJECTIVE_HOURS, excluded, blocked, key=objective.key, done=objective.done,
                minimum=objective.minimum, deadline=objective.deadline,
            )
        if load.on_demand:
            request = self.memory[load.id].request
            return ObjectiveSample(
                OBJECTIVE_REQUEST, excluded, blocked, active=request, held=request and state.is_on
            )
        if load.urgency_entity is not None or (load.id in self.heater_ids and self._peer_urgency() is not None):
            return ObjectiveSample(OBJECTIVE_URGENCY, excluded, blocked, active=state.urgent)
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
        )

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
            "grid_source": self.grid_source,
            "backup_switches_today": self.backup_switches,
            "metrics": {"today": self.metrics.summary(), "history": self.metrics.history},
        }


def _allocation_changed(old: dict[str, Any], new: dict[str, Any]) -> bool:
    """The heater's allocation moved enough, or its place in the walk changed."""
    return old.get("priority") != new.get("priority") or abs(
        (old.get("now_w") or 0) - (new.get("now_w") or 0)
    ) >= ALLOCATION_CHANGE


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
