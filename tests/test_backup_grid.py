"""Backup grid sensor: used while the main reading is unknown, and no rash decision after a change."""

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.solarsplit.const import (
    CONF_BACKUP_GRID_SENSOR,
    CONF_BACKUP_GRID_SIGN,
    CONF_EXPORT_SENSOR,
    CONF_GRID_SENSOR,
    CONF_GRID_SIGN,
    CONF_IMPORT_SENSOR,
    CONF_SMOOTHING_WINDOW,
    DOMAIN,
    GRID_SIGN_EXPORT_NEGATIVE,
    GRID_SIGN_EXPORT_POSITIVE,
)

from .test_coordinator import (
    ENTRY_ID,
    POOL,
    _assert_grid_unknown,
    _entity,
    _load,
    _setup,
    _state,
)

MAIN = "sensor.grid_power"
BACKUP = "sensor.inverter_grid_power"
W = {"unit_of_measurement": "W"}


async def _start(hass: HomeAssistant, backup_sign: str = GRID_SIGN_EXPORT_POSITIVE, **settings: Any) -> MockConfigEntry:
    """Main sensor with export negative; by default the backup one counts the other way round."""
    hass.states.async_set(MAIN, "0", W)
    hass.states.async_set(BACKUP, "0", W)
    return await _setup(
        hass, shadow=False, loads=[_load("Pool", POOL, 750, 1)],
        **{
            CONF_GRID_SENSOR: MAIN, CONF_GRID_SIGN: GRID_SIGN_EXPORT_NEGATIVE,
            CONF_EXPORT_SENSOR: None, CONF_IMPORT_SENSOR: None,
            CONF_BACKUP_GRID_SENSOR: BACKUP, CONF_BACKUP_GRID_SIGN: backup_sign, **settings,
        },
    )


async def _cycle(hass: HomeAssistant, entry: MockConfigEntry, main: float | str | None, backup: float | str | None) -> None:
    """One cycle; None leaves a sensor without a new report (frozen once the timeout passes)."""
    for entity, value in ((MAIN, main), (BACKUP, backup)):
        if value is not None:
            hass.states.async_set(entity, str(value), W if not isinstance(value, str) else {})
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def _source(hass: HomeAssistant) -> tuple[str, int]:
    state = hass.states.get(_entity(hass, f"{ENTRY_ID}_grid_source"))
    return state.state, state.attributes["backup_switches_today"]


async def test_main_down_with_a_healthy_backup(hass: HomeAssistant) -> None:
    entry = await _start(hass)
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, 300, -300)  # importing 300 W on both
    assert _source(hass) == ("primary", 0)
    assert float(_state(hass, entry, "budget")) == -400

    await _cycle(hass, entry, "unavailable", 1500)  # the backup counts export as positive
    assert _source(hass) == ("backup", 1)
    assert float(_state(hass, entry, "budget")) == 1400
    assert [c.data["entity_id"] for c in switch_on] == [POOL]  # no smoothing window: decided at once

    await _cycle(hass, entry, "unknown", 1500)
    assert _source(hass) == ("backup", 1)  # still on it: not another switch


async def test_backup_with_the_same_sign_as_the_main_sensor(hass: HomeAssistant) -> None:
    entry = await _start(hass, backup_sign=GRID_SIGN_EXPORT_NEGATIVE)
    await _cycle(hass, entry, "unavailable", -1500)
    assert _source(hass) == ("backup", 1)
    assert float(_state(hass, entry, "budget")) == 1400
    await _cycle(hass, entry, "unavailable", 400)
    assert float(_state(hass, entry, "budget")) == -500


