"""Grid-feed loads inside Home Assistant: the virtual grid published over MQTT, and their form.

An EV charger reads the grid power from `ha/openevse/grid_status` (W, positive import and
negative export) and regulates itself between 6 and 16 A at 241 V. A water heater behind a
diverter (up to 1600 W) goes ahead of it.
"""

from datetime import timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant import config_entries
from homeassistant.const import CONF_NAME, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.solarsplit import load_settings
from custom_components.solarsplit.const import (
    CONF_CONDITION_ENTITY,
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
    CONF_IMPORT_SENSOR,
    CONF_LIMIT_ENTITY,
    CONF_LIMIT_MAX,
    CONF_LOAD_ENTITY,
    CONF_LOAD_TYPE,
    CONF_MAINTENANCE_ENTITY,
    CONF_MIN_OFF,
    CONF_MIN_ON,
    CONF_MODE_ENTITY,
    CONF_NOMINAL_POWER,
    CONF_OFF_DELAY,
    CONF_ON_DELAY,
    CONF_POWER_SENSOR,
    CONF_PRIORITY,
    CONF_SHADOW_MODE,
    CONF_SMOOTHING_WINDOW,
    CONF_SOLAR_ENTITY,
    CONF_SOLAR_OFF_DELAY,
    CONF_SOLAR_ON_DELAY,
    CONF_URGENCY_ENTITY,
    CONF_URGENCY_PRIORITY,
    DEFAULT_FEED_INTERVAL,
    DEFAULT_FEED_MAX_CURRENT,
    DEFAULT_FEED_MIN_CURRENT,
    DOMAIN,
    LOAD_TYPE_GRID_FEED,
    LOAD_TYPE_REGULABLE,
    SECTION_CONTROL,
    SECTION_DAILY_TARGET,
    SECTION_GRID_FEED,
    SUBENTRY_LOAD,
)

from .conftest import EXPORT, IMPORT
from .test_config_flow import _add_load, _reconfigure, _setup_entry

TOPIC = "ha/openevse/grid_status"
CHARGER_POWER = "sensor.charger_power"
PLUGGED = "binary_sensor.charger_ready"
HEATER = "switch.water_heater"
HEATER_POWER = "sensor.water_heater_power"
LIMIT = "number.diverter_max_power"
MODE = "select.diverter_mode"
POOL = "switch.pool_pump"
SUN = "binary_sensor.solar_production"
MAINTENANCE = "input_boolean.maintenance"
URGENT = "binary_sensor.charger_urgent"
CHARGER_ID, HEATER_ID, POOL_ID = "load_charger", "load_heater", "load_pool"
MIN_W = 6 * 241  # 1446 W
_CLOCK: FrozenDateTimeFactory


def _subentry(load_id: str, name: str, unique_id: str, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "data": {CONF_NAME: name, **data}, "subentry_type": SUBENTRY_LOAD, "title": name,
        "unique_id": unique_id, "subentry_id": load_id,
    }


def _charger(priority: int = 3, **extra: Any) -> dict[str, Any]:
    return _subentry(CHARGER_ID, "Charger", f"mqtt:{TOPIC}", {
        CONF_LOAD_TYPE: LOAD_TYPE_GRID_FEED, CONF_FEED_TOPIC: TOPIC, CONF_POWER_SENSOR: CHARGER_POWER,
        CONF_PRIORITY: priority, CONF_FEED_VOLTAGE: 241, **extra,
    })


def _heater(priority: int = 1) -> dict[str, Any]:
    return _subentry(HEATER_ID, "Water heater", HEATER, {
        CONF_LOAD_ENTITY: HEATER, CONF_NOMINAL_POWER: 1600, CONF_PRIORITY: priority,
        CONF_LOAD_TYPE: LOAD_TYPE_REGULABLE, CONF_POWER_SENSOR: HEATER_POWER, CONF_LIMIT_ENTITY: LIMIT,
        CONF_MODE_ENTITY: MODE, CONF_LIMIT_MAX: 1600,
    })


def _pool(priority: int = 2) -> dict[str, Any]:
    return _subentry(POOL_ID, "Pool pump", POOL, {
        CONF_LOAD_ENTITY: POOL, CONF_NOMINAL_POWER: 530, CONF_PRIORITY: priority,
        CONF_ON_DELAY: 60, CONF_OFF_DELAY: 0, CONF_MIN_ON: 0, CONF_MIN_OFF: 0,
    })


