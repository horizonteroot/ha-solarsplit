"""Config and options flows."""

from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv
from pytest_homeassistant.common import MockConfigEntry

from custom_components.solarsplit import get_settings, load_settings
from custom_components.solarsplit.const import (
    CONF_AUTO_MANAGE,
    CONF_AUTO_STATE,
    CONF_CLEAR_BLOCK,
    CONF_EXPORT_SENSOR,
    CONF_GLOBAL_CONDITION,
    CONF_GRID_SENSOR,
    CONF_GRID_SIGN,
    CONF_HOURS_SENSOR,
    CONF_IMPORT_SENSOR,
    CONF_LIMIT_ENTITY,
    CONF_LIMIT_MAX,
    CONF_LIMIT_MIN,
    CONF_LIMIT_THRESHOLD,
    CONF_LOAD_ENTITY,
    CONF_LOAD_TYPE,
    CONF_MANAGE_AT,
    CONF_MODE_ENTITY,
    CONF_NOMINAL_POWER,
    CONF_ON_DEMAND,
    CONF_POWER_SENSOR,
    CONF_PRIORITY,
    CONF_REQUEST_FIRST,
    CONF_RESPECT_MANUAL,
    CONF_SAFETY_MARGIN,
    CONF_SEASON_ENTITY,
    CONF_SEASONS,
    CONF_STALE_TIMEOUT,
    CONF_TARGET_ENTITY,
    CONF_TARGET_HOURS,
    DEFAULT_AUTO_STATE,
    DEFAULT_GRID_SIGN,
    DEFAULT_LIMIT_THRESHOLD,
    DEFAULT_PRIORITY,
    DEFAULT_SAFETY_MARGIN,
    DEFAULT_STALE_TIMEOUT,
    DOMAIN,
    GRID_SIGN_EXPORT_POSITIVE,
    LOAD_TYPE_REGULABLE,
    LOAD_TYPE_RELAY,
    SECTION_CONTROL,
    SECTION_DAILY_TARGET,
    SECTION_GRID_FEED,
    SECTION_REGULABLE,
    SUBENTRY_LOAD,
)

try:
    from probatio import to_field_list as _fields
except ImportError:  # Home Assistant before 2026.9 validates its forms with voluptuous
    from voluptuous_serialize import convert as _fields

SENSORS = {CONF_EXPORT_SENSOR: "sensor.export", CONF_IMPORT_SENSOR: "sensor.import"}


async def test_user_flow_creates_single_entry(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], SENSORS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert get_settings(entry)[CONF_SAFETY_MARGIN] == DEFAULT_SAFETY_MARGIN
    assert get_settings(entry)[CONF_STALE_TIMEOUT] == DEFAULT_STALE_TIMEOUT

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow_updates_and_clears(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=DOMAIN,
        data={**SENSORS, CONF_GLOBAL_CONDITION: "input_boolean.house_occupied"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**SENSORS, CONF_SAFETY_MARGIN: 200}
    )
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    settings = get_settings(entry)
    assert settings[CONF_SAFETY_MARGIN] == 200
    assert settings[CONF_GLOBAL_CONDITION] is None


LOAD = {
    CONF_NAME: "Pool pump",
    CONF_LOAD_ENTITY: "switch.pool_pump",
    CONF_NOMINAL_POWER: 750,
}


async def _setup_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data=SENSORS)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    return entry


def _initial(fields: list[dict]) -> dict:
    """The data the frontend starts a form with (computeInitialHaFormData)."""
    data: dict = {}
    for field in fields:
        suggested = (field.get("description") or {}).get("suggested_value")
        if suggested is not None:
            data[field["name"]] = suggested
        elif "default" in field:
            data[field["name"]] = field["default"]
        elif field.get("type") == "expandable":
            inner = _initial(field["schema"])
            if field.get("required") or inner:
                data[field["name"]] = inner
    return data


def _submit(form: dict, changes: dict) -> dict:
    """What the frontend sends: the form's initial data with the user's changes.

    A section in `changes` updates that section; None clears a field.
    """
    data = _initial(_fields(form["data_schema"], custom_serializer=cv.custom_serializer))
    for key, value in changes.items():
        if isinstance(value, dict):
            data[key] = {**data.get(key, {}), **value}
        else:
            data[key] = value
    return _clean(data)