async def test_frozen_main_sensor_uses_the_backup(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry = await _start(hass)
    await _cycle(hass, entry, -1500, 1500)
    freezer.tick(timedelta(seconds=21))  # the main sensor has not reported within the timeout
    await _cycle(hass, entry, None, 1200)
    assert _source(hass) == ("backup", 1)
    assert float(_state(hass, entry, "budget")) == 1100


async def test_both_down_is_grid_unknown_as_before(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry = await _start(hass)
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, "unavailable", "unavailable")
    assert _source(hass) == ("none", 0)
    _assert_grid_unknown(hass, entry)
    assert switch_on == []

    await _cycle(hass, entry, "unavailable", 0)
    freezer.tick(timedelta(seconds=21))  # the backup freezes too
    await _cycle(hass, entry, "unavailable", None)
    assert _source(hass) == ("none", 1)
    _assert_grid_unknown(hass, entry)


async def test_goes_back_to_the_main_sensor_and_counts_the_switches_of_the_day(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass)
    await _cycle(hass, entry, 300, -300)
    await _cycle(hass, entry, "unavailable", -300)
    assert _source(hass) == ("backup", 1)
    await _cycle(hass, entry, 500, -2000)  # fresh again: the main sensor rules, whatever the backup says
    assert _source(hass) == ("primary", 1)
    assert float(_state(hass, entry, "budget")) == -600
    await _cycle(hass, entry, "unavailable", -300)
    assert _source(hass) == ("backup", 2)

    freezer.tick(timedelta(days=1))
    await _cycle(hass, entry, 300, -300)
    assert _source(hass) == ("primary", 0)  # a new day


async def test_no_decision_during_the_smoothing_window_after_a_change_of_source(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass, **{CONF_SMOOTHING_WINDOW: 30})
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, 300, -300)  # no surplus on the main sensor

    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, "unavailable", 2000)  # the backup shows plenty of surplus
    decision = hass.states.get(_entity(hass, f"{ENTRY_ID}_last_decision"))
    assert decision.state == "none" and decision.attributes["reason"] == "source_change"
    assert _state(hass, entry, "load_reason", POOL) == "source_change"
    assert _state(hass, entry, "load_state", POOL) == "waiting"
    # The smoothing started again: the budget is the backup's, not a mix of both meters.
    assert float(_state(hass, entry, "budget")) == 1900
    for _ in range(5):
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry, "unavailable", 2000)
    assert switch_on == []  # 25 s after the change

    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, "unavailable", 2000)
    assert [c.data["entity_id"] for c in switch_on] == [POOL]
    hass.states.async_set(POOL, "on")

    # Back to the main sensor: the same wait before anything is switched off.
    switch_off = async_mock_service(hass, "switch", "turn_off")
    entry.runtime_data.last_action = None  # past the settle time
    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, 900, 2000)  # the main sensor is back, importing
    assert _source(hass) == ("primary", 1)
    assert _state(hass, entry, "load_reason", POOL) == "source_change"
    for _ in range(5):
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry, 900, 2000)
    assert switch_off == []
    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, 900, 2000)
    assert [c.data["entity_id"] for c in switch_off] == [POOL]


async def test_recovering_from_grid_unknown_on_the_same_source_does_not_wait(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _start(hass, **{CONF_SMOOTHING_WINDOW: 30, CONF_BACKUP_GRID_SENSOR: None})
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, -2000, None)
    assert len(switch_on) == 1
    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, "unavailable", None)
    assert _source(hass) == ("none", 0)
    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, -2000, None)
    decision = hass.states.get(_entity(hass, f"{ENTRY_ID}_last_decision"))
    assert _source(hass) == ("primary", 0) and decision.attributes["reason"] != "source_change"


async def test_the_count_of_the_day_survives_a_restart(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    entry = await _start(hass)
    await _cycle(hass, entry, "unavailable", 0)
    await entry.runtime_data.async_save_memory()
    assert hass_storage[f"{DOMAIN}.{ENTRY_ID}"]["data"]["grid"]["backup_switches"] == 1
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _cycle(hass, entry, 0, 0)
    assert _source(hass) == ("primary", 1)
