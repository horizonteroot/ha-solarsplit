"""Constants for SolarSplit."""

from __future__ import annotations

DOMAIN = "solarsplit"
LABEL_NAME = "Surplus management"  # name of the label given to every entity, created if missing
# label_id of the label created by 0.5.0 and earlier ("Gestión de excedentes"): adopted when no label_id is saved yet
LEGACY_LABEL_ID = "gestion_de_excedentes"

CONF_GRID_SENSOR = "grid_sensor"  # one signed sensor, instead of export and import
CONF_GRID_SIGN = "grid_sign"
CONF_BACKUP_GRID_SENSOR = "backup_grid_sensor"  # signed sensor used while the main reading is unknown
CONF_BACKUP_GRID_SIGN = "backup_grid_sign"
# W of mean difference between the main and the backup meter that raises a notice; 0: never
CONF_GRID_DIFFERENCE_NOTICE = "grid_difference_notice"
CONF_EXPORT_SENSOR = "export_sensor"
CONF_IMPORT_SENSOR = "import_sensor"
CONF_PV_SENSOR = "pv_sensor"
CONF_ZERO_INJECTION_ENTITY = "zero_injection_entity"
CONF_GLOBAL_CONDITION = "global_condition"
CONF_CYCLE_INTERVAL = "cycle_interval"
CONF_SAFETY_MARGIN = "safety_margin"
CONF_SMOOTHING_WINDOW = "smoothing_window"
CONF_SETTLE_TIME = "settle_time"
CONF_ON_MARGIN = "on_margin"
CONF_IMPORT_TOLERANCE = "import_tolerance"
CONF_SHADOW_MODE = "shadow_mode"
CONF_STALE_TIMEOUT = "stale_timeout"
CONF_SEASON_ENTITY = "season_entity"  # input_select or select with the current season
CONF_BUY_PRICE_SENSOR = "buy_price_sensor"  # €/kWh now, with attributes price_00h…price_23h
CONF_SELL_PRICE_SENSOR = "sell_price_sensor"  # same, for the energy exported
CONF_CONTRACTED_POWER = "contracted_power"  # W; 0 = unknown: one load at a time in grid fill
CONF_GRID_MARGIN = "grid_margin"  # W kept below the contracted power by grid fill
CONF_FORECAST_ENTRIES = "solar_forecast_entries"  # config entries with a solar forecast, summed
CONF_BASE_LOAD = "base_load"  # W the house uses in an hour not learned yet
# The plan uses the forecast corrected hour by hour with the real production, where that has proved better
CONF_FORECAST_CORRECTION = "forecast_correction"
CONF_SOLAR_ENTITY = "solar_entity"  # binary sensor: on while there is solar production
CONF_MAINTENANCE_ENTITY = "maintenance_entity"  # on while devices are updated (a script, a boolean)
CONF_MAINTENANCE_MARGIN = "maintenance_margin"  # min of maintenance window after it goes off
CONF_SOLAR_THRESHOLD = "solar_threshold"  # W of PV above which there is production, without that entity
CONF_SOLAR_ON_DELAY = "solar_on_delay"  # s of production seen before leaving the mode without production
CONF_SOLAR_OFF_DELAY = "solar_off_delay"  # s without production seen before entering it
CONF_COOPERATIVE_MODE = "cooperative_mode"  # cooperative mode with the participants (docs/coordination-protocol.md)
# Which load goes first when a switched participant's load and a regulable one have the same priority
CONF_COOPERATIVE_ORDER = "cooperative_order"
ORDER_SWITCHED_FIRST = "switched_first"
ORDER_REGULABLE_FIRST = "regulable_first"
COOPERATIVE_ORDERS = [ORDER_SWITCHED_FIRST, ORDER_REGULABLE_FIRST]
CONF_SCORE_USE_WEIGHT = "score_use_weight"  # weight of the solar use in the day score (docs/metrics.md)
CONF_SCORE_OBJECTIVES_WEIGHT = "score_objectives_weight"  # weight of the objectives met
# Export control (docs/export-control.md). Nothing here knows about an inverter brand.
CONF_EXPORT_MODE = "export_mode"  # off, follow or manage
CONF_EXPORT_ACTUATOR = "export_actuator"  # manage: what limits the export
CONF_EXPORT_SWITCH = "export_switch"  # switch or input_boolean: on = limited
CONF_EXPORT_LIMIT_SCRIPT = "export_limit_script"  # script run to limit
CONF_EXPORT_RELEASE_SCRIPT = "export_release_script"  # script run to release
CONF_EXPORT_NUMBER = "export_number"  # number with the export limit in W, or the production limit in %
CONF_EXPORT_LIMITED_VALUE = "export_limited_value"  # number W: value while limited
CONF_EXPORT_FREE_VALUE = "export_free_value"  # number W: value while free; none = the entity's maximum
CONF_EXPORT_TARGET = "export_target"  # number %: W of export the loop holds
CONF_EXPORT_STEP = "export_step"  # number %: largest change per cycle, in %
CONF_EXPORT_DEADBAND = "export_deadband"  # number %: W around the target left alone
CONF_EXPORT_PERCENT_MIN = "export_percent_min"
CONF_EXPORT_PERCENT_MAX = "export_percent_max"
CONF_EXPORT_PRICE_THRESHOLD = "export_price_threshold"  # limit while the sell price is below it
CONF_EXPORT_WAIT = "export_wait"  # min of export no load can take before limiting
CONF_EXPORT_MIN_POWER = "export_min_power"  # W exported above which that time counts
CONF_EXPORT_CONDITION = "export_condition"  # while off, the export is not limited
CONF_EXPORT_MEASURE_INTERVAL = "export_measure_interval"  # min between two releases to measure
CONF_EXPORT_MEASURE_TIME = "export_measure_time"  # s a release to measure lasts
CONF_EXPORT_USE_CURTAILED = "export_use_curtailed"  # manage: the estimated curtailment is offered to the loads
CONF_EXPORT_CONFIRM_ENTITY = "export_confirm_entity"  # manage: the real state of the inverter's limiter
CONF_EXPORT_CONFIRM_FREE = "export_confirm_free_state"  # the state of that entity that means "free"
CONF_EXPORT_CONFIRM_TIMEOUT = "export_confirm_timeout"  # min a release may take to be confirmed

