"""The start-up window: nothing is decided while an input entity still has no state."""

import logging
from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.solarsplit.const import (
    CONF_BUY_PRICE_SENSOR,
    CONF_CONDITION_ENTITY,
    CONF_DEADLINE,
    CONF_DEADLINE_ENTITY,
    CONF_GLOBAL_CONDITION,
    CONF_HOURS_SENSOR,
    CONF_MIN_ENTITY,
    CONF_MIN_HOURS,
    CONF_SEASON_ENTITY,
    CONF_SELL_PRICE_SENSOR,
    DOMAIN,
)

from .test_coordinator import (
    ENTRY_ID,
    POOL,
    _cycle,
    _entity,
    _load,
    _morning,
    _setup,
    _sid,
    _state,
)
from .test_objectives import BUY, SELL, _set_prices

pytestmark = pytest.mark.startup_window

HOUSE = "input_boolean.house_occupied"
SEASON = "input_select.season"
HOURS = "sensor.poolwise_filtered_hours_today"
MINIMUM = "sensor.poolwise_guaranteed_hours"
DEADLINE = "sensor.poolwise_filtration_deadline"


def _watch(hass: HomeAssistant, entity_id: str) -> list[str]:
    """Every state an entity goes through from now on."""
    seen: list[str] = []

    @callback
    def _changed(event: Event[EventStateChangedData]) -> None:
        if (state := event.data["new_state"]) is not None:
            seen.append(state.state)

    async_track_state_change_event(hass, [entity_id], _changed)
    return seen


def _issues(hass: HomeAssistant) -> list[str]:
    return [issue_id for (domain, issue_id) in ir.async_get(hass).issues if domain == DOMAIN]