async def _export_step(hass: HomeAssistant, result: dict, changes: dict | None = None) -> dict:
    """Submit the export control step of the options, as the frontend would, when the flow has reached it."""
    if result["type"] is not FlowResultType.FORM or result["step_id"] != "export_control":
        return result
    return await hass.config_entries.options.async_configure(result["flow_id"], _submit(result, changes or {}))


def _clean(data: dict) -> dict:
    return {k: _clean(v) if isinstance(v, dict) else v for k, v in data.items() if v is not None}


async def _add_load(hass: HomeAssistant, entry: MockConfigEntry, data: dict) -> dict:
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_LOAD), context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.subentries.async_configure(result["flow_id"], _submit(result, data))


async def _reconfigure(hass: HomeAssistant, entry: MockConfigEntry, subentry_id: str, changes: dict) -> dict:
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_LOAD),
        context={"source": config_entries.SOURCE_RECONFIGURE, "subentry_id": subentry_id},
    )
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.subentries.async_configure(result["flow_id"], _submit(result, changes))


async def test_add_load_with_defaults(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _add_load(hass, entry, LOAD)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert subentry.title == "Pool pump"
    assert subentry.unique_id == "switch.pool_pump"
    settings = load_settings(subentry)
    assert settings[CONF_PRIORITY] == DEFAULT_PRIORITY
    assert settings[CONF_RESPECT_MANUAL] is True


async def test_entity_belongs_to_one_load(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    await _add_load(hass, entry, LOAD)
    result = await _add_load(hass, entry, {**LOAD, CONF_NAME: "Again"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_LOAD_ENTITY: "entity_in_use"}


async def test_reconfigure_load(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    await _add_load(hass, entry, {**LOAD, CONF_POWER_SENSOR: "sensor.pool_power"})
    (subentry,) = entry.subentries.values()
    result = await _reconfigure(
        hass, entry, subentry.subentry_id, {CONF_NAME: "Pool pump", CONF_PRIORITY: 1, CONF_POWER_SENSOR: None}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    subentry = entry.subentries[subentry.subentry_id]
    assert subentry.title == "Pool pump"
    settings = load_settings(subentry)
    assert settings[CONF_PRIORITY] == 1
    assert settings[CONF_POWER_SENSOR] is None  # cleared


HEATER = {
    CONF_NAME: "Water heater",
    CONF_LOAD_TYPE: LOAD_TYPE_REGULABLE,
    CONF_LOAD_ENTITY: "switch.water_heater",
    CONF_NOMINAL_POWER: 1600,
    CONF_POWER_SENSOR: "sensor.water_heater_power",
}
REGULABLE = {
    CONF_LIMIT_ENTITY: "number.diverter_max_power",
    CONF_MODE_ENTITY: "select.diverter_mode",
    CONF_LIMIT_MAX: 1600,
}


async def test_add_regulable_load(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _add_load(hass, entry, {**HEATER, SECTION_REGULABLE: REGULABLE})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert SECTION_REGULABLE not in subentry.data  # stored flat
    settings = load_settings(subentry)
    assert settings[CONF_LIMIT_ENTITY] == "number.diverter_max_power"
    assert settings[CONF_LIMIT_MAX] == 1600
    assert settings[CONF_AUTO_STATE] == DEFAULT_AUTO_STATE
    assert settings[CONF_LIMIT_THRESHOLD] == DEFAULT_LIMIT_THRESHOLD


async def test_regulable_load_needs_its_entities(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _add_load(hass, entry, {**HEATER, SECTION_REGULABLE: {CONF_MODE_ENTITY: "select.modo"}})
    assert result["errors"] == {"base": "regulable_incomplete"}
    no_power = {k: v for k, v in HEATER.items() if k != CONF_POWER_SENSOR}
    result = await _add_load(hass, entry, {**no_power, SECTION_REGULABLE: REGULABLE})
    assert result["errors"] == {"base": "regulable_incomplete"}
    result = await _add_load(hass, entry, {**HEATER, SECTION_REGULABLE: {**REGULABLE, CONF_LIMIT_MIN: 1600}})
    assert result["errors"] == {"base": "limit_range"}


async def test_relay_load_ignores_the_regulable_section(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _add_load(hass, entry, LOAD)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert load_settings(subentry)[CONF_LOAD_TYPE] == LOAD_TYPE_RELAY


async def test_add_load_with_daily_target(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    target = {CONF_HOURS_SENSOR: "sensor.pool_hours_today", CONF_TARGET_ENTITY: "input_number.pool_target_hours"}
    result = await _add_load(hass, entry, {**LOAD, SECTION_DAILY_TARGET: target})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert SECTION_DAILY_TARGET not in subentry.data
    settings = load_settings(subentry)
    assert settings[CONF_HOURS_SENSOR] == "sensor.pool_hours_today"
    assert settings[CONF_TARGET_ENTITY] == "input_number.pool_target_hours"
    assert settings[CONF_TARGET_HOURS] == 0


async def test_user_flow_with_signed_grid_sensor(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_GRID_SENSOR: "sensor.grid", CONF_GRID_SIGN: GRID_SIGN_EXPORT_POSITIVE}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    settings = get_settings(result["result"])
    assert settings[CONF_GRID_SENSOR] == "sensor.grid"
    assert settings[CONF_GRID_SIGN] == GRID_SIGN_EXPORT_POSITIVE
    assert settings[CONF_EXPORT_SENSOR] is None


@pytest.mark.parametrize(
    "sensors",
    [
        {},  # none
        {CONF_EXPORT_SENSOR: "sensor.export"},  # only one of the split sensors
        {**SENSORS, CONF_GRID_SENSOR: "sensor.grid"},  # both modes at once
    ],
)
async def test_user_flow_needs_one_grid_mode(hass: HomeAssistant, sensors: dict) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], sensors)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "grid_sensors"}


async def test_options_flow_switches_to_signed_grid_sensor(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data=SENSORS)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_GRID_SENSOR: "sensor.grid"})
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    settings = get_settings(entry)
    assert settings[CONF_GRID_SENSOR] == "sensor.grid"
    assert settings[CONF_GRID_SIGN] == DEFAULT_GRID_SIGN
    assert settings[CONF_EXPORT_SENSOR] is None and settings[CONF_IMPORT_SENSOR] is None  # cleared

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    result = await _export_step(hass, result)
    assert result["errors"] == {"base": "grid_sensors"}


# ---------------------------------------------------------------------------
# Sections filled by the frontend, manual control and season
# ---------------------------------------------------------------------------

SEASON = "input_select.temporada"


async def test_sections_have_no_default(hass: HomeAssistant) -> None:
    """With a default the frontend sends that default and ignores the section's fields."""
    entry = await _setup_entry(hass)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_LOAD), context={"source": config_entries.SOURCE_USER}
    )
    fields = _fields(result["data_schema"], custom_serializer=cv.custom_serializer)
    sections = [field for field in fields if field.get("type") == "expandable"]
    assert {field["name"] for field in sections} == {
        SECTION_CONTROL, SECTION_REGULABLE, SECTION_GRID_FEED, SECTION_DAILY_TARGET,
    }
    assert all(field["required"] and "default" not in field for field in sections)
    regulable = _initial(fields)[SECTION_REGULABLE]
    assert regulable[CONF_AUTO_STATE] == DEFAULT_AUTO_STATE
    assert regulable[CONF_LIMIT_THRESHOLD] == DEFAULT_LIMIT_THRESHOLD


async def test_editing_a_regulable_load_keeps_its_section(hass: HomeAssistant) -> None:
    """The bug: the section came back empty and its entities were cleared on save."""
    entry = await _setup_entry(hass)
    await _add_load(hass, entry, {**HEATER, SECTION_REGULABLE: REGULABLE})
    (subentry,) = entry.subentries.values()
    result = await _reconfigure(hass, entry, subentry.subentry_id, {CONF_PRIORITY: 2})
    assert result["reason"] == "reconfigure_successful"
    settings = load_settings(entry.subentries[subentry.subentry_id])
    assert settings[CONF_PRIORITY] == 2
    assert settings[CONF_LIMIT_ENTITY] == REGULABLE[CONF_LIMIT_ENTITY]
    assert settings[CONF_MODE_ENTITY] == REGULABLE[CONF_MODE_ENTITY]
    assert settings[CONF_LIMIT_MAX] == 1600


async def test_load_with_manual_control_options(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    control = {
        CONF_ON_DEMAND: True, CONF_REQUEST_FIRST: True, CONF_AUTO_MANAGE: True, CONF_MANAGE_AT: "03:30:00",
    }
    result = await _add_load(hass, entry, {**LOAD, SECTION_CONTROL: control})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert SECTION_CONTROL not in subentry.data  # stored flat
    settings = load_settings(subentry)
    assert settings[CONF_ON_DEMAND] is True
    assert settings[CONF_REQUEST_FIRST] is True
    assert settings[CONF_AUTO_MANAGE] is True
    assert settings[CONF_MANAGE_AT] == "03:30:00"
    assert settings[CONF_SEASONS] == []
    assert settings[CONF_CLEAR_BLOCK] is True  # on unless it is switched off


async def test_load_keeps_its_external_off_block_across_days_when_asked(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _add_load(hass, entry, {**LOAD, SECTION_CONTROL: {CONF_CLEAR_BLOCK: False}})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert load_settings(subentry)[CONF_CLEAR_BLOCK] is False
    assert entry.runtime_data.load(subentry.subentry_id).clear_block is False


async def _setup_with_season(hass: HomeAssistant) -> MockConfigEntry:
    hass.states.async_set(SEASON, "Verano", {"options": ["Verano", "Invierno", "Entretiempo"]})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={**SENSORS, CONF_SEASON_ENTITY: SEASON})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    return entry


async def test_seasons_offer_the_options_of_the_season_entity(hass: HomeAssistant) -> None:
    entry = await _setup_with_season(hass)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_LOAD), context={"source": config_entries.SOURCE_USER}
    )
    control = result["data_schema"].schema[SECTION_CONTROL].schema.schema
    seasons = next(value for key, value in control.items() if key == CONF_SEASONS)
    assert seasons.config["options"] == ["Verano", "Invierno", "Entretiempo"]
    assert seasons.config["multiple"] is True
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], _submit(result, {**LOAD, SECTION_CONTROL: {CONF_SEASONS: ["Verano"]}})
    )
    (subentry,) = entry.subentries.values()
    assert load_settings(subentry)[CONF_SEASONS] == ["Verano"]


