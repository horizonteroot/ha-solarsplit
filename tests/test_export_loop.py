"""Export control inside Home Assistant: every mode and actuator, the safety release, probing and the metrics."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    CLIENT_ID,
    MockConfigEntry,
    MockUser,
    async_mock_service,
)
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.solarsplit.const import (
    CONF_EXPORT_ACTUATOR,
    CONF_EXPORT_CONDITION,
    CONF_EXPORT_FREE_VALUE,
    CONF_EXPORT_LIMIT_SCRIPT,
    CONF_EXPORT_MODE,
    CONF_EXPORT_NUMBER,
    CONF_EXPORT_RELEASE_SCRIPT,
    CONF_EXPORT_SWITCH,
    CONF_EXPORT_USE_CURTAILED,
    CONF_FORECAST_ENTRIES,
    CONF_ON_DELAY,
    CONF_PV_SENSOR,
    CONF_SELL_PRICE_SENSOR,
    CONF_SOLAR_ENTITY,
    CONF_ZERO_INJECTION_ENTITY,
    DOMAIN,
    EXPORT_ACTUATOR_NUMBER_PERCENT,
    EXPORT_ACTUATOR_NUMBER_W,
    EXPORT_ACTUATOR_SCRIPTS,
    EXPORT_MODE_FOLLOW,
    EXPORT_MODE_MANAGE,
)
from custom_components.solarsplit.coordinator import (
    EXPORT_RETRY,
    EXPORT_VERIFY,
    ISSUE_EXPORT_ACTUATOR,
    ISSUE_EXPORT_ESTIMATE,
)
from custom_components.solarsplit.export_control import BACKOFF_START

from .conftest import EXPORT, IMPORT
from .test_coordinator import ENTRY_ID, POOL, _cycle, _entity, _load, _setup, _state

SELL = "sensor.injection_price"
LIMIT = "switch.export_limit"
NUMBER = "number.export_limit"
LIMITED_BY_OTHER = "input_boolean.zero_injection"
PV = "sensor.pv_power"
SUN = "binary_sensor.solar_production"
READ = "custom_components.solarsplit.coordinator.async_read_forecast"


async def _manage(hass: HomeAssistant, price: str = "-0.01", **settings: Any) -> MockConfigEntry:
    """Manage mode with a switch as the actuator, no loads and a negative sell price, outside shadow mode."""
    hass.states.async_set(SELL, price)
    hass.states.async_set(LIMIT, "off")
    return await _setup(
        hass, **{"shadow": False, "loads": []} | {
            CONF_EXPORT_MODE: EXPORT_MODE_MANAGE, CONF_SELL_PRICE_SENSOR: SELL, CONF_EXPORT_SWITCH: LIMIT,
        } | settings,
    )


async def _tick(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory, seconds: float, **grid: float
) -> None:
    freezer.tick(timedelta(seconds=seconds))
    await _cycle(hass, entry, **grid)


def _switch(hass: HomeAssistant) -> list[tuple[str, str]]:
    """Follow the calls to the limit switch, which then shows what it was told."""
    calls: list[tuple[str, str]] = []

    def handler(service: str, state: str) -> Any:
        async def handle(call: ServiceCall) -> None:
            calls.append((service, call.data["entity_id"]))
            hass.states.async_set(call.data["entity_id"], state)
        return handle

    hass.services.async_register("switch", "turn_on", handler("turn_on", "on"))
    hass.services.async_register("switch", "turn_off", handler("turn_off", "off"))
    return calls


def _export(hass: HomeAssistant, key: str, domain: str = "sensor") -> Any:
    return hass.states.get(_entity(hass, f"{ENTRY_ID}_{key}", domain))


async def _limit(hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory) -> None:
    """Export 2000 W that nothing can take for the 5 minutes it takes to limit."""
    await _cycle(hass, entry, export=2000)
    await _tick(hass, entry, freezer, 300, export=2000)


# ----------------------------------------------------------------------
# Off: as before
# ----------------------------------------------------------------------


async def test_off_without_an_entity_adds_nothing(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    await _cycle(hass, entry, export=1500)
    assert _state(hass, entry, "mode") == "normal"
    registry = er.async_get(hass)
    for key, domain in (
        ("export_limited", "binary_sensor"), ("export_reason", "sensor"), ("curtailment", "sensor"),
        ("curtailed_today", "sensor"), ("export", "select"),
    ):
        assert registry.async_get_entity_id(domain, DOMAIN, f"{ENTRY_ID}_{key}") is None, key


async def test_off_with_the_old_entity_only_pauses(hass: HomeAssistant) -> None:
    """An installation that updates: the zero-injection entity keeps pausing the loop, and now says so."""
    hass.states.async_set(LIMITED_BY_OTHER, "on")
    entry = await _setup(hass, shadow=False, **{CONF_ZERO_INJECTION_ENTITY: LIMITED_BY_OTHER})
    switched = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=3000)
    assert _state(hass, entry, "mode") == "zero_injection"
    assert _state(hass, entry, "load_reason", POOL) == "paused"
    assert switched == []
    assert _export(hass, "export_limited", "binary_sensor").state == "on"
    assert _export(hass, "export_reason").state == "follow"
    assert _export(hass, "curtailment").state == "unknown"  # nothing to estimate it with
    assert er.async_get(hass).async_get_entity_id("select", DOMAIN, f"{ENTRY_ID}_export") is None
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_EXPORT_ESTIMATE) is None

    hass.states.async_set(LIMITED_BY_OTHER, "off")
    await _cycle(hass, entry, export=3000)
    assert _state(hass, entry, "mode") == "normal"
    assert _export(hass, "export_limited", "binary_sensor").state == "off"
    assert (_export(hass, "export_reason").state, _export(hass, "curtailment").state) == ("none", "0")


# ----------------------------------------------------------------------
# Manage: when it limits and when it does not
# ----------------------------------------------------------------------


async def test_manage_limits_with_a_switch_and_releases_when_the_price_rises(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _manage(hass)
    calls = _switch(hass)
    await _cycle(hass, entry, export=2000)
    await _tick(hass, entry, freezer, 299, export=2000)
    assert calls == [] and _export(hass, "export_limited", "binary_sensor").state == "off"
    await _tick(hass, entry, freezer, 1, export=2000)
    assert calls == [("turn_on", LIMIT)]
    limited = _export(hass, "export_limited", "binary_sensor")
    assert limited.state == "on"
    assert (limited.attributes["reason"], limited.attributes["phase"]) == ("price", "limited")
    assert _export(hass, "export_reason").state == "price"
    assert _export(hass, "curtailment").state == "2000"  # what was exported when the limit was set
    assert _state(hass, entry, "mode") == "zero_injection"
    assert _export(hass, "export", "select").state == "auto"

    await _tick(hass, entry, freezer, 60, export=0)
    assert calls == [("turn_on", LIMIT)]  # only a change is written
    hass.states.async_set(SELL, "0.04")
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls[-1] == ("turn_off", LIMIT)
    assert _export(hass, "export_limited", "binary_sensor").state == "off"
    assert (_export(hass, "export_reason").state, _state(hass, entry, "mode")) == ("none", "normal")


async def test_manage_ignores_the_export_limited_entity_also_when_it_is_its_own_actuator(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """After 0.11 the old zero-injection entity can be the very switch manage mode limits with."""
    entry = await _manage(hass, **{CONF_ZERO_INJECTION_ENTITY: LIMIT})
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    assert calls == [("turn_on", LIMIT)] and hass.states.get(LIMIT).state == "on"
    await _tick(hass, entry, freezer, 60, export=0)  # the entity it would take for "limited by another" is on
    assert calls == [("turn_on", LIMIT)]
    limited = _export(hass, "export_limited", "binary_sensor")
    # Its own limit, by the price: not somebody else's, and the loop is not paused.
    assert (limited.state, limited.attributes["reason"]) == ("on", "price")
    assert _export(hass, "export_reason").state == "price"
    assert _state(hass, entry, "mode") == "zero_injection"  # "Export limited", by itself: never "paused"
    assert _export(hass, "export", "select").state == "auto"
    # It keeps deciding as without that entity: the price rises and it releases the export itself.
    hass.states.async_set(SELL, "0.04")
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls[-1] == ("turn_off", LIMIT)
    assert (_export(hass, "export_reason").state, _state(hass, entry, "mode")) == ("none", "normal")


async def test_manage_does_not_limit_at_a_price_that_is_not_below_the_threshold(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _manage(hass, price="0.0")
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    await _tick(hass, entry, freezer, 600, export=2000)
    assert calls == []


async def test_manage_fills_the_loads_first(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """While the pump can take what is exported, the export is not limited: only the real leftover is."""
    entry = await _manage(hass, loads=[_load("Pool", POOL, 750, 1, on_delay=400)])
    calls = _switch(hass)
    await _cycle(hass, entry, export=2000)
    assert _state(hass, entry, "load_reason", POOL) == "on_delay"
    await _tick(hass, entry, freezer, 300, export=2000)
    await _tick(hass, entry, freezer, 60, export=2000)
    assert calls == []
    await _tick(hass, entry, freezer, 60, export=2000)  # its delay is over: the pump goes on
    assert calls == [("turn_on", POOL)]
    await _tick(hass, entry, freezer, 60, export=1250)
    await _tick(hass, entry, freezer, 60, export=1250)  # now what is exported is leftover
    await _tick(hass, entry, freezer, 295, export=1250)
    assert calls == [("turn_on", POOL)]
    await _tick(hass, entry, freezer, 5, export=1250)
    assert calls[-1] == ("turn_on", LIMIT)
    assert _export(hass, "curtailment").state == "1250"


async def test_manage_respects_the_condition_entity(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    hass.states.async_set("input_boolean.allow_limit", "off")
    entry = await _manage(hass, **{CONF_EXPORT_CONDITION: "input_boolean.allow_limit"})
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    assert calls == []
    hass.states.async_set("input_boolean.allow_limit", "on")
    await _limit(hass, entry, freezer)
    assert calls == [("turn_on", LIMIT)]
    hass.states.async_set("input_boolean.allow_limit", "off")
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls[-1] == ("turn_off", LIMIT)


async def test_manage_never_limits_without_solar_production(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(SUN, "on")
    entry = await _manage(hass, **{CONF_SOLAR_ENTITY: SUN})
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    assert calls == [("turn_on", LIMIT)]
    hass.states.async_set(SUN, "off")
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls[-1] == ("turn_off", LIMIT)
    assert _state(hass, entry, "mode") == "no_solar"
    await _limit(hass, entry, freezer)
    assert len(calls) == 2


async def test_manage_in_shadow_mode_only_says_what_it_would_do(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _manage(hass, shadow=True)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    assert calls == []
    limited = _export(hass, "export_limited", "binary_sensor")
    assert limited.state == "off" and limited.attributes["would_limit"] is True
    assert _state(hass, entry, "mode") == "normal"


# ----------------------------------------------------------------------
# Manage: release to measure
# ----------------------------------------------------------------------


async def test_manage_releases_to_measure_and_limits_again(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _manage(hass)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    await _tick(hass, entry, freezer, 599, export=0)
    assert calls == [("turn_on", LIMIT)]
    await _tick(hass, entry, freezer, 1, export=0)  # 10 minutes limited
    assert calls[-1] == ("turn_off", LIMIT)
    limited = _export(hass, "export_limited", "binary_sensor")
    assert (limited.state, limited.attributes["phase"]) == ("off", "measuring")
    assert _state(hass, entry, "mode") == "normal"  # the real grid is shared as always
    await _tick(hass, entry, freezer, 44, export=1700)
    assert len(calls) == 2
    await _tick(hass, entry, freezer, 1, export=1700)
    assert calls[-1] == ("turn_on", LIMIT) and len(calls) == 3
    assert _export(hass, "curtailment").state == "1700"


async def test_a_window_shares_the_surplus_before_limiting_again(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Without the curtailed power as budget: the pump could not start while limited; the window
    shows the surplus and it goes on."""
    entry = await _manage(hass, loads=[_load("Pool", POOL, 750, 1)], **{CONF_EXPORT_USE_CURTAILED: False})
    calls = _switch(hass)
    hass.states.async_set(POOL, "on")  # busy elsewhere while the limit starts
    entry.runtime_data.set_managed(_load("Pool", POOL, 750, 1)["subentry_id"], False)
    await _limit(hass, entry, freezer)
    assert calls == [("turn_on", LIMIT)]
    hass.states.async_set(POOL, "off")
    entry.runtime_data.set_managed(_load("Pool", POOL, 750, 1)["subentry_id"], True)
    await _tick(hass, entry, freezer, 60, export=0)
    assert _state(hass, entry, "load_reason", POOL) == "no_budget"
    # It wants the sun: a window opens two minutes after the limit started, not ten.
    await _tick(hass, entry, freezer, 60, export=0)
    assert calls[-1] == ("turn_off", LIMIT)
    await _tick(hass, entry, freezer, 5, export=2000)
    assert calls[-1] == ("turn_on", POOL)
    await _tick(hass, entry, freezer, 45, export=1250)
    await _tick(hass, entry, freezer, 5, export=1250)
    assert calls[-1] == ("turn_on", LIMIT)
    assert hass.states.get(POOL).state == "on"
    assert _export(hass, "curtailment").state == "1250"


