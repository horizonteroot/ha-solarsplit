"""A release of the export is only an order until the inverter shows it.

The release before Home Assistant stops, the confirmation entity, the pending release
and its repeats, what is learned meanwhile, and the suspicion without that entity.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, STATE_UNAVAILABLE
from homeassistant.core import CoreState, Event, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.solarsplit.const import (
    CONF_EXPORT_ACTUATOR,
    CONF_EXPORT_CONFIRM_ENTITY,
    CONF_EXPORT_CONFIRM_FREE,
    CONF_EXPORT_CONFIRM_TIMEOUT,
    CONF_EXPORT_FREE_VALUE,
    CONF_EXPORT_LIMIT_SCRIPT,
    CONF_EXPORT_NUMBER,
    CONF_EXPORT_RELEASE_SCRIPT,
    CONF_EXPORT_SWITCH,
    CONF_FORECAST_ENTRIES,
    CONF_PV_SENSOR,
    DOMAIN,
    EXPORT_ACTUATOR_NUMBER_W,
    EXPORT_ACTUATOR_SCRIPTS,
)
from custom_components.solarsplit.coordinator import (
    ISSUE_EXPORT_CONFIRM,
    ISSUE_EXPORT_FOREIGN,
    ISSUE_EXPORT_RELEASE,
    ISSUE_EXPORT_SUSPECTED,
)
from custom_components.solarsplit.export_control import SUSPECT_GRACE, SUSPECT_TIME

from .test_coordinator import ENTRY_ID, _cycle, _heater, _setup_heater
from .test_export_loop import (
    LIMIT,
    PV,
    READ,
    SELL,
    _export,
    _forecast,
    _limit,
    _manage,
    _noon,
    _switch,
    _tick,
)

CONFIRM = "binary_sensor.inverter_export_limit"  # on: the inverter's limiter is active
HELPER = "input_boolean.export_limit"
TIMEOUT = 600  # s, the default confirmation time
WITH_ENTITY = {CONF_EXPORT_CONFIRM_ENTITY: CONFIRM, CONF_EXPORT_CONFIRM_FREE: "off"}
ON, OFF = ("turn_on", LIMIT), ("turn_off", LIMIT)


@pytest.fixture(autouse=True)
def no_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    """The pause of a pulse and the wait of the shutdown are real time: none here unless a test sets one."""
    monkeypatch.setattr("custom_components.solarsplit.coordinator.EXPORT_PULSE_GAP", 0)
    monkeypatch.setattr("custom_components.solarsplit.coordinator.EXPORT_STOP_WAIT", 0)


def _issue(hass: HomeAssistant, issue_id: str) -> Any:
    return ir.async_get(hass).async_get_issue(DOMAIN, issue_id)


def _limited_sensor(hass: HomeAssistant) -> tuple[str, str, str]:
    state = _export(hass, "export_limited", "binary_sensor")
    return state.state, state.attributes["reason"], state.attributes["phase"]


async def _confirmed_setup(hass: HomeAssistant, confirm: str = "off", **settings: Any) -> MockConfigEntry:
    hass.states.async_set(CONFIRM, confirm)
    return await _manage(hass, **(WITH_ENTITY | settings))


async def _released(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, shows: str = "on", **settings: Any
) -> tuple[MockConfigEntry, list]:
    """A limit SolarSplit set and then released because the price rose; the inverter shows `shows`."""
    entry = await _confirmed_setup(hass, **settings)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    hass.states.async_set(CONFIRM, "on")
    await _tick(hass, entry, freezer, 30, export=0)
    hass.states.async_set(SELL, "0.05")
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls == [ON, OFF]
    hass.states.async_set(CONFIRM, shows)
    return entry, calls


def _saved(hass_storage: dict[str, Any], **export: Any) -> None:
    hass_storage[f"{DOMAIN}.{ENTRY_ID}"] = {
        "version": 1, "key": f"{DOMAIN}.{ENTRY_ID}",
        "data": {"saved_at": dt_util.utcnow().timestamp(), "loads": {}, "export": export},
    }


def _pending(cause: str = "stop", ago: float = 60) -> dict[str, Any]:
    since = dt_util.utcnow().timestamp() - ago
    return {"since": since, "cause": cause, "attempts": 1, "tried": since}


# ----------------------------------------------------------------------
# 1. Released before the stop
# ----------------------------------------------------------------------


async def _writes(hass: HomeAssistant) -> list[str]:
    """What reaches the inverter, and the stop event, in the order they happen."""
    seen: list[str] = []

    async def write(call: ServiceCall) -> None:
        seen.append(call.data["value"])

    def stop(_: Event) -> None:
        seen.append("stop")

    hass.services.async_register("test", "write", write)
    hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, stop)
    return seen


def _slow(value: str) -> list[dict[str, Any]]:
    """What an indirect actuator does: it takes a moment, and then writes to the inverter."""
    return [{"delay": {"milliseconds": 150}}, {"action": "test.write", "data": {"value": value}}]


async def test_a_helper_and_its_automations_finish_before_the_stop(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("custom_components.solarsplit.coordinator.EXPORT_STOP_WAIT", 1.0)
    seen = await _writes(hass)
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"export_limit": {}}})
    assert await async_setup_component(hass, "automation", {"automation": [
        {
            "alias": f"Export limit {to}", "mode": "queued",
            "triggers": [{"trigger": "state", "entity_id": HELPER, "to": to}], "actions": _slow(value),
        }
        for to, value in (("on", "limited"), ("off", "free"))
    ]})
    await hass.async_block_till_done()
    entry = await _manage(hass, **{CONF_EXPORT_SWITCH: HELPER})
    entry.runtime_data.set_export_select("limited")
    await _cycle(hass, entry, export=0)
    await hass.async_block_till_done()
    assert hass.states.get(HELPER).state == "on" and seen == ["limited"]

    await hass.async_stop()
    assert seen == ["limited", "free", "stop"]
    assert hass.states.get(HELPER).state == "off"
    coordinator = entry.runtime_data
    assert coordinator.export_commanded is False and coordinator.export_pending.cause == "stop"


async def test_scripts_finish_before_the_stop(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("custom_components.solarsplit.coordinator.EXPORT_STOP_WAIT", 1.0)
    seen = await _writes(hass)
    assert await async_setup_component(hass, "script", {"script": {
        "limit_export": {"sequence": _slow("limited")}, "release_export": {"sequence": _slow("free")},
    }})
    await hass.async_block_till_done()
    entry = await _manage(hass, **{
        CONF_EXPORT_ACTUATOR: EXPORT_ACTUATOR_SCRIPTS, CONF_EXPORT_LIMIT_SCRIPT: "script.limit_export",
        CONF_EXPORT_RELEASE_SCRIPT: "script.release_export",
    })
    entry.runtime_data.set_export_select("limited")
    await _cycle(hass, entry, export=0)
    await hass.async_block_till_done()
    assert seen == ["limited"]

    await hass.async_stop()
    assert seen == ["limited", "free", "stop"]


async def test_a_helper_finishes_before_the_stop_when_the_entity_still_shows_the_old_free(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The limit was set moments ago and the entity lags: its "free" is the earlier state, and proves nothing."""
    monkeypatch.setattr("custom_components.solarsplit.coordinator.EXPORT_STOP_WAIT", 1.0)
    seen = await _writes(hass)
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"export_limit": {}}})
    assert await async_setup_component(hass, "automation", {"automation": [
        {
            "alias": f"Export limit {to}", "mode": "queued",
            "triggers": [{"trigger": "state", "entity_id": HELPER, "to": to}], "actions": _slow(value),
        }
        for to, value in (("on", "limited"), ("off", "free"))
    ]})
    await hass.async_block_till_done()
    entry = await _confirmed_setup(hass, **{CONF_EXPORT_SWITCH: HELPER})
    entry.runtime_data.set_export_select("limited")
    await _cycle(hass, entry, export=0)
    await hass.async_block_till_done()
    assert seen == ["limited"] and hass.states.get(CONFIRM).state == "off"

    await hass.async_stop()
    assert seen == ["limited", "free", "stop"]