async def test_seasons_kept_without_a_season_entity(hass: HomeAssistant) -> None:
    """Without the entity the field is hidden and the stored seasons stay."""
    entry = await _setup_entry(hass)
    await _add_load(hass, entry, LOAD)
    (subentry,) = entry.subentries.values()
    hass.config_entries.async_update_subentry(entry, subentry, data={**subentry.data, CONF_SEASONS: ["Verano"]})
    await hass.async_block_till_done()
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_LOAD),
        context={"source": config_entries.SOURCE_RECONFIGURE, "subentry_id": subentry.subentry_id},
    )
    assert CONF_SEASONS not in result["data_schema"].schema[SECTION_CONTROL].schema.schema
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], _submit(result, {}))
    assert result["reason"] == "reconfigure_successful"
    assert load_settings(entry.subentries[subentry.subentry_id])[CONF_SEASONS] == ["Verano"]


async def test_options_set_and_clear_the_season_entity(hass: HomeAssistant) -> None:
    entry = await _setup_with_season(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], SENSORS)
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert get_settings(entry)[CONF_SEASON_ENTITY] is None  # cleared


async def test_add_load_with_a_minimum_and_urgency(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    objective = {
        "min_hours": 4, "day_start": "17:00:00", "deadline": "09:00:00", "min_priority": 1,
        "window_start": "10:00:00", "window_end": "17:00:00",
    }
    control = {"urgency_entity": "binary_sensor.tankwise_plan_at_risk", "urgency_priority": 1}
    result = await _add_load(hass, entry, {**LOAD, SECTION_DAILY_TARGET: objective, "control": control})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    settings = load_settings(subentry)
    assert (settings["min_hours"], settings["deadline"], settings["day_start"]) == (4, "09:00:00", "17:00:00")
    assert settings["urgency_entity"] == "binary_sensor.tankwise_plan_at_risk"
    # Editing it keeps everything; clearing the window removes it
    result = await _reconfigure(hass, entry, subentry.subentry_id, {
        SECTION_DAILY_TARGET: {"window_start": None, "window_end": None},
    })
    assert result["reason"] == "reconfigure_successful"
    settings = load_settings(entry.subentries[subentry.subentry_id])
    assert settings["window_start"] is None and settings["min_hours"] == 4
    assert settings["urgency_entity"] == "binary_sensor.tankwise_plan_at_risk"


async def test_minimum_and_window_are_validated(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _add_load(hass, entry, {**HEATER, SECTION_REGULABLE: REGULABLE, SECTION_DAILY_TARGET: {"min_hours": 2}})
    assert result["errors"] == {"base": "minimum_relay_only"}
    result = await _add_load(hass, entry, {**LOAD, SECTION_DAILY_TARGET: {"window_start": "10:00:00"}})
    assert result["errors"] == {"base": "window_incomplete"}


async def test_options_set_the_prices_and_the_contracted_power(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    changes = {"buy_price_sensor": "sensor.pvpc", "contracted_power": 9200, "grid_margin": 1000}
    result = await hass.config_entries.options.async_configure(result["flow_id"], _submit(result, changes))
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    settings = get_settings(entry)
    assert settings["buy_price_sensor"] == "sensor.pvpc" and settings["sell_price_sensor"] is None
    assert entry.runtime_data.grid_cap == 8200


async def test_options_choose_the_solar_forecast_entries(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    entries = [("string_1", "String 1 (forecast_solar)"), ("string_2", "String 2 (forecast_solar)")]
    with patch("custom_components.solarsplit.config_flow.async_forecast_entries", return_value=entries):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], _submit(result, {"solar_forecast_entries": ["string_1", "string_2"], "base_load": 350})
        )
        result = await _export_step(hass, result)
    assert get_settings(entry)["solar_forecast_entries"] == ["string_1", "string_2"]
    assert get_settings(entry)["base_load"] == 350
    # No forecast entry to choose from (Forecast.Solar not loaded yet): the field is hidden and kept
    with patch("custom_components.solarsplit.config_flow.async_forecast_entries", return_value=[]):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert "solar_forecast_entries" not in result["data_schema"].schema
        result = await hass.config_entries.options.async_configure(result["flow_id"], _submit(result, {}))
        result = await _export_step(hass, result)
    assert get_settings(entry)["solar_forecast_entries"] == ["string_1", "string_2"]


async def test_options_cooperative_mode_is_off_until_the_user_enables_it(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    key = next(key for key in result["data_schema"].schema if key == "cooperative_mode")
    assert key.default() is False
    result = await hass.config_entries.options.async_configure(result["flow_id"], _submit(result, {}))
    result = await _export_step(hass, result)
    assert get_settings(entry)["cooperative_mode"] is False
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], _submit(result, {"cooperative_mode": True})
    )
    result = await _export_step(hass, result)
    await hass.async_block_till_done()
    assert get_settings(entry)["cooperative_mode"] is True
    assert entry.runtime_data.coordination.cooperative is True  # reloaded with the new option


async def test_options_set_and_clear_the_backup_grid_sensor(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    settings = get_settings(entry)
    assert settings["backup_grid_sensor"] is None and settings["backup_grid_sign"] == DEFAULT_GRID_SIGN
    assert (settings["solar_on_delay"], settings["solar_off_delay"]) == (120, 300)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    changes = {
        "backup_grid_sensor": "sensor.inverter_grid", "backup_grid_sign": GRID_SIGN_EXPORT_POSITIVE,
        "solar_on_delay": 60, "solar_off_delay": 600,
    }
    result = await hass.config_entries.options.async_configure(result["flow_id"], _submit(result, changes))
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    settings = get_settings(entry)
    assert settings["backup_grid_sensor"] == "sensor.inverter_grid"
    assert settings["backup_grid_sign"] == GRID_SIGN_EXPORT_POSITIVE
    assert (settings["solar_on_delay"], settings["solar_off_delay"]) == (60, 600)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    submitted = _submit(result, {})
    del submitted["backup_grid_sensor"]  # cleared in the form
    result = await hass.config_entries.options.async_configure(result["flow_id"], submitted)
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert get_settings(entry)["backup_grid_sensor"] is None


async def test_backup_grid_sensor_must_be_another_sensor(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], _submit(result, {"backup_grid_sensor": SENSORS[CONF_IMPORT_SENSOR]})
    )
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"backup_grid_sensor": "backup_grid_sensor"}