GRID_SIGN_EXPORT_NEGATIVE = "export_negative"  # negative = export, positive = import
GRID_SIGN_EXPORT_POSITIVE = "export_positive"
GRID_SIGNS = [GRID_SIGN_EXPORT_NEGATIVE, GRID_SIGN_EXPORT_POSITIVE]

EXPORT_MODE_OFF = "off"  # the export-limited entity, if any, only pauses the loop
EXPORT_MODE_FOLLOW = "follow"  # something else limits; SolarSplit keeps sharing by probing
EXPORT_MODE_MANAGE = "manage"  # SolarSplit decides when to limit and does it
EXPORT_MODES = [EXPORT_MODE_OFF, EXPORT_MODE_FOLLOW, EXPORT_MODE_MANAGE]
EXPORT_ACTUATOR_SWITCH = "switch"
EXPORT_ACTUATOR_SCRIPTS = "scripts"
EXPORT_ACTUATOR_NUMBER_W = "number_w"
EXPORT_ACTUATOR_NUMBER_PERCENT = "number_percent"
EXPORT_ACTUATORS = [
    EXPORT_ACTUATOR_SWITCH, EXPORT_ACTUATOR_SCRIPTS, EXPORT_ACTUATOR_NUMBER_W, EXPORT_ACTUATOR_NUMBER_PERCENT,
]
DEFAULT_EXPORT_MODE = EXPORT_MODE_OFF  # an installation that updates behaves as before
DEFAULT_EXPORT_ACTUATOR = EXPORT_ACTUATOR_SWITCH
DEFAULT_EXPORT_LIMITED_VALUE = 0  # W
DEFAULT_EXPORT_TARGET = 0  # W
DEFAULT_EXPORT_STEP = 10  # %
DEFAULT_EXPORT_DEADBAND = 100  # W
DEFAULT_EXPORT_PERCENT_MIN = 0
DEFAULT_EXPORT_PERCENT_MAX = 100
DEFAULT_EXPORT_PRICE_THRESHOLD = 0.0  # per kWh
DEFAULT_EXPORT_WAIT = 5  # min
DEFAULT_EXPORT_MIN_POWER = 300  # W
DEFAULT_EXPORT_MEASURE_INTERVAL = 10  # min
DEFAULT_EXPORT_MEASURE_TIME = 45  # s
DEFAULT_EXPORT_USE_CURTAILED = True  # loads first, curtailment after
DEFAULT_EXPORT_CONFIRM_TIMEOUT = 10  # min