async def test_nothing_is_decided_while_the_global_condition_has_no_state(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A restart: the helper behind the global condition is restored five seconds later."""
    _morning(freezer)
    hass.states.async_set(HOUSE, STATE_UNAVAILABLE)
    entry = await _setup(hass, shadow=False, **{CONF_GLOBAL_CONDITION: HOUSE})
    switch_on = async_mock_service(hass, "switch", "turn_on")
    coordinator = entry.runtime_data
    states = _watch(hass, _entity(hass, f"{_sid(POOL)}_load_state"))
    reasons = _watch(hass, _entity(hass, f"{_sid(POOL)}_load_reason"))

    # The first cycle ran at set-up: the load is starting, not blocked.
    assert _state(hass, entry, "load_state", POOL) == "starting"
    assert _state(hass, entry, "load_reason", POOL) == "starting"
    assert _state(hass, entry, "mode") == "starting"
    assert coordinator.starting is True
    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, export=3000)
    assert _state(hass, entry, "load_state", POOL) == "starting"
    assert switch_on == []
    assert _issues(hass) == []
    # Nothing was measured either, with 3000 W exported and a load that could take them.
    assert coordinator.metrics.day.measured_s == 0
    assert coordinator.metrics.day.spill_total == 0
    assert coordinator.metrics.objectives == {}

    hass.states.async_set(HOUSE, "on")
    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, export=3000)
    assert coordinator.starting is False
    assert _state(hass, entry, "mode") == "normal"
    assert [call.data["entity_id"] for call in switch_on] == [POOL]
    # The time in the window is not charged to the first real cycle.
    assert coordinator.metrics.day.measured_s == 0
    freezer.tick(timedelta(seconds=5))
    await _cycle(hass, entry, export=3000)
    assert coordinator.metrics.day.measured_s == 5
    assert "blocked" not in states
    assert not {"global_unknown", "condition_unknown", "season_unknown"} & set(reasons)
    assert _issues(hass) == []


async def test_the_window_waits_for_every_input_of_a_managed_load(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    hass.states.async_set(SEASON, "winter", {"options": ["summer", "winter"]})
    hass.states.async_set(MINIMUM, STATE_UNKNOWN)
    hass.states.async_set(DEADLINE, STATE_UNAVAILABLE)
    cond = "binary_sensor.pool_allowed"
    entry = await _setup(hass, loads=[
        _load("Pool", POOL, 530, 1, **{
            CONF_CONDITION_ENTITY: cond, CONF_HOURS_SENSOR: HOURS, CONF_MIN_ENTITY: MINIMUM,
            CONF_DEADLINE_ENTITY: DEADLINE,
        }),
        _load("Spare", "switch.spare", 500, 2, **{CONF_CONDITION_ENTITY: "binary_sensor.never_there"}),
    ], **{CONF_SEASON_ENTITY: SEASON})
    coordinator = entry.runtime_data
    assert set(coordinator._startup_inputs()) == {
        SEASON, POOL, cond, HOURS, MINIMUM, DEADLINE, "switch.spare", "binary_sensor.never_there",
    }
    assert set(coordinator._startup_pending()) == {
        cond, HOURS, MINIMUM, DEADLINE, "switch.spare", "binary_sensor.never_there",
    }
    # A load with its Manage switch off is nobody's business: its entities are not waited for.
    coordinator.set_managed(_sid("switch.spare"), False)
    assert "binary_sensor.never_there" not in coordinator._startup_inputs()
    hass.states.async_set(cond, "on")
    hass.states.async_set(HOURS, "0.3", {"unit_of_measurement": "h"})
    hass.states.async_set(MINIMUM, "2.0", {"unit_of_measurement": "h"})
    await _cycle(hass, entry)
    assert _state(hass, entry, "load_state", POOL) == "starting"  # the deadline is still missing
    midnight = dt_util.start_of_local_day()
    hass.states.async_set(DEADLINE, dt_util.as_utc(midnight + timedelta(hours=17)).isoformat())
    await _cycle(hass, entry)
    assert _state(hass, entry, "load_state", POOL) == "off"
    assert coordinator.starting is False


async def test_no_window_when_every_input_has_a_state(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """A reload of the integration: the first cycle already decides."""
    _morning(freezer)
    hass.states.async_set(HOUSE, "on")
    entry = await _setup(hass, **{CONF_GLOBAL_CONDITION: HOUSE})
    assert entry.runtime_data.starting is False
    assert _state(hass, entry, "mode") == "normal"
    assert _state(hass, entry, "load_state", POOL) == "off"


async def test_a_grid_fill_hour_that_has_begun_starts_at_the_first_cycle(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """17 December: Home Assistant restarts at 13:59:58, two seconds before the hour planned from the grid."""
    await hass.config.async_set_time_zone("Europe/Madrid")
    freezer.move_to("2026-12-17 13:59:58+01:00")
    _set_prices(hass, {14: 0.05, 15: 0.06})
    hass.states.async_set(HOURS, STATE_UNAVAILABLE)
    entry = await _setup(
        hass, shadow=False,
        loads=[_load("Pool", POOL, 530, 3, **{
            CONF_HOURS_SENSOR: HOURS, CONF_MIN_HOURS: 2, CONF_DEADLINE: "17:00:00",
        })],
        **{CONF_BUY_PRICE_SENSOR: BUY, CONF_SELL_PRICE_SENSOR: SELL},
    )
    switch_on = async_mock_service(hass, "switch", "turn_on")
    states = _watch(hass, _entity(hass, f"{_sid(POOL)}_load_state"))
    assert _state(hass, entry, "load_state", POOL) == "starting"
    assert _issues(hass) == []

    # 14:00:03: the hours of the pump are back. The hour from the grid began three seconds ago.
    freezer.move_to("2026-12-17 14:00:03+01:00")
    hass.states.async_set(HOURS, "0.32", {"unit_of_measurement": "h"})
    await _cycle(hass, entry, export=0, imp=300)
    assert [call.data["entity_id"] for call in switch_on] == [POOL]
    assert _state(hass, entry, "load_reason", POOL) == "grid_fill"
    # "waiting" is the switch-on on its way: the mocked switch never reports it on.
    assert "blocked" not in states


async def test_an_input_still_unknown_after_a_minute_is_used_as_it_is(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, caplog: pytest.LogCaptureFixture
) -> None:
    _morning(freezer)
    cond = "binary_sensor.pool_allowed"
    entry = await _setup(hass, shadow=False, loads=[
        _load("Pool", POOL, 750, 1, **{CONF_CONDITION_ENTITY: cond}),
        _load("Spare", "switch.spare", 500, 2),
    ])
    hass.states.async_set("switch.spare", "off")
    switch_on = async_mock_service(hass, "switch", "turn_on")
    for _ in range(11):  # 55 s: still inside the window
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry, export=3000)
    assert _state(hass, entry, "load_state", POOL) == "starting"
    assert switch_on == []
    with caplog.at_level(logging.WARNING, logger="custom_components.solarsplit"):
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry, export=3000)
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry, export=3000)
    # As before this version: the load whose condition cannot be read is blocked, the rest goes on.
    assert _state(hass, entry, "load_state", POOL) == "blocked"
    assert _state(hass, entry, "load_reason", POOL) == "condition_unknown"
    assert [call.data["entity_id"] for call in switch_on] == ["switch.spare"]
    warnings = [record.getMessage() for record in caplog.records if "Still without a state" in record.getMessage()]
    assert warnings == [f"Still without a state 60 s after the start, used as they are: {cond}"]
    assert ENTRY_ID  # one entry: the window is per entry