# ----------------------------------------------------------------------
# Manage: the curtailed power is offered to the loads (loads first, curtailment after)
# ----------------------------------------------------------------------

PUMP_W = 460  # a real pump: it needs 660 W of surplus to start, with both margins


async def _limited_with_a_pump_waiting(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, **pump: Any
) -> tuple[MockConfigEntry, list[tuple[str, str]]]:
    """A real morning: 600 W exported, not enough for the pump, so the export is limited by price.

    The inverter makes 1300 W of the 1500 W it could; under the limit it drops to the 700 W
    the house uses, the grid reads 0 W and 800 W are curtailed.
    """
    hass.states.async_set(PV, "1300", {"unit_of_measurement": "W"})
    entry = await _manage(
        hass, loads=[_load("Pool", POOL, PUMP_W, 1, **pump)],
        **{CONF_PV_SENSOR: PV, CONF_FORECAST_ENTRIES: ["forecast_1"]},
    )
    calls = _switch(hass)
    await _cycle(hass, entry, export=600)
    assert _state(hass, entry, "load_reason", POOL) == "no_budget"
    await _tick(hass, entry, freezer, 300, export=600)
    assert calls == [("turn_on", LIMIT)] and _state(hass, entry, "mode") == "zero_injection"
    hass.states.async_set(PV, "700", {"unit_of_measurement": "W"})
    return entry, calls