DEFAULT_GRID_SIGN = GRID_SIGN_EXPORT_NEGATIVE
DEFAULT_SHADOW_MODE = True  # decide and publish, but never switch a load
DEFAULT_COOPERATIVE_MODE = False  # the user enables it; never enabled by itself
DEFAULT_COOPERATIVE_ORDER = ORDER_SWITCHED_FIRST
DEFAULT_CYCLE_INTERVAL = 5  # s, control loop period
DEFAULT_SAFETY_MARGIN = 100  # W, never hand out the last watts
DEFAULT_SMOOTHING_WINDOW = 30  # s, moving average of the measurements
DEFAULT_SETTLE_TIME = 30  # s, wait after a change before the next one
DEFAULT_ON_MARGIN = 100  # W, extra budget a load needs to be switched on
DEFAULT_IMPORT_TOLERANCE = 150  # W, deficit tolerated before a load is switched off
DEFAULT_STALE_TIMEOUT = 20  # s, a grid reading not reported for longer is unknown; 0 = never
DEFAULT_CONTRACTED_POWER = 0  # W, unknown
DEFAULT_GRID_MARGIN = 1000  # W
DEFAULT_BASE_LOAD = 400  # W
DEFAULT_GRID_DIFFERENCE_NOTICE = 150  # W
DEFAULT_FORECAST_CORRECTION = True
DEFAULT_SOLAR_THRESHOLD = 100  # W
DEFAULT_SOLAR_ON_DELAY = 120  # s
DEFAULT_SOLAR_OFF_DELAY = 300  # s
DEFAULT_MAINTENANCE_MARGIN = 10  # min
DEFAULT_SCORE_USE_WEIGHT = 60
DEFAULT_SCORE_OBJECTIVES_WEIGHT = 40
MAINTENANCE_DOMAINS = ["script", "input_boolean", "binary_sensor", "switch"]
SOLAR_HYSTERESIS = 50  # W: production ends below the threshold less this

GRID_SOURCE_PRIMARY = "primary"  # the grid sensors of the entry
GRID_SOURCE_BACKUP = "backup"  # the backup grid sensor, while the main reading is unknown
GRID_SOURCE_NONE = "none"  # no usable reading: the grid is unknown
GRID_SOURCES = [GRID_SOURCE_PRIMARY, GRID_SOURCE_BACKUP, GRID_SOURCE_NONE]

MIN_CYCLE_INTERVAL = 2
MAX_CYCLE_INTERVAL = 60

# Load subentries
SUBENTRY_LOAD = "load"
LOAD_DOMAINS = ["switch", "input_boolean", "climate"]

CONF_LOAD_ENTITY = "entity_id"
CONF_NOMINAL_POWER = "nominal_power"
CONF_POWER_SENSOR = "power_sensor"
CONF_CIRCUIT_SENSOR = "circuit_sensor"  # power of the circuit the load is on, shared with others
CONF_PRIORITY = "priority"
CONF_MIN_ON = "min_on"
CONF_MIN_OFF = "min_off"
CONF_ON_DELAY = "on_delay"
CONF_OFF_DELAY = "off_delay"
CONF_NO_SKIP = "no_skip"
CONF_RESPECT_GLOBAL = "respect_global_condition"
CONF_CONDITION_ENTITY = "condition_entity"
CONF_CONDITION_STATE = "condition_state"
CONF_RESPECT_MANUAL = "respect_manual"
CONF_HVAC_MODE = "hvac_mode"
CONF_VARIABLE_ENTITY = "variable_entity"
CONF_LOAD_TYPE = "load_type"

# Regulable loads (a diverter): section of the load form, flattened when stored
SECTION_REGULABLE = "regulable"
CONF_LIMIT_ENTITY = "limit_entity"
CONF_MODE_ENTITY = "mode_entity"
CONF_AUTO_STATE = "auto_state"
CONF_LIMIT_MIN = "limit_min"
CONF_LIMIT_MAX = "limit_max"
CONF_LIMIT_THRESHOLD = "limit_threshold"
CONF_LIMIT_INTERVAL = "limit_interval"
CONF_OUTPUT_ENTITY = "output_entity"  # % of its output in use: at the top, it cannot take more

# Grid-feed loads (an EV charger that follows the grid power it reads from MQTT): section of
# the load form, flattened when stored
SECTION_GRID_FEED = "grid_feed"
CONF_FEED_TOPIC = "feed_topic"  # MQTT topic of the virtual grid: W, positive = import, negative = export
CONF_FEED_RETAIN = "feed_retain"
CONF_FEED_INTERVAL = "feed_interval"  # s between two publications; never faster than the cycle
CONF_FEED_MIN_POWER = "feed_min_power"  # W below which the load does not start; 0 = from the current
CONF_FEED_MIN_CURRENT = "feed_min_current"  # A
CONF_FEED_MAX_POWER = "feed_max_power"  # W; 0 = from the current
CONF_FEED_MAX_CURRENT = "feed_max_current"  # A
CONF_FEED_VOLTAGE = "feed_voltage"  # V, turns the currents into power
CONF_FEED_VOLTAGE_SENSOR = "feed_voltage_sensor"  # measured voltage; the fixed one stands in while unknown
CONF_FEED_AVAILABLE_ENTITY = "feed_available_entity"  # the load can take surplus while it has the state below
CONF_FEED_AVAILABLE_STATE = "feed_available_state"