def _watts(hass: HomeAssistant, entity_id: str, watts: float) -> None:
    hass.states.async_set(entity_id, str(watts), {"unit_of_measurement": "W"})


async def _setup(
    hass: HomeAssistant, loads: list | None = None, shadow: bool = False, mqtt: bool = True,
    heater: float = 1000, charger: float = 2000, **settings: Any,
) -> tuple[MockConfigEntry, list]:
    """The heater draws 1000 W of its 1600 W and the charger 2000 W, with nothing exported."""
    hass.states.async_set(HEATER, "on")
    _watts(hass, HEATER_POWER, heater)
    hass.states.async_set(LIMIT, "1600", {"min": 0, "max": 3500, "step": 50})
    hass.states.async_set(MODE, "Auto")
    hass.states.async_set(POOL, "off")
    _watts(hass, CHARGER_POWER, charger)
    calls = async_mock_service(hass, "mqtt", "publish") if mqtt else []
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=DOMAIN,
        data={
            CONF_EXPORT_SENSOR: EXPORT, CONF_IMPORT_SENSOR: IMPORT, CONF_SHADOW_MODE: shadow,
            CONF_SMOOTHING_WINDOW: 0, CONF_SOLAR_ON_DELAY: 0, CONF_SOLAR_OFF_DELAY: 0, **settings,
        },
        subentries_data=loads if loads is not None else [_heater(), _charger()],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, calls


@pytest.fixture(autouse=True)
def clock(freezer: FrozenDateTimeFactory) -> FrozenDateTimeFactory:
    """A frozen clock: every cycle of `_cycle` is one cycle interval (5 s) after the last one."""
    global _CLOCK
    _CLOCK = freezer
    return freezer


async def _cycle(hass: HomeAssistant, entry: MockConfigEntry, export: float = 0, imp: float = 0) -> None:
    _CLOCK.tick(timedelta(seconds=5))
    _watts(hass, EXPORT, export)
    _watts(hass, IMPORT, imp)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def _sensor(hass: HomeAssistant, key: str, load_id: str = CHARGER_ID):
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{load_id}_{key}")
    assert entity_id, key
    return hass.states.get(entity_id)


def _payloads(calls: list) -> list[str]:
    return [call.data["payload"] for call in calls]


# ---------------------------------------------------------------------------
# The virtual grid
# ---------------------------------------------------------------------------


async def test_publishes_the_real_grid_plus_what_the_heater_can_still_take(hass: HomeAssistant) -> None:
    entry, calls = await _setup(hass)
    # Budget 0 + 1000 + 2000 - 100 = 2900 W: the heater claims its 1600 W and draws 1000 W.
    assert calls[-1].data == {"topic": TOPIC, "payload": "600", "retain": False}
    state = _sensor(hass, "load_state")
    assert state.state == "on"
    assert state.attributes["grid"] == 0
    assert state.attributes["reserve_ahead"] == 600
    assert state.attributes["reserve_loads"] == {"Water heater": 600}
    assert state.attributes["virtual_grid"] == 600
    assert state.attributes["publishing"] is True
    assert state.attributes["min_start_power"] == MIN_W
    assert state.attributes["available"] is True
    assert state.attributes["power"] == 2000
    assert _sensor(hass, "load_reason").state == "grid_feed_reserved"
    # The real grid moves: the virtual one follows it.
    await _cycle(hass, entry, imp=250)
    assert calls[-1].data["payload"] == "850"


async def test_heater_at_its_maximum_reserves_nothing(hass: HomeAssistant) -> None:
    entry, calls = await _setup(hass, heater=1600, charger=1500)
    await _cycle(hass, entry, export=400)
    assert calls[-1].data["payload"] == "-400"
    assert _sensor(hass, "load_state").attributes["reserve_ahead"] == 0
    assert _sensor(hass, "load_reason").state == "grid_feed"


async def test_pump_about_to_start_reserves_its_power(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, calls = await _setup(hass, loads=[_pool(1), _charger()], charger=2000)
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=100)
    # The charger's 2000 W cover the pump, which waits its switch-on delay.
    assert _sensor(hass, "load_reason", POOL_ID).state == "on_delay"
    assert calls[-1].data["payload"] == "430"
    assert _sensor(hass, "load_state").attributes["reserve_loads"] == {"Pool pump": 530}
    # The charger gives the 530 W back, the delay ends and the pump starts.
    _watts(hass, CHARGER_POWER, 1470)
    freezer.tick(timedelta(seconds=61))
    await _cycle(hass, entry, export=630)
    assert len(switch_on) == 1
    hass.states.async_set(POOL, "on")
    await _cycle(hass, entry, export=100)
    assert calls[-1].data["payload"] == "-100"
    assert _sensor(hass, "load_state").attributes["reserve_ahead"] == 0