async def test_the_curtailed_power_switches_on_a_load_that_was_waiting(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """800 W curtailed, the grid at 0 W and the pump (460 W) waiting: it takes that sun, after its on delay."""
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=10, minutes=10))
    with patch(READ, return_value=_forecast(1500)):
        entry, calls = await _limited_with_a_pump_waiting(hass, freezer, **{CONF_ON_DELAY: 300})
        await _tick(hass, entry, freezer, 5, export=0)
        curtailment = _export(hass, "curtailment")
        assert curtailment.attributes["possible"] == 1500 and curtailment.attributes["offered"] == 250
        assert float(_state(hass, entry, "budget")) == 150  # the grid gives nothing: all of it is the offer
        assert _state(hass, entry, "load_reason", POOL) == "no_budget"
        await _tick(hass, entry, freezer, 5, export=0)
        await _tick(hass, entry, freezer, 5, export=0)  # 750 W offered: the pump fits
        assert _state(hass, entry, "load_reason", POOL) == "on_delay"
        await _tick(hass, entry, freezer, 5, export=0)
        assert _export(hass, "curtailment").attributes["offered"] == 800  # never more than the estimate
        assert float(_state(hass, entry, "budget")) == 700
        # Five minutes of sun before it is switched on, as with any surplus.
        await _tick(hass, entry, freezer, 290, export=0)
        assert calls == [("turn_on", LIMIT)] and _state(hass, entry, "load_reason", POOL) == "on_delay"
        await _tick(hass, entry, freezer, 5, export=0)
        assert calls == [("turn_on", LIMIT), ("turn_on", POOL)]
        decision = hass.states.get(_entity(hass, f"{ENTRY_ID}_last_decision"))
        assert (decision.state, decision.attributes["reason"]) == ("turn_on", "fits")

        # The inverter gives the 460 W more: the grid stays at 0 W, the estimate falls by itself
        # and the budget is the same as before. Nothing else happens: no loop.
        hass.states.async_set(PV, "1160", {"unit_of_measurement": "W"})
        for _ in range(12):
            await _tick(hass, entry, freezer, 5, export=0)
        assert calls == [("turn_on", LIMIT), ("turn_on", POOL)]
        curtailment = _export(hass, "curtailment")
        assert curtailment.attributes["offered"] == 340 and curtailment.attributes["retry_at"] is None
        assert curtailment.state == "140"  # of the 600 W measured, the pump took 460
        assert float(_state(hass, entry, "budget")) == 340 + PUMP_W - 100
        assert _state(hass, entry, "load_reason", POOL) == "fits"
        assert hass.states.get(LIMIT).state == "on"  # the rest is still curtailed