async def test_scripts_finish_before_the_stop_when_the_entity_still_shows_the_old_free(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("custom_components.solarsplit.coordinator.EXPORT_STOP_WAIT", 1.0)
    seen = await _writes(hass)
    assert await async_setup_component(hass, "script", {"script": {
        "limit_export": {"sequence": _slow("limited")}, "release_export": {"sequence": _slow("free")},
    }})
    await hass.async_block_till_done()
    entry = await _confirmed_setup(hass, **{
        CONF_EXPORT_ACTUATOR: EXPORT_ACTUATOR_SCRIPTS, CONF_EXPORT_LIMIT_SCRIPT: "script.limit_export",
        CONF_EXPORT_RELEASE_SCRIPT: "script.release_export",
    })
    entry.runtime_data.set_export_select("limited")
    await _cycle(hass, entry, export=0)
    await hass.async_block_till_done()
    assert seen == ["limited"] and hass.states.get(CONFIRM).state == "off"

    await hass.async_stop()
    assert seen == ["limited", "free", "stop"]


def _count_polls(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, free_after: int | None = None) -> list[float]:
    """Stand in for the sleeps of the wait (time is frozen), and optionally show the inverter free after some."""
    polls: list[float] = []

    async def sleep(seconds: float) -> None:
        polls.append(seconds)
        if len(polls) == free_after:
            hass.states.async_set(CONFIRM, "off")

    monkeypatch.setattr("custom_components.solarsplit.coordinator.EXPORT_STOP_WAIT", 5.0)
    monkeypatch.setattr("custom_components.solarsplit.coordinator.asyncio.sleep", sleep)
    return polls


@pytest.mark.parametrize("shows", ["off", STATE_UNAVAILABLE, None])
async def test_the_stop_waits_in_full_unless_the_entity_was_seen_limited(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, monkeypatch: pytest.MonkeyPatch, shows: str | None
) -> None:
    """Already free, no state, or no confirmation entity at all: nothing tells the release has arrived."""
    entry = await _manage(hass) if shows is None else await _confirmed_setup(hass, confirm=shows)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    polls = _count_polls(hass, monkeypatch, free_after=2)
    await entry.runtime_data.async_release_before_stop()
    assert calls == [ON, OFF] and len(polls) == 20


async def test_a_stop_during_a_release_to_measure_waits_in_full_on_an_old_free(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = await _confirmed_setup(hass)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    await _tick(hass, entry, freezer, 600, export=0)
    assert calls == [ON, OFF] and _limited_sensor(hass)[2] == "measuring"
    polls = _count_polls(hass, monkeypatch)
    await entry.runtime_data.async_release_before_stop()
    # Nothing more is written (it was released to measure moments ago), and the whole wait is kept.
    assert calls == [ON, OFF] and len(polls) == 20
    assert entry.runtime_data.export_pending.cause == "stop"


async def test_a_stop_during_a_release_to_measure_ends_the_wait_once_limited_turns_free(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = await _confirmed_setup(hass)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    hass.states.async_set(CONFIRM, "on")
    await _tick(hass, entry, freezer, 600, export=0)
    polls = _count_polls(hass, monkeypatch, free_after=3)
    await entry.runtime_data.async_release_before_stop()
    assert calls == [ON, OFF] and len(polls) == 3


async def test_the_wait_of_the_stop_ends_once_the_inverter_shows_it(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("custom_components.solarsplit.coordinator.EXPORT_STOP_WAIT", 600)
    entry = await _confirmed_setup(hass)
    calls = _switch(hass)
    entry.runtime_data.set_export_select("limited")
    await _cycle(hass, entry, export=0)
    hass.states.async_set(CONFIRM, "on")
    stop = hass.async_create_task(entry.runtime_data.async_release_before_stop())
    await asyncio.sleep(0.6)
    assert calls == [ON, OFF] and not stop.done()
    hass.states.async_set(CONFIRM, "off")
    await asyncio.wait_for(stop, 5)


async def test_no_cycle_limits_again_once_the_stop_has_started(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _manage(hass)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    coordinator = entry.runtime_data
    await coordinator.async_release_before_stop()
    assert calls == [ON, OFF] and coordinator.stopping
    coordinator.set_export_select("limited")
    for _ in range(3):
        await _tick(hass, entry, freezer, 300, export=2000)
    assert calls == [ON, OFF]
    # The stop event finds it done: nothing is written twice.
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert calls == [ON, OFF]


async def test_the_shutdown_job_is_removed_with_the_entry(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    before = len(hass._shutdown_jobs)
    entry = await _manage(hass)
    assert len(hass._shutdown_jobs) == before + 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert len(hass._shutdown_jobs) == before


# ----------------------------------------------------------------------
# 2. The confirmation entity: free, limited or unknown
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("free_state", "states"),
    [("off", {"off": "free", "on": "limited"}), ("on", {"on": "free", "off": "limited"})],
)
async def test_the_three_readings_of_the_confirmation_entity(
    hass: HomeAssistant, free_state: str, states: dict[str, str]
) -> None:
    entry = await _confirmed_setup(hass, price="0.05", **{CONF_EXPORT_CONFIRM_FREE: free_state})
    for state, reading in (*states.items(), (STATE_UNAVAILABLE, "unknown"), ("unknown", "unknown")):
        hass.states.async_set(CONFIRM, state)
        await _cycle(hass, entry)
        assert _export(hass, "export_limited", "binary_sensor").attributes["confirmation"] == reading, state
    hass.states.async_remove(CONFIRM)
    await _cycle(hass, entry)
    assert _export(hass, "export_limited", "binary_sensor").attributes["confirmation"] == "unknown"


async def test_without_a_confirmation_entity_nothing_is_pending(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _manage(hass)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    hass.states.async_set(SELL, "0.05")
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls == [ON, OFF]
    assert entry.runtime_data.export_pending is None
    assert _limited_sensor(hass) == ("off", "none", "free")
    assert _export(hass, "export_limited", "binary_sensor").attributes["confirmation"] is None
    await _tick(hass, entry, freezer, TIMEOUT * 3, export=0)
    assert calls == [ON, OFF]


# ----------------------------------------------------------------------
# 3. A release pending confirmation
# ----------------------------------------------------------------------


async def test_a_release_that_is_lost_is_repeated_until_the_inverter_shows_it(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, calls = await _released(hass, freezer)
    coordinator = entry.runtime_data
    await _tick(hass, entry, freezer, 5, export=0)
    # Never shown as free while the inverter says limited.
    assert _limited_sensor(hass) == ("on", "releasing", "releasing")
    assert _export(hass, "export_reason").state == "releasing"
    assert coordinator.export_pending.cause == "decision" and coordinator.export_pending.attempts == 1
    assert coordinator.export_commanded is False  # apart from what SolarSplit ordered
    await _tick(hass, entry, freezer, TIMEOUT - 20, export=0)
    assert calls == [ON, OFF] and _issue(hass, ISSUE_EXPORT_RELEASE) is None

    # The time is up: ordered again, as a pulse (the switch is already off), and reported.
    await _tick(hass, entry, freezer, 20, export=0)
    assert calls == [ON, OFF, ON, OFF]
    assert coordinator.export_pending.attempts == 2
    assert _issue(hass, ISSUE_EXPORT_RELEASE).translation_placeholders["entity"] == CONFIRM
    assert hass.states.get(LIMIT).state == "off" and coordinator.export_commanded is False

    # The next one waits twice as long.
    await _tick(hass, entry, freezer, TIMEOUT * 2 - 10, export=0)
    assert len(calls) == 4
    await _tick(hass, entry, freezer, 10, export=0)
    assert calls[4:] == [ON, OFF] and coordinator.export_pending.attempts == 3

    hass.states.async_set(CONFIRM, "off")
    await _tick(hass, entry, freezer, 5, export=0)
    assert coordinator.export_pending is None and _issue(hass, ISSUE_EXPORT_RELEASE) is None
    assert _limited_sensor(hass) == ("off", "none", "free")
    await _tick(hass, entry, freezer, 3600, export=0)
    assert len(calls) == 6


async def test_the_waits_between_repeats_grow_up_to_an_hour(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, calls = await _released(hass, freezer)
    waits = []
    for _ in range(5):
        before, waited = len(calls), 0
        while len(calls) == before:
            await _tick(hass, entry, freezer, 300, export=0)
            waited += 300
        waits.append(waited)
    assert waits == [600, 1200, 2400, 3600, 3600]


async def test_a_confirmation_that_comes_late_but_in_time_repeats_and_reports_nothing(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, calls = await _released(hass, freezer)
    await _tick(hass, entry, freezer, 240, export=0)
    assert _limited_sensor(hass)[2] == "releasing"
    hass.states.async_set(CONFIRM, "off")
    await _tick(hass, entry, freezer, 5, export=0)
    assert entry.runtime_data.export_pending is None
    assert _limited_sensor(hass) == ("off", "none", "free")
    await _tick(hass, entry, freezer, TIMEOUT * 2, export=0)
    assert calls == [ON, OFF]
    assert _issue(hass, ISSUE_EXPORT_RELEASE) is None and _issue(hass, ISSUE_EXPORT_CONFIRM) is None


async def test_the_confirmation_time_is_a_setting(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, calls = await _released(hass, freezer, **{CONF_EXPORT_CONFIRM_TIMEOUT: 2})
    await _tick(hass, entry, freezer, 110, export=0)
    assert len(calls) == 2
    await _tick(hass, entry, freezer, 10, export=0)
    assert len(calls) == 4


async def test_an_entity_without_a_state_is_reported_and_never_repeated_blind(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, calls = await _released(hass, freezer, shows=STATE_UNAVAILABLE)
    await _tick(hass, entry, freezer, 5, export=0)
    assert _limited_sensor(hass) == ("off", "none", "free")  # nothing says it is limited
    await _tick(hass, entry, freezer, TIMEOUT - 20, export=0)
    assert _issue(hass, ISSUE_EXPORT_CONFIRM) is None
    await _tick(hass, entry, freezer, 20, export=0)
    assert _issue(hass, ISSUE_EXPORT_CONFIRM) is not None
    await _tick(hass, entry, freezer, TIMEOUT * 8, export=0)
    assert calls == [ON, OFF] and entry.runtime_data.export_pending.attempts == 1
    hass.states.async_set(CONFIRM, "off")
    await _tick(hass, entry, freezer, 5, export=0)
    assert entry.runtime_data.export_pending is None and _issue(hass, ISSUE_EXPORT_CONFIRM) is None


async def test_a_repeat_really_triggers_the_automation_of_a_helper_that_is_off(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    seen = await _writes(hass)
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"export_limit": {}}})
    assert await async_setup_component(hass, "automation", {"automation": [
        {
            "alias": f"Export limit {to}", "mode": "queued",
            "triggers": [{"trigger": "state", "entity_id": HELPER, "to": to}],
            "actions": [{"action": "test.write", "data": {"value": value}}],
        }
        for to, value in (("on", "limited"), ("off", "free"))
    ]})
    entry = await _confirmed_setup(hass, **{CONF_EXPORT_SWITCH: HELPER})
    await _limit(hass, entry, freezer)
    hass.states.async_set(CONFIRM, "on")
    hass.states.async_set(SELL, "0.05")
    await _tick(hass, entry, freezer, 5, export=0)
    assert seen == ["limited", "free"] and hass.states.get(HELPER).state == "off"
    # That write never reached the inverter. Switching off a helper that is off would trigger nothing.
    await _tick(hass, entry, freezer, TIMEOUT, export=0)
    await hass.async_block_till_done()
    assert seen == ["limited", "free", "limited", "free"]
    assert hass.states.get(HELPER).state == "off"


async def test_an_input_number_that_already_holds_the_free_value_gets_a_pulse(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    number = "input_number.export_limit"
    hass.states.async_set(number, "8000", {"min": 0, "max": 8000, "step": 100})
    entry = await _confirmed_setup(
        hass, **{CONF_EXPORT_ACTUATOR: EXPORT_ACTUATOR_NUMBER_W, CONF_EXPORT_NUMBER: number}
    )
    written: list[float] = []

    async def set_value(call: ServiceCall) -> None:
        written.append(call.data["value"])
        hass.states.async_set(number, str(call.data["value"]), {"min": 0, "max": 8000, "step": 100})

    hass.services.async_register("input_number", "set_value", set_value)
    await _limit(hass, entry, freezer)
    hass.states.async_set(CONFIRM, "on")
    hass.states.async_set(SELL, "0.05")
    await _tick(hass, entry, freezer, 5, export=0)
    assert written == [0, 8000]
    await _tick(hass, entry, freezer, TIMEOUT, export=0)
    assert written == [0, 8000, 0, 8000]


async def test_a_number_entity_and_a_script_are_simply_told_again(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    number = "number.export_limit"
    hass.states.async_set(number, "8000", {"min": 0, "max": 8000, "step": 100})
    entry = await _confirmed_setup(hass, **{
        CONF_EXPORT_ACTUATOR: EXPORT_ACTUATOR_NUMBER_W, CONF_EXPORT_NUMBER: number, CONF_EXPORT_FREE_VALUE: 8000,
    })
    written: list[float] = []

    async def set_value(call: ServiceCall) -> None:
        written.append(call.data["value"])
        hass.states.async_set(number, str(call.data["value"]), {"min": 0, "max": 8000, "step": 100})

    hass.services.async_register("number", "set_value", set_value)
    await _limit(hass, entry, freezer)
    hass.states.async_set(CONFIRM, "on")
    hass.states.async_set(SELL, "0.05")
    await _tick(hass, entry, freezer, 5, export=0)
    await _tick(hass, entry, freezer, TIMEOUT, export=0)
    assert written == [0, 8000, 8000]


async def test_a_pulse_cut_by_an_error_does_not_leave_the_limit_set(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, calls = await _released(hass, freezer)
    failures = [HomeAssistantError("no answer")]

    async def turn_off(call: ServiceCall) -> None:
        calls.append(OFF)
        if failures:
            raise failures.pop()
        hass.states.async_set(LIMIT, "off")

    hass.services.async_register("switch", "turn_off", turn_off)
    await _tick(hass, entry, freezer, TIMEOUT, export=0)
    # The second half of the pulse failed: the release is still owed, and given in the same cycle.
    assert calls == [ON, OFF, ON, OFF, OFF]
    assert hass.states.get(LIMIT).state == "off" and entry.runtime_data.export_commanded is False


async def test_a_pulse_cut_half_way_is_released_and_saved_as_owed(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry, calls = await _released(hass, freezer)
    monkeypatch.setattr("custom_components.solarsplit.coordinator.EXPORT_PULSE_GAP", 600)
    coordinator = entry.runtime_data
    pulse = hass.async_create_task(coordinator._async_export_repeat(dt_util.utcnow().timestamp()))
    while len(calls) < 3:
        await asyncio.sleep(0)
    # Half way: limited again, and the memory already says the limit is SolarSplit's to release.
    assert calls[-1] == ON and coordinator.export_commanded is True
    assert hass_storage[f"{DOMAIN}.{ENTRY_ID}"]["data"]["export"]["commanded"] is True
    # A reload does not wait for the pulse: it releases.
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert calls[-1] == OFF and hass.states.get(LIMIT).state == "off"
    pulse.cancel()
    await asyncio.gather(pulse, return_exceptions=True)
    assert calls[-1] == OFF and hass.states.get(LIMIT).state == "off"


async def test_a_new_limit_cancels_a_pending_release(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry, calls = await _released(hass, freezer)
    await _tick(hass, entry, freezer, TIMEOUT, export=0)
    assert _issue(hass, ISSUE_EXPORT_RELEASE) is not None and len(calls) == 4
    entry.runtime_data.set_export_select("limited")
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls[-1] == ON and entry.runtime_data.export_pending is None
    assert _issue(hass, ISSUE_EXPORT_RELEASE) is None
    assert _limited_sensor(hass) == ("on", "manual", "limited")
    await _tick(hass, entry, freezer, 120, export=0)
    assert len(calls) == 5 and entry.runtime_data.export_pending is None


async def test_a_release_to_measure_is_not_pending(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    entry = await _confirmed_setup(hass)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    hass.states.async_set(CONFIRM, "on")
    await _tick(hass, entry, freezer, 600, export=0)
    assert calls == [ON, OFF] and _limited_sensor(hass) == ("off", "price", "measuring")
    assert entry.runtime_data.export_pending is None
    await _tick(hass, entry, freezer, 45, export=2000)  # the inverter has not even shown it
    assert calls == [ON, OFF, ON] and entry.runtime_data.export_pending is None
    assert _issue(hass, ISSUE_EXPORT_FOREIGN) is None


async def test_a_limit_that_ends_during_a_release_to_measure_is_pending(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _confirmed_setup(hass)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    hass.states.async_set(CONFIRM, "on")
    await _tick(hass, entry, freezer, 600, export=0)
    hass.states.async_set(SELL, "0.05")
    await _tick(hass, entry, freezer, 10, export=0)
    assert calls == [ON, OFF] and entry.runtime_data.export_pending is not None
    await _tick(hass, entry, freezer, 5, export=0)
    assert _limited_sensor(hass)[2] == "releasing"
    await _tick(hass, entry, freezer, TIMEOUT, export=0)
    assert calls == [ON, OFF, ON, OFF]


async def test_a_limit_of_somebody_else_is_shown_and_reported_but_never_written(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _confirmed_setup(hass, confirm="on", price="0.05")
    calls = _switch(hass)
    await _cycle(hass, entry, export=0)
    assert _limited_sensor(hass) == ("on", "follow", "limited")
    assert entry.runtime_data.export_pending is None
    await _tick(hass, entry, freezer, TIMEOUT - 10, export=0)
    assert _issue(hass, ISSUE_EXPORT_FOREIGN) is None
    await _tick(hass, entry, freezer, 10, export=0)
    assert _issue(hass, ISSUE_EXPORT_FOREIGN).translation_placeholders["entity"] == CONFIRM
    await _tick(hass, entry, freezer, TIMEOUT * 6, export=0)
    assert calls == []
    hass.states.async_set(CONFIRM, "off")
    await _tick(hass, entry, freezer, 5, export=0)
    assert _limited_sensor(hass) == ("off", "none", "free") and _issue(hass, ISSUE_EXPORT_FOREIGN) is None
    assert calls == []


async def test_an_entity_that_lags_does_not_confirm_a_release_it_has_not_seen(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Limited and released before the entity showed the limit: its "free" was the old state."""
    entry = await _confirmed_setup(hass)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    hass.states.async_set(SELL, "0.05")
    await _tick(hass, entry, freezer, 5, export=0)
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls == [ON, OFF] and entry.runtime_data.export_pending is None
    hass.states.async_set(CONFIRM, "on")  # now it shows the limit, and the release never arrived
    await _tick(hass, entry, freezer, 60, export=0)
    await _tick(hass, entry, freezer, 5, export=0)
    assert entry.runtime_data.export_pending is not None and _limited_sensor(hass)[2] == "releasing"
    await _tick(hass, entry, freezer, TIMEOUT, export=0)
    assert calls == [ON, OFF, ON, OFF]


async def test_a_stop_with_the_limit_set_leaves_the_release_pending_in_the_memory(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    entry = await _confirmed_setup(hass)
    calls = _switch(hass)
    await _limit(hass, entry, freezer)
    hass.states.async_set(CONFIRM, "on")
    await entry.runtime_data.async_release_before_stop()
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=1))
    await hass.async_block_till_done()
    assert calls == [ON, OFF]
    saved = entry.runtime_data._memory_data()["export"]
    assert saved["commanded"] is False
    assert (saved["pending"]["cause"], saved["pending"]["attempts"]) == ("stop", 1)
    assert entry.runtime_data.diagnostics()["export"]["pending"]["cause"] == "stop"


async def _started_with(
    hass: HomeAssistant, hass_storage: dict[str, Any], confirm: str | None, **export: Any
) -> tuple[MockConfigEntry, list]:
    """A start with what the previous run saved; Home Assistant has not finished starting."""
    _saved(hass_storage, **export)
    hass.set_state(CoreState.starting)
    if confirm is None:
        entry = await _manage(hass, price="0.05")
    else:
        entry = await _confirmed_setup(hass, confirm=confirm, price="0.05")
    return entry, _switch(hass)


async def test_a_start_with_the_inverter_still_limited_repeats_the_release_of_the_stop(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    entry, calls = await _started_with(hass, hass_storage, "on", commanded=False, pending=_pending())
    # Not before Home Assistant has started: the automations behind the actuator are not loaded yet.
    await _tick(hass, entry, freezer, 30, export=0)
    assert calls == []
    hass.set_state(CoreState.running)
    # Nor while the actuator is not available.
    hass.states.async_set(LIMIT, STATE_UNAVAILABLE)
    await _tick(hass, entry, freezer, 30, export=0)
    assert calls == []
    hass.states.async_set(LIMIT, "off")
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls == [ON, OFF]  # at once, without waiting for the confirmation time
    assert _limited_sensor(hass) == ("on", "releasing", "releasing")
    assert _issue(hass, ISSUE_EXPORT_RELEASE) is None
    hass.states.async_set(CONFIRM, "off")
    await _tick(hass, entry, freezer, 5, export=0)
    assert entry.runtime_data.export_pending is None and len(calls) == 2


async def test_a_start_with_the_inverter_free_closes_the_release_of_the_stop(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    entry, calls = await _started_with(hass, hass_storage, "off", commanded=False, pending=_pending())
    hass.set_state(CoreState.running)
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls == [] and entry.runtime_data.export_pending is None


async def test_a_start_with_the_entity_unknown_waits_the_confirmation_time(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    entry, calls = await _started_with(
        hass, hass_storage, STATE_UNAVAILABLE, commanded=False, pending=_pending(ago=7200)
    )
    hass.set_state(CoreState.running)
    await _tick(hass, entry, freezer, 5, export=0)
    await _tick(hass, entry, freezer, TIMEOUT - 30, export=0)
    assert calls == [] and _issue(hass, ISSUE_EXPORT_CONFIRM) is None
    # It gets its state within the time, and it says limited: repeated then.
    hass.states.async_set(CONFIRM, "on")
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls == [ON, OFF]


async def test_a_start_with_the_entity_unknown_for_the_whole_time_only_reports(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    entry, calls = await _started_with(hass, hass_storage, STATE_UNAVAILABLE, commanded=False, pending=_pending())
    hass.set_state(CoreState.running)
    await _tick(hass, entry, freezer, 5, export=0)
    await _tick(hass, entry, freezer, TIMEOUT, export=0)
    assert calls == [] and _issue(hass, ISSUE_EXPORT_CONFIRM) is not None


async def test_without_an_entity_the_release_of_the_stop_is_repeated_once_and_closed(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    entry, calls = await _started_with(hass, hass_storage, None, commanded=False, pending=_pending())
    await _tick(hass, entry, freezer, 30, export=0)
    assert calls == []
    hass.set_state(CoreState.running)
    await _tick(hass, entry, freezer, 5, export=0)
    assert calls == [ON, OFF] and entry.runtime_data.export_pending is None
    await _tick(hass, entry, freezer, 3600, export=0)
    assert calls == [ON, OFF]


async def test_a_memory_of_0_14_loads_with_nothing_pending(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _saved(
        hass_storage, select="free", commanded=False, factor={"2026-06-01": [900.0, 1000.0]}, factor_aligned=True
    )
    entry = await _confirmed_setup(hass)
    coordinator = entry.runtime_data
    assert coordinator.export_pending is None and coordinator.export_select == "free"
    assert coordinator.forecast_factor.days == {"2026-06-01": [900.0, 1000.0]}
    calls = _switch(hass)
    await _cycle(hass, entry, export=0)
    assert calls == [] and _limited_sensor(hass) == ("off", "none", "free")
    for broken in ("nonsense", {"cause": "stop"}, {"since": "never"}):
        _saved(hass_storage, commanded=False, pending=broken)
        assert await hass.config_entries.async_reload(entry.entry_id)
        assert entry.runtime_data.export_pending is None


async def test_a_pending_release_survives_a_reload_with_its_notice(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, _ = await _released(hass, freezer)
    await _tick(hass, entry, freezer, TIMEOUT, export=0)
    assert _issue(hass, ISSUE_EXPORT_RELEASE) is not None
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    pending = entry.runtime_data.export_pending
    assert (pending.attempts, pending.cause, pending.reported) == (2, "decision", True)
    await _cycle(hass, entry, export=0)
    assert _issue(hass, ISSUE_EXPORT_RELEASE) is not None and _limited_sensor(hass)[2] == "releasing"


# ----------------------------------------------------------------------
# 4. Nothing is learned from a production that may be held back
# ----------------------------------------------------------------------

SOLAR = {CONF_PV_SENSOR: PV, CONF_FORECAST_ENTRIES: ["forecast_1"]}


def _learned(entry: MockConfigEntry) -> float:
    """Wh of forecast the factor has been learned over."""
    return sum(sums[1] for sums in entry.runtime_data.forecast_factor.days.values())


async def _learns(hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory, **grid: float) -> bool:
    before = _learned(entry)
    await _tick(hass, entry, freezer, 30, **grid)
    return _learned(entry) > before


async def test_the_factor_learns_with_the_export_free(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "3000", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry = await _confirmed_setup(hass, price="0.05", **SOLAR)
        await _cycle(hass, entry, export=500)
        assert await _learns(hass, entry, freezer, export=500)


async def test_the_factor_does_not_learn_in_a_release_to_measure(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "3000", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry = await _manage(hass, **SOLAR)
        _switch(hass)
        await _limit(hass, entry, freezer)
        assert not await _learns(hass, entry, freezer, export=0)  # limited
        await _tick(hass, entry, freezer, 600, export=0)
        assert _limited_sensor(hass)[2] == "measuring"
        assert not await _learns(hass, entry, freezer, export=2000)
        assert _limited_sensor(hass)[2] == "measuring"


async def test_the_factor_does_not_learn_while_a_release_is_pending(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry, _ = await _released(hass, freezer, **SOLAR)
        await _tick(hass, entry, freezer, 5, export=0)
        assert _limited_sensor(hass)[2] == "releasing"
        assert not await _learns(hass, entry, freezer, export=0)
        hass.states.async_set(CONFIRM, "off")
        assert await _learns(hass, entry, freezer, export=0)


@pytest.mark.parametrize("shows", ["on", STATE_UNAVAILABLE])
async def test_the_factor_only_learns_while_the_entity_says_free(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, shows: str
) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "3000", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry = await _confirmed_setup(hass, confirm=shows, price="0.05", **SOLAR)
        await _cycle(hass, entry, export=500)
        assert not await _learns(hass, entry, freezer, export=500)
        hass.states.async_set(CONFIRM, "off")
        assert await _learns(hass, entry, freezer, export=500)


async def test_the_factor_does_not_learn_while_a_limit_is_suspected(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry = await _manage(hass, price="0.05", **SOLAR)
        await _cycle(hass, entry, export=0)
        assert not await _learns(hass, entry, freezer, export=0)  # from the first cycle of the pattern
        # The same production with the grid moving is only a cloudy sky: learned.
        await _tick(hass, entry, freezer, 30, imp=700)
        await _tick(hass, entry, freezer, SUSPECT_GRACE, imp=700)
        assert await _learns(hass, entry, freezer, imp=700)


async def test_the_days_already_learned_are_kept(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _saved(hass_storage, commanded=False, factor={"2026-06-01": [900.0, 1000.0]}, factor_aligned=True)
    entry = await _manage(hass)
    assert entry.runtime_data.forecast_factor.days == {"2026-06-01": [900.0, 1000.0]}


# ----------------------------------------------------------------------
# 5. A limit suspected without a confirmation entity
# ----------------------------------------------------------------------


async def _pinned(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory, seconds: float, **grid: float
) -> None:
    for _ in range(int(seconds // 300)):
        await _tick(hass, entry, freezer, 300, **grid)


async def test_the_grid_pinned_at_zero_with_little_production_is_suspected(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry = await _manage(hass, price="0.05", **SOLAR)
        calls = _switch(hass)
        await _cycle(hass, entry, imp=40)
        await _pinned(hass, entry, freezer, SUSPECT_TIME - 300, imp=40)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is None
        await _tick(hass, entry, freezer, 300, export=60)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is not None
        assert _export(hass, "export_limited", "binary_sensor").attributes["limit_suspected"] is True
        # It only reports: free for SolarSplit, and nothing is written.
        assert _limited_sensor(hass) == ("off", "none", "free") and calls == []
        # It goes away by itself once the inverter produces what it can.
        hass.states.async_set(PV, "3800", {"unit_of_measurement": "W"})
        await _tick(hass, entry, freezer, 60, export=2500)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is not None  # a moment is not the end
        await _tick(hass, entry, freezer, SUSPECT_GRACE, export=2500)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is None and calls == []


async def test_a_cloudy_day_that_imports_is_not_suspected(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "600", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry = await _manage(hass, price="0.05", **SOLAR)
        await _cycle(hass, entry, imp=900)
        await _pinned(hass, entry, freezer, SUSPECT_TIME * 2, imp=900)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is None


async def test_a_regulable_load_that_takes_the_surplus_is_not_suspected(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A diverter leaves the grid at 0 W too, with all the sun there is."""
    _noon(freezer)
    hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
    hass.states.async_set(SELL, "0.05")
    hass.states.async_set(LIMIT, "off")
    with patch(READ, return_value=_forecast(4000)):
        entry, _ = await _setup_heater(hass, power=700, loads=[_heater(1)], **{
            "export_mode": "manage", "sell_price_sensor": SELL, CONF_EXPORT_SWITCH: LIMIT, **SOLAR,
        })
        await _cycle(hass, entry)
        await _pinned(hass, entry, freezer, SUSPECT_TIME * 2)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is None


async def test_a_regulable_load_that_takes_nothing_does_not_hide_a_limit(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
    hass.states.async_set(SELL, "0.05")
    hass.states.async_set(LIMIT, "off")
    with patch(READ, return_value=_forecast(4000)):
        entry, _ = await _setup_heater(hass, power=0, loads=[_heater(1)], **{
            "export_mode": "manage", "sell_price_sensor": SELL, CONF_EXPORT_SWITCH: LIMIT, **SOLAR,
        })
        await _cycle(hass, entry)
        await _pinned(hass, entry, freezer, SUSPECT_TIME)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is not None
        # Its power cannot be read: whether it takes the surplus cannot be known.
        absorbing = entry.runtime_data._absorbing
        relay = SimpleNamespace(regulator=None, feed=None, actual_w=900.0)
        unread = SimpleNamespace(regulator=object(), feed=None, actual_w=None)
        taking = SimpleNamespace(regulator=None, feed=object(), actual_w=400.0)
        assert absorbing([relay]) is False and absorbing([relay, unread]) is None
        assert absorbing([unread, taking]) is True


async def test_a_short_dip_is_not_suspected(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry = await _manage(hass, price="0.05", **SOLAR)
        await _cycle(hass, entry)
        await _pinned(hass, entry, freezer, SUSPECT_TIME - 600)
        hass.states.async_set(PV, "3500", {"unit_of_measurement": "W"})
        await _pinned(hass, entry, freezer, 600, export=2000)
        hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
        await _pinned(hass, entry, freezer, SUSPECT_TIME - 600)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is None


async def test_without_a_forecast_or_a_pv_sensor_nothing_is_suspected(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
    entry = await _manage(hass, price="0.05", **{CONF_PV_SENSOR: PV})  # no forecast
    await _cycle(hass, entry)
    await _pinned(hass, entry, freezer, SUSPECT_TIME * 2)
    assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is None
    with patch(READ, return_value=_forecast(4000)):
        assert await hass.config_entries.async_unload(entry.entry_id)
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_PV_SENSOR: None, CONF_FORECAST_ENTRIES: ["forecast_1"]}
        )
        assert await hass.config_entries.async_setup(entry.entry_id)
        await _cycle(hass, entry)
        await _pinned(hass, entry, freezer, SUSPECT_TIME * 2)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is None


async def test_with_a_confirmation_entity_nothing_is_suspected(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _noon(freezer)
    hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
    with patch(READ, return_value=_forecast(4000)):
        entry = await _confirmed_setup(hass, price="0.05", **SOLAR)
        await _cycle(hass, entry)
        await _pinned(hass, entry, freezer, SUSPECT_TIME * 2)
        assert _issue(hass, ISSUE_EXPORT_SUSPECTED) is None