async def test_retain_and_voltage_sensor(hass: HomeAssistant) -> None:
    hass.states.async_set("sensor.voltage", "236.5")
    _, calls = await _setup(hass, loads=[_heater(), _charger(**{
        CONF_FEED_RETAIN: True, CONF_FEED_VOLTAGE_SENSOR: "sensor.voltage",
    })])
    assert calls[-1].data["retain"] is True
    assert _sensor(hass, "load_state").attributes["min_start_power"] == 1419  # 6 A at 236.5 V
    # Unknown voltage: the fixed one stands in.
    hass.states.async_set("sensor.voltage", STATE_UNAVAILABLE)
    await _cycle(hass, hass.config_entries.async_entries(DOMAIN)[0])
    assert _sensor(hass, "load_state").attributes["min_start_power"] == MIN_W


async def test_minimum_and_maximum_as_powers(hass: HomeAssistant) -> None:
    await _setup(hass, loads=[_charger(**{CONF_FEED_MIN_POWER: 1500, CONF_FEED_MAX_POWER: 7400})], charger=0)
    assert _sensor(hass, "load_state").attributes["min_start_power"] == 1500


async def test_never_faster_than_its_interval(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, calls = await _setup(hass, loads=[_heater(), _charger(**{CONF_FEED_INTERVAL: 15})])
    assert len(calls) == 1
    for _ in range(2):
        await _cycle(hass, entry)
    assert len(calls) == 1
    await _cycle(hass, entry, imp=100)
    assert _payloads(calls) == ["600", "700"]


async def test_default_interval_publishes_every_cycle(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, calls = await _setup(hass)
    for _ in range(3):
        await _cycle(hass, entry)
    assert len(calls) == 4


# ---------------------------------------------------------------------------
# The real grid, with nothing reserved
# ---------------------------------------------------------------------------


async def test_not_available_publishes_the_real_grid(hass: HomeAssistant) -> None:
    hass.states.async_set(PLUGGED, "off")
    entry, calls = await _setup(hass, loads=[_heater(), _charger(**{CONF_FEED_AVAILABLE_ENTITY: PLUGGED})])
    assert calls[-1].data["payload"] == "0"
    state = _sensor(hass, "load_state")
    assert state.attributes["available"] is False and state.attributes["reserve_ahead"] == 0
    assert _sensor(hass, "load_reason").state == "not_eligible"
    await _cycle(hass, entry, export=500)
    assert calls[-1].data["payload"] == "-500"
    # Plugged in: the reserve is back.
    hass.states.async_set(PLUGGED, "on")
    await _cycle(hass, entry)
    assert calls[-1].data["payload"] == "600"
    assert _sensor(hass, "load_state").attributes["available"] is True


async def test_availability_by_another_state_and_unknown(hass: HomeAssistant) -> None:
    hass.states.async_set("sensor.charger_mode", "eco")
    entry, calls = await _setup(hass, loads=[_heater(), _charger(**{
        CONF_FEED_AVAILABLE_ENTITY: "sensor.charger_mode", CONF_FEED_AVAILABLE_STATE: "eco",
    })])
    assert calls[-1].data["payload"] == "600"
    hass.states.async_set("sensor.charger_mode", "fast")
    await _cycle(hass, entry, imp=300)
    assert calls[-1].data["payload"] == "300"
    hass.states.async_set("sensor.charger_mode", STATE_UNKNOWN)
    await _cycle(hass, entry, imp=300)
    assert calls[-1].data["payload"] == "300"
    assert _sensor(hass, "load_reason").state == "condition_unknown"


async def test_usage_condition_counts_as_availability(hass: HomeAssistant) -> None:
    hass.states.async_set(PLUGGED, "off")
    _, calls = await _setup(hass, loads=[_heater(), _charger(**{CONF_CONDITION_ENTITY: PLUGGED})])
    assert calls[-1].data["payload"] == "0"
    assert _sensor(hass, "load_state").attributes["available"] is False


async def test_no_solar_production_publishes_the_real_grid(hass: HomeAssistant) -> None:
    hass.states.async_set(SUN, "off")
    entry, calls = await _setup(hass, **{CONF_SOLAR_ENTITY: SUN})
    await _cycle(hass, entry, imp=3000)
    assert calls[-1].data["payload"] == "3000"
    assert _sensor(hass, "load_reason").state == "no_solar"
    assert _sensor(hass, "load_state").attributes["reserve_ahead"] == 0


async def test_paused_publishes_the_real_grid(hass: HomeAssistant) -> None:
    entry, calls = await _setup(hass)
    entry.runtime_data.set_active(False)
    await _cycle(hass, entry, export=200)
    assert calls[-1].data["payload"] == "-200"
    assert _sensor(hass, "load_state").attributes["reserve_ahead"] == 0


async def test_unmanaged_publishes_the_real_grid(hass: HomeAssistant) -> None:
    entry, calls = await _setup(hass)
    entry.runtime_data.set_managed(CHARGER_ID, False)
    await _cycle(hass, entry, export=200)
    assert calls[-1].data["payload"] == "-200"
    assert _sensor(hass, "load_state").state == "unmanaged"


async def test_maintenance_publishes_the_real_grid(hass: HomeAssistant) -> None:
    hass.states.async_set(MAINTENANCE, "off")
    entry, calls = await _setup(hass, **{CONF_MAINTENANCE_ENTITY: MAINTENANCE})
    assert calls[-1].data["payload"] == "600"
    hass.states.async_set(MAINTENANCE, "on")
    await _cycle(hass, entry, imp=120)
    assert calls[-1].data["payload"] == "120"
    state = _sensor(hass, "load_state")
    assert state.attributes["reserve_ahead"] == 0 and state.attributes["reserve_loads"] == {}


# ---------------------------------------------------------------------------
# Nothing published
# ---------------------------------------------------------------------------


async def test_unknown_grid_publishes_nothing(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, calls = await _setup(hass)
    hass.states.async_set(EXPORT, STATE_UNAVAILABLE)
    freezer.tick(timedelta(seconds=5))
    await entry.runtime_data.async_refresh()
    assert len(calls) == 1  # the charger's own watchdog takes over
    state = _sensor(hass, "load_state")
    assert state.attributes["grid"] is None and state.attributes["virtual_grid"] is None
    assert state.attributes["publishing"] is False


async def test_frozen_grid_publishes_nothing(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, calls = await _setup(hass)
    await _cycle(hass, entry, export=300)
    sent = len(calls)
    freezer.tick(timedelta(seconds=60))  # no report within the stale data timeout
    await entry.runtime_data.async_refresh()
    assert len(calls) == sent


async def test_shadow_mode_publishes_nothing(hass: HomeAssistant) -> None:
    entry, calls = await _setup(hass, shadow=True)
    await _cycle(hass, entry)
    assert calls == []
    state = _sensor(hass, "load_state")
    assert state.attributes["virtual_grid"] == 600 and state.attributes["publishing"] is False


async def test_nothing_published_after_unload(hass: HomeAssistant) -> None:
    entry, calls = await _setup(hass)
    sent = len(calls)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(calls) == sent
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(calls) == sent + 1  # the reloaded entry publishes again


async def test_without_mqtt_the_load_is_unavailable_with_a_repair_issue(hass: HomeAssistant) -> None:
    entry, _ = await _setup(hass, mqtt=False)
    assert _sensor(hass, "load_state").state == "unavailable"
    assert _sensor(hass, "load_state").attributes["publishing"] is False
    issues = ir.async_get(hass)
    issue = issues.async_get_issue(DOMAIN, f"mqtt_missing_{CHARGER_ID}")
    assert issue is not None and issue.translation_placeholders == {"load": "Charger"}
    # Its power is not surplus to hand out while it cannot be told anything.
    assert hass.states.get(
        er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_budget")
    ).state == "900.0"
    # MQTT is set up: it publishes and the issue goes.
    calls = async_mock_service(hass, "mqtt", "publish")
    await _cycle(hass, entry)
    assert calls[-1].data["payload"] == "600"
    assert issues.async_get_issue(DOMAIN, f"mqtt_missing_{CHARGER_ID}") is None


async def test_repair_issue_goes_with_the_entry(hass: HomeAssistant) -> None:
    entry, _ = await _setup(hass, mqtt=False)
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"mqtt_missing_{CHARGER_ID}") is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"mqtt_missing_{CHARGER_ID}") is None


async def test_unknown_power_is_unknown_not_zero(hass: HomeAssistant) -> None:
    entry, calls = await _setup(hass)
    hass.states.async_set(CHARGER_POWER, STATE_UNAVAILABLE)
    await _cycle(hass, entry, export=100)
    assert _sensor(hass, "load_state").state == "unavailable"
    assert calls[-1].data["payload"] == "-100"  # the real grid, nothing reserved


# ---------------------------------------------------------------------------
# Urgency, time on, entities
# ---------------------------------------------------------------------------


async def test_urgent_charger_goes_ahead_of_the_heater(hass: HomeAssistant) -> None:
    hass.states.async_set(URGENT, "off")
    entry, calls = await _setup(hass, loads=[_heater(), _charger(**{
        CONF_URGENCY_ENTITY: URGENT, CONF_URGENCY_PRIORITY: 1,
    })])
    assert calls[-1].data["payload"] == "600"
    hass.states.async_set(URGENT, "on")
    await _cycle(hass, entry)
    assert calls[-1].data["payload"] == "0"
    assert _sensor(hass, "load_state").attributes["effective_priority"] == 1
    assert _sensor(hass, "load_reason").state == "grid_feed"


async def test_time_on_counts_while_it_draws(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.move_to("2026-06-01 10:00:00+00:00")
    entry, _ = await _setup(hass, charger=0)
    assert _sensor(hass, "load_state").state == "off"
    _watts(hass, CHARGER_POWER, 2000)
    await _cycle(hass, entry)
    freezer.tick(timedelta(minutes=30))
    await _cycle(hass, entry)
    assert float(_sensor(hass, "on_today").state) == pytest.approx(0.5, abs=0.01)


async def test_entities_of_a_grid_feed_load(hass: HomeAssistant) -> None:
    entry, _ = await _setup(hass)
    registry = er.async_get(hass)
    keys = {
        entity.translation_key for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
        if entity.unique_id.startswith(CHARGER_ID)
    }
    assert keys == {"load_state", "load_reason", "on_today", "managed", "priority"}


# ---------------------------------------------------------------------------
# The form
# ---------------------------------------------------------------------------

FORM = {CONF_NAME: "Charger", CONF_LOAD_TYPE: LOAD_TYPE_GRID_FEED, CONF_POWER_SENSOR: CHARGER_POWER}


async def test_add_grid_feed_load_with_defaults(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _add_load(hass, entry, {**FORM, SECTION_GRID_FEED: {CONF_FEED_TOPIC: f" {TOPIC} "}})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert subentry.unique_id == f"mqtt:{TOPIC}"
    assert SECTION_GRID_FEED not in subentry.data  # stored flat
    settings = load_settings(subentry)
    assert settings[CONF_FEED_TOPIC] == TOPIC
    assert settings[CONF_FEED_RETAIN] is False
    assert settings[CONF_FEED_INTERVAL] == DEFAULT_FEED_INTERVAL
    assert settings[CONF_FEED_MIN_CURRENT] == DEFAULT_FEED_MIN_CURRENT == 6
    assert settings[CONF_FEED_MAX_CURRENT] == DEFAULT_FEED_MAX_CURRENT == 16
    assert settings[CONF_LOAD_ENTITY] is None and settings[CONF_NOMINAL_POWER] is None
    # The entry reloads with the load and runs.
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.LOADED


@pytest.mark.parametrize(
    ("changes", "errors"),
    [
        ({SECTION_GRID_FEED: {}}, {"base": "grid_feed_incomplete"}),
        ({CONF_POWER_SENSOR: None, SECTION_GRID_FEED: {CONF_FEED_TOPIC: TOPIC}}, {"base": "grid_feed_incomplete"}),
        ({SECTION_GRID_FEED: {CONF_FEED_TOPIC: "ha/+/grid"}}, {"base": "grid_feed_topic"}),
        ({SECTION_GRID_FEED: {CONF_FEED_TOPIC: TOPIC, CONF_FEED_MAX_CURRENT: 5}}, {"base": "grid_feed_range"}),
        ({SECTION_GRID_FEED: {CONF_FEED_TOPIC: TOPIC, CONF_FEED_MIN_POWER: 4000}}, {"base": "grid_feed_range"}),
        (
            {SECTION_GRID_FEED: {CONF_FEED_TOPIC: TOPIC}, SECTION_DAILY_TARGET: {"min_hours": 2}},
            {"base": "minimum_relay_only"},
        ),
    ],
)
async def test_grid_feed_load_is_validated(hass: HomeAssistant, changes: dict, errors: dict) -> None:
    entry = await _setup_entry(hass)
    result = await _add_load(hass, entry, {**FORM, **changes})
    assert result["errors"] == errors


async def test_a_topic_belongs_to_one_load(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    await _add_load(hass, entry, {**FORM, SECTION_GRID_FEED: {CONF_FEED_TOPIC: TOPIC}})
    result = await _add_load(hass, entry, {**FORM, CONF_NAME: "Other", SECTION_GRID_FEED: {CONF_FEED_TOPIC: TOPIC}})
    assert result["errors"] == {"base": "topic_in_use"}


async def test_the_other_types_still_need_their_entity_and_power(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _add_load(hass, entry, {CONF_NAME: "Pool pump", CONF_NOMINAL_POWER: 530})
    assert result["errors"] == {CONF_LOAD_ENTITY: "entity_required"}
    result = await _add_load(hass, entry, {CONF_NAME: "Pool pump", CONF_LOAD_ENTITY: POOL})
    assert result["errors"] == {CONF_NOMINAL_POWER: "nominal_power_required"}


async def test_editing_a_grid_feed_load_keeps_its_section(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    await _add_load(hass, entry, {
        **FORM,
        SECTION_GRID_FEED: {CONF_FEED_TOPIC: TOPIC, CONF_FEED_AVAILABLE_ENTITY: PLUGGED, CONF_FEED_VOLTAGE: 241},
        SECTION_CONTROL: {CONF_URGENCY_ENTITY: URGENT, CONF_URGENCY_PRIORITY: 2},
    })
    (subentry,) = entry.subentries.values()
    result = await _reconfigure(hass, entry, subentry.subentry_id, {CONF_PRIORITY: 4})
    assert result["reason"] == "reconfigure_successful"
    settings = load_settings(entry.subentries[subentry.subentry_id])
    assert settings[CONF_PRIORITY] == 4
    assert settings[CONF_FEED_TOPIC] == TOPIC and settings[CONF_FEED_VOLTAGE] == 241
    assert settings[CONF_FEED_AVAILABLE_ENTITY] == PLUGGED
    assert settings[CONF_URGENCY_ENTITY] == URGENT and settings[CONF_URGENCY_PRIORITY] == 2
    assert entry.subentries[subentry.subentry_id].unique_id == f"mqtt:{TOPIC}"


# ---------------------------------------------------------------------------
# The score: a charger with no car has no urgency to meet
# ---------------------------------------------------------------------------


def _charger_objective(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, Any] | None:
    return entry.runtime_data.metrics.summary()["loads"]["Charger"]["objective"]


async def test_a_charger_without_a_car_does_not_count_as_an_objective_met(hass: HomeAssistant) -> None:
    hass.states.async_set(URGENT, "off")
    hass.states.async_set(PLUGGED, "off")
    entry, _ = await _setup(hass, charger=0, loads=[_heater(), _charger(**{
        CONF_URGENCY_ENTITY: URGENT, CONF_URGENCY_PRIORITY: 1, CONF_FEED_AVAILABLE_ENTITY: PLUGGED,
    })])
    for _ in range(12):
        await _cycle(hass, entry)
    assert _charger_objective(hass, entry) == {
        "type": "urgency", "value": None, "counted": False, "excluded": "not_available",
        "blocked": False, "final": False,
    }
    assert entry.runtime_data.metrics.objectives_met is None
    # Not known whether a car is there: the same.
    hass.states.async_set(PLUGGED, STATE_UNKNOWN)
    for _ in range(12):
        await _cycle(hass, entry)
    assert _charger_objective(hass, entry)["counted"] is False
    # Plugged in: it counts from here, with the time it is available.
    hass.states.async_set(PLUGGED, "on")
    for _ in range(12):
        await _cycle(hass, entry)
    assert _charger_objective(hass, entry) == {
        "type": "urgency", "value": 100.0, "counted": True, "excluded": None, "blocked": False, "final": False,
    }
    assert entry.runtime_data.metrics.day.loads[CHARGER_ID].sun_s == 60
    hass.states.async_set(PLUGGED, "off")
    for _ in range(12):
        await _cycle(hass, entry)
    objective = _charger_objective(hass, entry)
    assert (objective["counted"], objective["excluded"], objective["value"]) == (True, "not_available", 100.0)
    assert entry.runtime_data.metrics.day.loads[CHARGER_ID].sun_s == 60