# Manual control and season: section of the load form, flattened when stored
SECTION_CONTROL = "control"
CONF_ON_DEMAND = "on_demand"  # eligible only while someone else has switched it on
CONF_AUTO_MANAGE = "auto_manage"  # Manage switches itself back on
CONF_REQUEST_FIRST = "request_first"  # on demand: while requested, ahead of an urgent load on a tie
CONF_MANAGE_AT = "manage_at"  # local time at which Manage switches back on
CONF_CLEAR_BLOCK = "clear_block_at_day_change"  # the external-off block ends when the objective's day changes
CONF_SEASONS = "seasons"  # options of the season entity; empty = all year
CONF_URGENCY_ENTITY = "urgency_entity"  # while on, the load uses its urgency priority
CONF_URGENCY_PRIORITY = "urgency_priority"
CONF_HOLD_MAX = "hold_max"  # min, the longest hold a cooperative participant gets
CONF_STOP_NOTICE = "stop_notice"  # min before a foreseen stop a cooperative participant is told

# Daily objective: section of the load form, flattened when stored. The maximum keeps
# the keys of the former daily target.
SECTION_DAILY_TARGET = "daily_target"
CONF_HOURS_SENSOR = "hours_sensor"
CONF_TARGET_ENTITY = "target_entity"  # maximum hours, only with surplus
CONF_TARGET_HOURS = "target_hours"
CONF_MIN_HOURS = "min_hours"  # minimum hours, guaranteed before the deadline (relay loads)
CONF_MIN_ENTITY = "min_entity"
CONF_DAY_START = "day_start"  # local time at which the objective's day starts
CONF_DEADLINE = "deadline"  # local time by which the minimum must be met
CONF_DEADLINE_ENTITY = "deadline_entity"
CONF_MIN_PRIORITY = "min_priority"  # priority while the minimum is not met; 0 = the normal one
CONF_WINDOW_START = "window_start"  # preferred window for grid fill
CONF_WINDOW_END = "window_end"

LOAD_TYPE_RELAY = "relay"  # switched on and off (regulated externally while its variable entity is on)
LOAD_TYPE_REGULABLE = "regulable"  # regulates itself; SolarSplit only writes its power limit
LOAD_TYPE_GRID_FEED = "grid_feed"  # regulates itself from the grid power SolarSplit publishes for it
LOAD_TYPES = [LOAD_TYPE_RELAY, LOAD_TYPE_REGULABLE, LOAD_TYPE_GRID_FEED]

DEFAULT_PRIORITY = 10
DEFAULT_MIN_ON = 5  # min
DEFAULT_MIN_OFF = 5  # min
DEFAULT_ON_DELAY = 60  # s
DEFAULT_OFF_DELAY = 30  # s
DEFAULT_CONDITION_STATE = "on"
DEFAULT_HVAC_MODE = "cool"
HVAC_MODES = ["cool", "heat", "dry", "fan_only", "heat_cool", "auto"]
DEFAULT_TARGET_HOURS = 0  # h, 0 = no fixed daily target
DEFAULT_AUTO_STATE = "Auto"
DEFAULT_LIMIT_MIN = 0  # W
DEFAULT_LIMIT_MAX = 2000  # W
DEFAULT_LIMIT_THRESHOLD = 100  # W, smallest change of the limit worth writing
DEFAULT_LIMIT_INTERVAL = 30  # s, minimum time between two writes of the limit
DEFAULT_FEED_INTERVAL = 5  # s
DEFAULT_FEED_MIN_POWER = 0  # W, 0 = minimum current x voltage
DEFAULT_FEED_MIN_CURRENT = 6  # A
DEFAULT_FEED_MAX_POWER = 0  # W, 0 = maximum current x voltage
DEFAULT_FEED_MAX_CURRENT = 16  # A
DEFAULT_FEED_VOLTAGE = 230  # V
DEFAULT_FEED_AVAILABLE_STATE = "on"
FEED_AVAILABLE_DOMAINS = ["binary_sensor", "sensor", "input_boolean"]
MQTT_DOMAIN = "mqtt"
DEFAULT_MANAGE_AT = "00:00:00"
DEFAULT_CLEAR_BLOCK = True
DEFAULT_DAY_START = "00:00:00"
DEFAULT_MIN_HOURS = 0  # h, 0 = no minimum
DEFAULT_MIN_PRIORITY = 0  # 0 = keep the normal priority
DEFAULT_URGENCY_PRIORITY = 1
DEFAULT_HOLD_MAX = 60
DEFAULT_STOP_NOTICE = 5
URGENCY_DOMAINS = ["binary_sensor", "input_boolean", "switch"]
DEADLINE_DOMAINS = ["input_datetime", "sensor", "time"]
PRICE_DOMAINS = ["sensor"]
SEASON_DOMAINS = ["input_select", "select"]