# ---------------------------------------------------------------------------
# Export control: the second step of the options
# ---------------------------------------------------------------------------


async def _to_export_step(hass: HomeAssistant, entry: MockConfigEntry, changes: dict | None = None) -> dict:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], _submit(result, changes or {}))
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "export_control"
    return result


async def test_export_control_is_off_until_the_user_chooses_a_mode(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    settings = get_settings(entry)
    assert settings["export_mode"] == "off" and settings["export_price_threshold"] == 0
    assert (settings["export_wait"], settings["export_min_power"]) == (5, 300)
    assert (settings["export_measure_interval"], settings["export_measure_time"]) == (10, 45)
    result = await _to_export_step(hass, entry)
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert get_settings(entry)["export_mode"] == "off"
    assert entry.runtime_data.export_mode == "off"


async def test_the_zero_injection_entity_of_an_older_version_is_kept(hass: HomeAssistant) -> None:
    """Set in the first form until 0.11.0: it is now the export-limited entity of the export control step."""
    hass.states.async_set("input_boolean.zero_injection", "off")
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=DOMAIN, data={**SENSORS, "zero_injection_entity": "input_boolean.zero_injection"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.runtime_data.export_mode == "off"  # nothing changes by itself

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert "zero_injection_entity" not in result["data_schema"].schema
    result = await hass.config_entries.options.async_configure(result["flow_id"], _submit(result, {}))
    submitted = _submit(result, {"export_mode": "follow"})
    assert submitted["zero_injection_entity"] == "input_boolean.zero_injection"  # shown in its new place
    result = await hass.config_entries.options.async_configure(result["flow_id"], submitted)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    settings = get_settings(entry)
    assert settings["export_mode"] == "follow"
    assert settings["zero_injection_entity"] == "input_boolean.zero_injection"

    # Cleared in the form: stored as none, and follow mode asks for it.
    result = await _to_export_step(hass, entry)
    submitted = _submit(result, {})
    del submitted["zero_injection_entity"]
    result = await hass.config_entries.options.async_configure(result["flow_id"], submitted)
    assert result["errors"] == {"zero_injection_entity": "export_entity_required"}
    submitted["export_mode"] = "off"
    result = await hass.config_entries.options.async_configure(result["flow_id"], submitted)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert get_settings(entry)["zero_injection_entity"] is None


async def test_use_curtailed_power_is_on_by_default_and_set_in_the_export_step(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    assert get_settings(entry)["export_use_curtailed"] is True
    result = await _to_export_step(hass, entry)
    assert "export_use_curtailed" in result["data_schema"].schema
    assert _submit(result, {})["export_use_curtailed"] is True  # shown on
    result = await _export_step(hass, result, {"export_use_curtailed": False})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert get_settings(entry)["export_use_curtailed"] is False
    assert entry.runtime_data.settings["export_use_curtailed"] is False
    # Kept when the options are saved again without touching it.
    result = await _to_export_step(hass, entry)
    result = await _export_step(hass, result)
    assert get_settings(entry)["export_use_curtailed"] is False


async def test_manage_mode_needs_the_sell_price_and_its_actuator(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _to_export_step(hass, entry)
    result = await _export_step(hass, result, {"export_mode": "manage", "export_switch": "switch.export_limit"})
    assert result["errors"] == {"base": "export_price_sensor"}

    result = await _to_export_step(hass, entry, {"sell_price_sensor": "sensor.injection_price"})
    flow = result["flow_id"]
    result = await hass.config_entries.options.async_configure(flow, _submit(result, {"export_mode": "manage"}))
    assert result["errors"] == {"export_switch": "export_entity_required"}
    scripts = {"export_mode": "manage", "export_actuator": "scripts", "export_limit_script": "script.limit"}
    result = await hass.config_entries.options.async_configure(flow, _submit(result, scripts))
    assert result["errors"] == {"export_release_script": "export_entity_required"}
    for actuator in ("number_w", "number_percent"):
        result = await hass.config_entries.options.async_configure(
            flow, _submit(result, {"export_mode": "manage", "export_actuator": actuator})
        )
        assert result["errors"] == {"export_number": "export_entity_required"}
    percent = {
        "export_mode": "manage", "export_actuator": "number_percent", "export_number": "number.power_limit",
        "export_percent_min": 50, "export_percent_max": 50,
    }
    result = await hass.config_entries.options.async_configure(flow, _submit(result, percent))
    assert result["errors"] == {"base": "export_percent_range"}
    result = await hass.config_entries.options.async_configure(
        flow, _submit(result, {**percent, "export_percent_min": 5, "export_price_threshold": 0.01})
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    settings = get_settings(entry)
    assert settings["sell_price_sensor"] == "sensor.injection_price"  # the first step is saved with it
    assert (settings["export_mode"], settings["export_actuator"]) == ("manage", "number_percent")
    assert (settings["export_percent_min"], settings["export_price_threshold"]) == (5, 0.01)
    assert settings["export_number"] == "number.power_limit" and settings["export_free_value"] is None
    assert entry.runtime_data.export_mode == "manage"


async def test_the_export_limited_entity_may_be_the_actuator_in_manage_mode(hass: HomeAssistant) -> None:
    """After 0.11: the old zero-injection entity is the switch manage mode limits with. No error, only a notice."""
    hass.states.async_set("input_boolean.zero_injection", "off")
    hass.states.async_set("sensor.sell_price", "0.05")
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=DOMAIN, data={
            **SENSORS, "zero_injection_entity": "input_boolean.zero_injection",
            "sell_price_sensor": "sensor.sell_price",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    result = await _to_export_step(hass, entry)
    result = await _export_step(
        hass, result, {"export_mode": "manage", "export_switch": "input_boolean.zero_injection"}
    )
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "export_entity_unused"
    assert not result.get("errors")
    assert result["description_placeholders"] == {"entity": "input_boolean.zero_injection"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    settings = get_settings(entry)
    assert settings["export_mode"] == "manage"
    assert settings["zero_injection_entity"] == settings["export_switch"] == "input_boolean.zero_injection"

    # Another entity, or none, is saved without the notice.
    result = await _to_export_step(hass, entry)
    result = await _export_step(hass, result, {"zero_injection_entity": "input_boolean.other"})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_the_confirmation_entity_needs_the_state_that_means_free(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    assert get_settings(entry)["export_confirm_entity"] is None
    assert get_settings(entry)["export_confirm_free_state"] is None
    assert get_settings(entry)["export_confirm_timeout"] == 10
    result = await _to_export_step(hass, entry, {"sell_price_sensor": "sensor.injection_price"})
    for key in ("export_confirm_entity", "export_confirm_free_state", "export_confirm_timeout"):
        assert key in result["data_schema"].schema
    flow = result["flow_id"]
    manage = {
        "export_mode": "manage", "export_switch": "input_boolean.export_limit",
        "export_confirm_entity": "binary_sensor.inverter_export_limit",
    }
    result = await hass.config_entries.options.async_configure(flow, _submit(result, manage))
    assert result["errors"] == {"export_confirm_free_state": "export_confirm_state_required"}
    result = await hass.config_entries.options.async_configure(
        flow, _submit(result, {**manage, "export_confirm_free_state": "  "})
    )
    assert result["errors"] == {"export_confirm_free_state": "export_confirm_state_required"}  # nothing is assumed
    result = await hass.config_entries.options.async_configure(
        flow, _submit(result, {**manage, "export_confirm_free_state": "on", "export_confirm_timeout": 4})
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    settings = entry.runtime_data.settings
    assert settings["export_confirm_entity"] == "binary_sensor.inverter_export_limit"
    assert (settings["export_confirm_free_state"], settings["export_confirm_timeout"]) == ("on", 4)

    # Kept when saved again, and cleared with the entity.
    result = await _to_export_step(hass, entry)
    result = await _export_step(hass, result)
    assert get_settings(entry)["export_confirm_free_state"] == "on"
    result = await _to_export_step(hass, entry)
    submitted = _submit(result, {})
    del submitted["export_confirm_entity"], submitted["export_confirm_free_state"]  # cleared in the form
    result = await hass.config_entries.options.async_configure(result["flow_id"], submitted)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    settings = get_settings(entry)
    assert settings["export_confirm_entity"] is None and settings["export_confirm_free_state"] is None
    assert settings["export_mode"] == "manage" and settings["export_confirm_timeout"] == 4


async def test_the_confirmation_entity_is_only_checked_in_manage_mode(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    result = await _to_export_step(hass, entry)
    result = await _export_step(hass, result, {"export_confirm_entity": "binary_sensor.inverter_export_limit"})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_hourly_forecast_correction_is_on_by_default_and_can_be_turned_off(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    assert get_settings(entry)["forecast_correction"] is True
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert _submit(result, {})["forecast_correction"] is True  # shown on
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], _submit(result, {"forecast_correction": False})
    )
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert get_settings(entry)["forecast_correction"] is False
    assert entry.runtime_data.settings["forecast_correction"] is False


async def test_grid_meter_difference_notice_is_150_w_by_default_and_0_turns_it_off(hass: HomeAssistant) -> None:
    entry = await _setup_entry(hass)
    assert get_settings(entry)["grid_difference_notice"] == 150
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], _submit(result, {"grid_difference_notice": 0})
    )
    result = await _export_step(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert get_settings(entry)["grid_difference_notice"] == 0