async def test_the_offer_is_withdrawn_when_the_grid_imports(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """The estimate was wrong and the pump runs on the grid: no more offer, and the engine sheds it."""
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=10, minutes=10))
    with patch(READ, return_value=_forecast(1500)):
        entry, calls = await _limited_with_a_pump_waiting(hass, freezer)
        for _ in range(4):
            await _tick(hass, entry, freezer, 5, export=0)
        assert calls == [("turn_on", LIMIT), ("turn_on", POOL)]
        await _tick(hass, entry, freezer, 10, imp=PUMP_W)
        assert calls[-1] == ("turn_on", POOL)  # not judged until the switch has settled
        await _tick(hass, entry, freezer, 25, imp=PUMP_W)
        curtailment = _export(hass, "curtailment")
        assert curtailment.attributes["offered"] == 0 and curtailment.attributes["retry_at"] is not None
        assert calls[-1] == ("turn_off", POOL)
        # Nothing is offered again until the wait ends: the pump is not switched back and forth.
        await _tick(hass, entry, freezer, BACKOFF_START - 10, export=0)
        assert calls[-1] == ("turn_off", POOL) and _export(hass, "curtailment").attributes["offered"] == 0


async def test_without_a_load_waiting_the_curtailment_stays_as_it_was(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Nothing to give the sun to: the limit, its windows to measure and what is curtailed do not change."""
    seen: dict[bool, list[Any]] = {}
    start = dt_util.start_of_local_day() + timedelta(hours=12, minutes=5)
    freezer.move_to(start)
    with patch(READ, return_value=_forecast(4000)):
        for use in (True, False):
            freezer.move_to(start)
            hass.states.async_set(PV, "3000", {"unit_of_measurement": "W"})
            entry = await _manage(
                hass, **{CONF_PV_SENSOR: PV, CONF_FORECAST_ENTRIES: ["forecast_1"], CONF_EXPORT_USE_CURTAILED: use},
            )
            calls = _switch(hass)
            await _limit(hass, entry, freezer)
            hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
            trace: list[Any] = []
            for step in range(130):  # past the first release to measure, ten minutes later
                await _tick(hass, entry, freezer, 5, export=0)
                trace.append((
                    _export(hass, "curtailment").state, _export(hass, "export_limited", "binary_sensor").state,
                    _state(hass, entry, "last_decision"), list(calls),
                ))
            seen[use] = trace
            assert ("turn_off", LIMIT) in calls  # the release to measure still comes
            assert await hass.config_entries.async_unload(entry.entry_id)
            await hass.config_entries.async_remove(entry.entry_id)
            await hass.async_block_till_done()
    assert seen[True] == seen[False]


async def test_nothing_is_offered_while_the_export_is_not_limited(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A good sell price: the export is free, and the budget is the real grid, as always."""
    _noon(freezer)
    hass.states.async_set(PV, "1500", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry = await _manage(
            hass, price="0.05", loads=[_load("Pool", POOL, PUMP_W, 1)],
            **{CONF_PV_SENSOR: PV, CONF_FORECAST_ENTRIES: ["forecast_1"]},
        )
        calls = _switch(hass)
        await _cycle(hass, entry, export=600)
        for _ in range(80):
            await _tick(hass, entry, freezer, 5, export=600)
            assert float(_state(hass, entry, "budget")) == 500
            assert _export(hass, "curtailment").attributes["offered"] == 0
        assert calls == [] and _state(hass, entry, "mode") == "normal"
        assert _state(hass, entry, "load_reason", POOL) == "no_budget"


async def test_without_an_estimate_what_was_measured_is_offered(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """No PV sensor nor forecast: the 2000 W exported when the limit was set are offered, and what
    the pump takes of them is no longer counted as curtailed."""
    entry = await _manage(hass, loads=[_load("Pool", POOL, 750, 1)])
    calls = _switch(hass)
    hass.states.async_set(POOL, "on")  # busy elsewhere while the limit starts
    entry.runtime_data.set_managed(_load("Pool", POOL, 750, 1)["subentry_id"], False)
    await _limit(hass, entry, freezer)
    assert calls == [("turn_on", LIMIT)] and _export(hass, "curtailment").state == "2000"
    hass.states.async_set(POOL, "off")
    entry.runtime_data.set_managed(_load("Pool", POOL, 750, 1)["subentry_id"], True)
    await _tick(hass, entry, freezer, 5, export=0)
    await _tick(hass, entry, freezer, 20, export=0)
    assert calls == [("turn_on", LIMIT), ("turn_on", POOL)]
    await _tick(hass, entry, freezer, 40, export=0)
    assert _export(hass, "curtailment").state == "1250"
    assert calls == [("turn_on", LIMIT), ("turn_on", POOL)]  # the limit was never released for it


# ----------------------------------------------------------------------
# Manage: manual control
# ----------------------------------------------------------------------


async def test_the_export_select_limits_and_frees_by_hand(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry = await _manage(hass, price="0.05")
    calls = _switch(hass)
    select = _entity(hass, f"{ENTRY_ID}_export", "select")
    assert hass.states.get(select).attributes["options"] == ["auto", "limited", "free"]
    await _cycle(hass, entry, export=500)

    await hass.services.async_call("select", "select_option", {"entity_id": select, "option": "limited"}, blocking=True)
    await hass.async_block_till_done()
    await _tick(hass, entry, freezer, 5, export=500)
    assert calls == [("turn_on", LIMIT)]
    assert _export(hass, "export_reason").state == "manual"

    await hass.services.async_call("select", "select_option", {"entity_id": select, "option": "free"}, blocking=True)
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls[-1] == ("turn_off", LIMIT)
    hass.states.async_set(SELL, "-0.02")
    await _limit(hass, entry, freezer)
    assert len(calls) == 2  # free whatever the price

    # The choice survives a restart.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(select).state == "free"


# ----------------------------------------------------------------------
# Manage: the other actuators
# ----------------------------------------------------------------------


async def test_manage_with_scripts(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    for script in ("script.limit_export", "script.release_export"):
        hass.states.async_set(script, "off")
    entry = await _manage(hass, **{
        CONF_EXPORT_ACTUATOR: EXPORT_ACTUATOR_SCRIPTS, CONF_EXPORT_SWITCH: None,
        CONF_EXPORT_LIMIT_SCRIPT: "script.limit_export", CONF_EXPORT_RELEASE_SCRIPT: "script.release_export",
    })
    run = async_mock_service(hass, "script", "turn_on")
    await _limit(hass, entry, freezer)
    assert [call.data["entity_id"] for call in run] == ["script.limit_export"]
    await _tick(hass, entry, freezer, 120, export=0)
    assert len(run) == 1  # run once, not every cycle
    hass.states.async_set(SELL, "0.03")
    await _tick(hass, entry, freezer, 5, export=0)
    assert [call.data["entity_id"] for call in run] == ["script.limit_export", "script.release_export"]


@pytest.mark.parametrize(("free", "released"), [(None, 8000), (5000, 5000)])
async def test_manage_with_a_number_in_w(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, free: int | None, released: int
) -> None:
    hass.states.async_set(NUMBER, "8000", {"min": 0, "max": 8000, "step": 1, "unit_of_measurement": "W"})
    entry = await _manage(hass, **{
        CONF_EXPORT_ACTUATOR: EXPORT_ACTUATOR_NUMBER_W, CONF_EXPORT_SWITCH: None, CONF_EXPORT_NUMBER: NUMBER,
        CONF_EXPORT_FREE_VALUE: free,
    })
    written = async_mock_service(hass, "number", "set_value")
    await _limit(hass, entry, freezer)
    assert [(call.data["entity_id"], call.data["value"]) for call in written] == [(NUMBER, 0)]
    hass.states.async_set(NUMBER, "0", {"min": 0, "max": 8000, "step": 1})
    await _tick(hass, entry, freezer, 120, export=0)
    assert len(written) == 1
    hass.states.async_set(SELL, "0.03")
    await _tick(hass, entry, freezer, 5, export=0)
    assert written[-1].data["value"] == released


async def test_manage_with_a_number_in_percent_holds_the_export_in_a_loop(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    attributes = {"min": 0, "max": 100, "step": 1, "unit_of_measurement": "%"}
    hass.states.async_set(NUMBER, "100", attributes)
    hass.states.async_set(PV, "5000", {"unit_of_measurement": "W"})
    entry = await _manage(hass, **{
        CONF_EXPORT_ACTUATOR: EXPORT_ACTUATOR_NUMBER_PERCENT, CONF_EXPORT_SWITCH: None, CONF_EXPORT_NUMBER: NUMBER,
        CONF_PV_SENSOR: PV,
    })
    written: list[float] = []

    async def set_value(call: ServiceCall) -> None:
        written.append(call.data["value"])
        hass.states.async_set(NUMBER, str(call.data["value"]), attributes)

    hass.services.async_register("number", "set_value", set_value)
    await _cycle(hass, entry, export=2000)
    await _tick(hass, entry, freezer, 299, export=2000)
    assert written == []  # free and never lowered: not touched
    await _tick(hass, entry, freezer, 1, export=2000)
    assert written == [90]
    limited = _export(hass, "export_limited", "binary_sensor")
    assert (limited.state, limited.attributes["limit_percent"]) == ("on", 90)
    for export, pv in ((1500, 4500), (1000, 4000), (500, 3500)):
        hass.states.async_set(PV, str(pv), {"unit_of_measurement": "W"})
        await _tick(hass, entry, freezer, 5, export=export)
    assert written == [90, 80, 70, 60]
    hass.states.async_set(PV, "3000", {"unit_of_measurement": "W"})
    await _tick(hass, entry, freezer, 5, export=40)
    assert written == [90, 80, 70, 60]  # inside the dead band
    await _tick(hass, entry, freezer, 5, export=0, imp=500)  # the house takes more: up
    assert written[-1] == 70
    hass.states.async_set(SELL, "0.03")
    await _tick(hass, entry, freezer, 5, export=0)
    assert written[-1] == 100
    assert _export(hass, "export_limited", "binary_sensor").state == "off"


# ----------------------------------------------------------------------
# Manage: the safety release
# ----------------------------------------------------------------------


async def _limited(hass: HomeAssistant, freezer: FrozenDateTimeFactory, **settings: Any) -> tuple[Any, list]:
    entry = await _manage(hass, **settings)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    assert calls == [("turn_on", LIMIT)]
    return entry, calls


async def test_released_on_unload(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, calls = await _limited(hass, freezer)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert calls[-1] == ("turn_off", LIMIT)


async def test_released_when_the_integration_is_disabled(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    from homeassistant.config_entries import ConfigEntryDisabler

    entry, calls = await _limited(hass, freezer)
    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    await hass.async_block_till_done()
    assert calls[-1] == ("turn_off", LIMIT)


async def test_released_when_home_assistant_stops(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    entry, calls = await _limited(hass, freezer)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert calls[-1] == ("turn_off", LIMIT)
    assert entry.runtime_data.export_commanded is False


async def test_released_when_the_price_stays_unknown(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, calls = await _limited(hass, freezer)
    hass.states.async_set(SELL, STATE_UNAVAILABLE)
    await _tick(hass, entry, freezer, 5, export=0)
    assert len(calls) == 1  # for less than the stale data timeout nothing changes
    await _tick(hass, entry, freezer, 20, export=0)
    assert calls[-1] == ("turn_off", LIMIT)
    assert _export(hass, "export_reason").state == "none"


async def test_released_when_the_grid_stays_unknown(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, caplog: pytest.LogCaptureFixture
) -> None:
    entry, calls = await _limited(hass, freezer)
    for sensor in (EXPORT, IMPORT):
        hass.states.async_set(sensor, STATE_UNAVAILABLE)
    freezer.tick(timedelta(seconds=5))
    await entry.runtime_data.async_refresh()
    assert len(calls) == 1
    freezer.tick(timedelta(seconds=20))
    await entry.runtime_data.async_refresh()
    assert calls[-1] == ("turn_off", LIMIT)
    assert "The export limit is released: grid_unknown" in caplog.text


async def test_released_when_the_actuator_raises(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry = await _manage(hass)
    calls: list[str] = []

    async def fail(call: ServiceCall) -> None:
        calls.append("turn_on")
        raise HomeAssistantError("no answer from the inverter")

    async def release(call: ServiceCall) -> None:
        calls.append("turn_off")

    hass.services.async_register("switch", "turn_on", fail)
    hass.services.async_register("switch", "turn_off", release)
    await _limit(hass, entry, freezer)
    assert calls == ["turn_on"]  # never limited: nothing to release
    assert _export(hass, "export_limited", "binary_sensor").state == "on"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_EXPORT_ACTUATOR)
    assert issue is not None and "no answer" in issue.translation_placeholders["error"]
    await _tick(hass, entry, freezer, 5, export=2000)
    assert _export(hass, "export_limited", "binary_sensor").state == "off"
    # Not tried again until the wait is over, and then from the start.
    await _tick(hass, entry, freezer, EXPORT_RETRY - 10, export=2000)
    assert calls == ["turn_on"]
    await _tick(hass, entry, freezer, 10, export=2000)
    await _tick(hass, entry, freezer, 300, export=2000)
    assert calls == ["turn_on", "turn_on"]


async def test_released_when_the_actuator_does_not_hold_the_limit(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, calls = await _limited(hass, freezer)
    hass.states.async_set(LIMIT, "off")  # switched off by something else
    await _tick(hass, entry, freezer, EXPORT_VERIFY - 5, export=0)
    assert len(calls) == 1
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls[-1] == ("turn_off", LIMIT)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_EXPORT_ACTUATOR) is not None
    await _tick(hass, entry, freezer, 5, export=0)
    assert _export(hass, "export_limited", "binary_sensor").state == "off"


async def test_released_when_the_actuator_is_unavailable(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry = await _manage(hass)
    calls = _switch(hass)
    hass.states.async_set(LIMIT, STATE_UNAVAILABLE)
    await _limit(hass, entry, freezer)
    assert calls == []
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_EXPORT_ACTUATOR) is not None
    # Once it works again the notice goes away.
    hass.states.async_set(LIMIT, "off")
    await _tick(hass, entry, freezer, EXPORT_RETRY, export=2000)
    await _tick(hass, entry, freezer, 300, export=2000)
    assert calls == [("turn_on", LIMIT)]
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_EXPORT_ACTUATOR) is None


async def test_a_limit_left_by_a_run_that_did_not_stop_cleanly_is_released(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    hass_storage[f"{DOMAIN}.{ENTRY_ID}"] = {
        "version": 1, "key": f"{DOMAIN}.{ENTRY_ID}",
        "data": {"saved_at": dt_util.utcnow().timestamp(), "loads": {}, "export": {"commanded": True}},
    }
    entry = await _manage(hass, price="0.05")
    calls = _switch(hass)
    hass.states.async_set(LIMIT, "on")
    await _cycle(hass, entry, export=0)
    assert calls == [("turn_off", LIMIT)]


# ----------------------------------------------------------------------
# Follow: probing
# ----------------------------------------------------------------------


def _forecast(watts: float) -> dict[float, float]:
    """A forecast of the same power for this hour and the next one."""
    hour = dt_util.now().replace(minute=0, second=0, microsecond=0)
    return {hour.timestamp(): watts, (hour + timedelta(hours=1)).timestamp(): watts}


def _noon(freezer: FrozenDateTimeFactory) -> None:
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=12, minutes=30))


async def _follow(hass: HomeAssistant, freezer: FrozenDateTimeFactory, **settings: Any) -> MockConfigEntry:
    """Follow mode at 12:30: the inverter is limited, makes 1500 W and could make 4000 W."""
    hass.states.async_set(LIMITED_BY_OTHER, "on")
    hass.states.async_set(PV, "1500", {"unit_of_measurement": "W"})
    return await _setup(
        hass, **{"shadow": False, "loads": [_load("Pool", POOL, 750, 1)]} | {
            CONF_EXPORT_MODE: EXPORT_MODE_FOLLOW, CONF_ZERO_INJECTION_ENTITY: LIMITED_BY_OTHER,
            CONF_PV_SENSOR: PV, CONF_FORECAST_ENTRIES: ["forecast_1"],
        } | settings,
    )


async def test_follow_probes_the_next_load_with_the_estimated_curtailment(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    with patch(READ, return_value=_forecast(4000)):
        entry = await _follow(hass, freezer)
        calls = _switch(hass)
        await _cycle(hass, entry, export=0)
        assert _state(hass, entry, "mode") == "zero_injection"
        assert _export(hass, "export_reason").state == "follow"
        curtailment = _export(hass, "curtailment")
        assert curtailment.state == "2500" and curtailment.attributes["possible"] == 4000
        assert calls == [] and curtailment.attributes["offered"] == 0  # the offer starts from nothing
        await _tick(hass, entry, freezer, 5, export=0)
        assert _export(hass, "curtailment").attributes["offered"] == 250
        assert _state(hass, entry, "load_reason", POOL) == "no_budget"
        await _tick(hass, entry, freezer, 15, export=0)  # 1000 W offered: the pump fits
        assert calls == [("turn_on", POOL)]
        # The inverter gives the 750 W more: no import, and the pump stays.
        hass.states.async_set(PV, "2250", {"unit_of_measurement": "W"})
        await _tick(hass, entry, freezer, 60, export=0)
        assert _export(hass, "curtailment").state == "1750"
        assert calls == [("turn_on", POOL)] and hass.states.get(POOL).state == "on"
        assert _export(hass, "curtailment").attributes["retry_at"] is None
        assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_EXPORT_ESTIMATE) is None


async def test_follow_switches_the_load_off_when_the_grid_imports_and_waits(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    with patch(READ, return_value=_forecast(4000)):
        entry = await _follow(hass, freezer)
        calls = _switch(hass)
        await _cycle(hass, entry, export=0)
        await _tick(hass, entry, freezer, 20, export=0)
        assert calls == [("turn_on", POOL)]
        # The inverter had nothing more to give: the pump runs on the grid.
        await _tick(hass, entry, freezer, 10, imp=750)
        assert calls == [("turn_on", POOL)]  # not judged until the switch has settled
        await _tick(hass, entry, freezer, 25, imp=750)
        assert calls[-1] == ("turn_off", POOL)
        curtailment = _export(hass, "curtailment").attributes
        assert curtailment["offered"] == 0
        retry = dt_util.parse_datetime(curtailment["retry_at"])
        assert retry == dt_util.utcnow() + timedelta(seconds=BACKOFF_START)
        # Nothing is offered while it waits, whatever the estimate says.
        await _tick(hass, entry, freezer, BACKOFF_START - 30, export=0)
        assert len(calls) == 2 and _state(hass, entry, "load_reason", POOL) == "no_budget"
        # Then it tries again, and the second failure waits twice as long.
        await _tick(hass, entry, freezer, 30, export=0)
        await _tick(hass, entry, freezer, 20, export=0)
        assert calls[-1] == ("turn_on", POOL) and len(calls) == 3
        await _tick(hass, entry, freezer, 35, imp=750)
        assert calls[-1] == ("turn_off", POOL)
        retry = dt_util.parse_datetime(_export(hass, "curtailment").attributes["retry_at"])
        assert retry == dt_util.utcnow() + timedelta(seconds=2 * BACKOFF_START)


async def test_follow_respects_the_minimum_on_time_when_a_probe_fails(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    with patch(READ, return_value=_forecast(4000)):
        entry = await _follow(hass, freezer, loads=[_load("Pool", POOL, 750, 1, min_on=10)])
        calls = _switch(hass)
        await _cycle(hass, entry, export=0)
        await _tick(hass, entry, freezer, 20, export=0)
        assert calls == [("turn_on", POOL)]
        await _tick(hass, entry, freezer, 60, imp=750)
        assert calls == [("turn_on", POOL)] and _state(hass, entry, "load_reason", POOL) == "min_on_time"
        await _tick(hass, entry, freezer, 540, imp=750)
        assert calls[-1] == ("turn_off", POOL)


async def test_follow_shares_as_always_when_nothing_limits(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _noon(freezer)
    with patch(READ, return_value=_forecast(4000)):
        entry = await _follow(hass, freezer)
        calls = _switch(hass)
        hass.states.async_set(LIMITED_BY_OTHER, "off")
        await _cycle(hass, entry, export=1000)
        assert _state(hass, entry, "mode") == "normal"
        assert calls == [("turn_on", POOL)]
        assert (_export(hass, "curtailment").state, _export(hass, "export_reason").state) == ("0", "none")


async def test_follow_without_a_pv_sensor_or_a_forecast_only_pauses(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    entry = await _follow(hass, freezer, **{CONF_FORECAST_ENTRIES: []})
    calls = _switch(hass)
    await _cycle(hass, entry, export=0)
    await _tick(hass, entry, freezer, 60, export=0)
    assert calls == []
    assert _state(hass, entry, "mode") == "zero_injection"
    assert _state(hass, entry, "load_reason", POOL) == "paused"
    assert _export(hass, "curtailment").state == "unknown"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_EXPORT_ESTIMATE)
    assert issue is not None and issue.severity is ir.IssueSeverity.WARNING
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_EXPORT_ESTIMATE) is None


async def test_follow_an_unknown_entity_pauses(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _noon(freezer)
    with patch(READ, return_value=_forecast(4000)):
        entry = await _follow(hass, freezer)
        hass.states.async_set(LIMITED_BY_OTHER, STATE_UNAVAILABLE)
        await _cycle(hass, entry, export=2000)
        assert _state(hass, entry, "mode") == "paused"
        assert _state(hass, entry, "load_reason", POOL) == "mode_unknown"


async def test_the_forecast_factor_is_learned_while_nothing_limits(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    with patch(READ, return_value=_forecast(4000)):
        entry = await _follow(hass, freezer, loads=[])
        hass.states.async_set(LIMITED_BY_OTHER, "off")
        hass.states.async_set(PV, "3000", {"unit_of_measurement": "W"})
        await _cycle(hass, entry, export=0)
        for _ in range(20):
            await _tick(hass, entry, freezer, 60, export=0)
        assert _export(hass, "curtailment").attributes["forecast_factor"] == 0.75
        # Limited: what it could make is the forecast corrected with it.
        hass.states.async_set(LIMITED_BY_OTHER, "on")
        hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
        await _tick(hass, entry, freezer, 60, export=0)
        curtailment = _export(hass, "curtailment")
        assert curtailment.attributes["possible"] == 3000 and curtailment.state == "2000"
        # It survives a restart.
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        await _cycle(hass, entry, export=0)
        assert _export(hass, "curtailment").attributes["forecast_factor"] == 0.75


# ----------------------------------------------------------------------
# Metrics
# ----------------------------------------------------------------------


async def test_curtailed_energy_and_its_avoidable_part(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """The pump could have taken 750 W of the 2500 W held back: that part is avoidable spill, the rest is not."""
    _noon(freezer)
    with patch(READ, return_value=_forecast(4000)):
        entry = await _follow(hass, freezer, shadow=True, loads=[_load("Pool", POOL, 750, 1, on_delay=7200)])
        await _cycle(hass, entry, export=0)
        for _ in range(30):
            await _tick(hass, entry, freezer, 60, export=0)
        assert _state(hass, entry, "load_reason", POOL) == "on_delay"
        curtailed = _export(hass, "curtailed_today")
        assert float(curtailed.state) == pytest.approx(1.25, abs=0.01)
        assert curtailed.attributes["unit_of_measurement"] == "kWh" and curtailed.attributes["average_7d"] is None
        # The first cycles offered too little for the pump to fit: not avoidable yet.
        assert float(_export(hass, "avoidable_spill_today").state) == pytest.approx(0.375, abs=0.02)
        assert _export(hass, "avoidable_spill_today").attributes["spill_total"] == 0

        refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
        client = await hass_ws_client(hass, hass.auth.async_create_access_token(refresh))
        await client.send_json_auto_id({"type": "solarsplit/day"})
        day = (await client.receive_json())["result"]
        slots = [slot for slot in day["slots"] if slot is not None]
        assert all(slot["export_limited"] for slot in slots)
        assert slots[-2]["curtailed"] == 2500 and slots[-2]["avoidable_spill"] == 750
        assert day["summary"]["curtailed"] == pytest.approx(1.25, abs=0.01)
        assert day["entities"]["export_limited"] == "binary_sensor.solarsplit_export_limited"
        assert day["entities"]["export_reason"] == "sensor.solarsplit_export_limit_reason"
        assert day["entities"]["curtailment"] == "sensor.solarsplit_estimated_curtailment"
        assert day["entities"]["curtailed_today"] == "sensor.solarsplit_curtailed_energy_today"
        assert "export" not in day["entities"]  # the select comes with an actuator


async def test_the_export_select_has_its_entity_id(hass: HomeAssistant) -> None:
    await _manage(hass)
    assert _entity(hass, f"{ENTRY_ID}_export", "select") == "select.solarsplit_export"
