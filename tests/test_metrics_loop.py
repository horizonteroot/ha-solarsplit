"""The metrics inside Home Assistant: the sensors, the saved day, the websocket command, and a loop they never break."""

from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    CLIENT_ID,
    MockConfigEntry,
    MockUser,
    async_mock_service,
)
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.solarsplit.const import (
    CONF_BUY_PRICE_SENSOR,
    CONF_DEADLINE,
    CONF_DEADLINE_ENTITY,
    CONF_HOURS_SENSOR,
    CONF_HVAC_MODE,
    CONF_MAINTENANCE_ENTITY,
    CONF_MIN_ENTITY,
    CONF_MIN_HOURS,
    CONF_ON_DEMAND,
    CONF_PV_SENSOR,
    CONF_SCORE_OBJECTIVES_WEIGHT,
    CONF_SCORE_USE_WEIGHT,
    CONF_SELL_PRICE_SENSOR,
    CONF_SOLAR_ENTITY,
    CONF_URGENCY_ENTITY,
    DOMAIN,
)
from custom_components.solarsplit.diagnostics import async_get_config_entry_diagnostics
from custom_components.solarsplit.metrics import Metrics
from custom_components.solarsplit.settings import get_settings

from .conftest import EXPORT, IMPORT
from .test_config_flow import _export_step, _submit
from .test_coordinator import (
    AC,
    ENTRY_ID,
    HEATER_POWER,
    POOL,
    _cycle,
    _entity,
    _heater,
    _load,
    _morning,
    _setup,
    _setup_heater,
    _sid,
)

BUY = "sensor.pvpc"
SELL = "sensor.esios_injection_price"
PV = "sensor.pv_power"
SUN = "binary_sensor.solar_production"
MAINTENANCE = "input_boolean.maintenance"
RISK = "binary_sensor.tankwise_plan_at_risk"
STORE = f"{DOMAIN}.{ENTRY_ID}.metrics"


async def _run(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory, minutes: int,
    export: float = 0, imp: float = 0,
) -> None:
    """One cycle per minute for `minutes`."""
    for _ in range(minutes):
        freezer.tick(timedelta(seconds=60))
        await _cycle(hass, entry, export=export, imp=imp)


def _sensor(hass: HomeAssistant, key: str) -> Any:
    return hass.states.get(_entity(hass, f"{ENTRY_ID}_{key}"))


def _value(hass: HomeAssistant, key: str) -> float:
    return float(_sensor(hass, key).state)


def _state_of(hass: HomeAssistant, key: str, entity: str = POOL) -> str:
    return hass.states.get(_entity(hass, f"{_sid(entity)}_{key}")).state


async def _held_heater(hass: HomeAssistant, **settings: Any) -> MockConfigEntry:
    """A water heater drawing the 800 W of a limit SolarSplit has not raised yet: 800 W of room."""
    entry, _ = await _setup_heater(hass, power=800, limit=800, loads=[_heater(1)], **settings)
    return entry


async def test_energy_and_solar_use_sensors(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _morning(freezer)
    hass.states.async_set(PV, "2000", {"unit_of_measurement": "W"})
    entry = await _held_heater(hass, **{CONF_PV_SENSOR: PV})
    assert _sensor(hass, "solar_use").state == "unknown"  # no surplus measured yet
    await _run(hass, entry, freezer, 30, export=500)
    assert _value(hass, "solar_used_today") == pytest.approx(0.4)
    assert _value(hass, "avoidable_spill_today") == pytest.approx(0.25)
    assert _value(hass, "grid_with_sun_today") == 0
    assert _value(hass, "solar_use") == pytest.approx(61.5)
    assert _value(hass, "day_score") == pytest.approx(61.5)  # no objective today: the solar use is all of it
    assert _sensor(hass, "objectives_met").state == "unknown"

    used = _sensor(hass, "solar_used_today")
    assert used.attributes["state_class"] == "total" and used.attributes["unit_of_measurement"] == "kWh"
    assert dt_util.parse_datetime(used.attributes["last_reset"]) == dt_util.start_of_local_day()
    assert used.attributes["production"] == pytest.approx(1.0)
    assert used.attributes["loads"] == {"Water heater": {"solar_kwh": 0.4, "objective": None}}
    spill = _sensor(hass, "avoidable_spill_today").attributes
    assert spill["spill_total"] == pytest.approx(0.25) and spill["spill_while_blocked"] == 0
    assert spill["causes"] == {"regulation": 0.25}  # the heater had not taken it yet
    assert _sensor(hass, "grid_with_sun_today").attributes["causes"] == {}
    assert _sensor(hass, "solar_use").attributes["average_7d"] is None
    score = _sensor(hass, "day_score").attributes
    assert (score["use_weight"], score["objectives_weight"], score["history"]) == (60, 40, [])
    # Without a buy price sensor there is no savings sensor.
    assert hass.states.get("sensor.solarsplit_savings_today") is None

    await _run(hass, entry, freezer, 30, export=0, imp=300)  # a cloud: the heater takes 300 W from the grid
    assert _value(hass, "solar_used_today") == pytest.approx(0.65)
    assert _value(hass, "grid_with_sun_today") == pytest.approx(0.15)
    assert _sensor(hass, "grid_with_sun_today").attributes["causes"] == {"regulation": 0.15}
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["metrics"]["today"]["grid_with_sun_causes"] == {"regulation": 0.15}
    assert diagnostics["metrics"]["today"]["spill_avoidable_causes"] == {"regulation": 0.25}
    assert diagnostics["metrics"]["today"]["solar_used"] == pytest.approx(0.65)


async def test_savings_with_buy_and_sell_prices(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _morning(freezer)
    hass.states.async_set(BUY, "0.99", {f"price_{h:02d}h": 0.20 for h in range(24)})
    hass.states.async_set(SELL, "0.05")  # no hourly attributes: its state is the price now
    for sensor in (EXPORT, IMPORT):  # read at 10:00 too: the first cycle measures at any time the tests run
        hass.states.async_set(sensor, "0", {"unit_of_measurement": "W"})
    entry = await _held_heater(hass, **{CONF_BUY_PRICE_SENSOR: BUY, CONF_SELL_PRICE_SENSOR: SELL})
    savings = _sensor(hass, "savings_today")
    assert savings.state == "0.0" and savings.attributes["unit_of_measurement"] == hass.config.currency
    await _run(hass, entry, freezer, 30)
    assert _value(hass, "savings_today") == pytest.approx(0.4 * 0.15)
    # The sell price cannot be read: what is saved meanwhile is unknown, not counted at the buy price.
    hass.states.async_set(SELL, "unavailable")
    await _run(hass, entry, freezer, 30)
    assert _value(hass, "solar_used_today") == pytest.approx(0.8)
    assert _value(hass, "savings_today") == pytest.approx(0.4 * 0.15)
    assert _sensor(hass, "savings_today").attributes["state_class"] == "total"


async def test_savings_without_a_sell_price_sensor(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _morning(freezer)
    hass.states.async_set(BUY, "unavailable")
    entry = await _held_heater(hass, **{CONF_BUY_PRICE_SENSOR: BUY})
    await _run(hass, entry, freezer, 30)
    assert _sensor(hass, "savings_today").state == "unknown"  # no price yet: unknown, not 0
    hass.states.async_set(BUY, "0.2", {f"price_{h:02d}h": 0.25 for h in range(24)})
    await _run(hass, entry, freezer, 30)
    assert _value(hass, "savings_today") == pytest.approx(0.4 * 0.25)


async def test_nothing_is_measured_without_sun_or_in_maintenance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    hass.states.async_set(SUN, "off")
    hass.states.async_set(MAINTENANCE, "off")
    entry = await _held_heater(hass, **{CONF_SOLAR_ENTITY: SUN, CONF_MAINTENANCE_ENTITY: MAINTENANCE})
    await _run(hass, entry, freezer, 10, export=500)
    assert _value(hass, "solar_used_today") == 0 and _value(hass, "avoidable_spill_today") == 0
    hass.states.async_set(SUN, "on")
    await _run(hass, entry, freezer, 30, export=500)
    assert _value(hass, "solar_used_today") == pytest.approx(0.4)
    hass.states.async_set(MAINTENANCE, "on")
    await _run(hass, entry, freezer, 30, export=500)
    assert _value(hass, "solar_used_today") == pytest.approx(0.4)
    assert _value(hass, "avoidable_spill_today") == pytest.approx(0.25)
    assert _sensor(hass, "avoidable_spill_today").attributes["spill_total"] == pytest.approx(0.25)


async def test_a_blocked_load_is_solarsplit_s_own_failure(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _morning(freezer)
    entry = await _setup(hass, shadow=False, loads=[_load("Pool", POOL, 530, 1, **{CONF_MIN_HOURS: 2})])
    entry.runtime_data.memory[_sid(POOL)].switched_off = True  # something else switched it off
    await _run(hass, entry, freezer, 60, export=2000)
    assert hass.states.get(_entity(hass, f"{_sid(POOL)}_load_state")).state == "blocked"
    assert hass.states.get(_entity(hass, f"{_sid(POOL)}_load_reason")).state == "switched_off"
    spill = _sensor(hass, "avoidable_spill_today")
    assert float(spill.state) == pytest.approx(0.53)
    assert spill.attributes["spill_total"] == pytest.approx(2.0)
    assert spill.attributes["spill_while_blocked"] == pytest.approx(0.53)
    objectives = _sensor(hass, "objectives_met")
    assert float(objectives.state) == 0
    assert objectives.attributes["loads"]["Pool"]["objective"] == {
        "type": "hours", "value": 0.0, "counted": True, "excluded": None, "blocked": True, "final": False,
    }
    assert _value(hass, "solar_use") == 0 and _value(hass, "day_score") == 0


async def test_a_load_the_user_took_out_does_not_count(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _morning(freezer)
    hass.states.async_set(SUN, "off")
    entry = await _setup(
        hass, shadow=False, loads=[_load("Pool", POOL, 530, 1, **{CONF_MIN_HOURS: 2})], **{CONF_SOLAR_ENTITY: SUN}
    )
    entry.runtime_data.set_managed(_sid(POOL), False)  # its Manage switch off, before the first sun
    hass.states.async_set(SUN, "on")
    await _run(hass, entry, freezer, 30, export=2000)
    assert _value(hass, "avoidable_spill_today") == 0
    assert _sensor(hass, "avoidable_spill_today").attributes["spill_while_blocked"] == 0
    objectives = _sensor(hass, "objectives_met")
    assert objectives.state == "unknown"
    assert objectives.attributes["loads"]["Pool"]["objective"]["excluded"] == "unmanaged"
    assert objectives.attributes["loads"]["Pool"]["objective"]["counted"] is False
    assert _sensor(hass, "day_score").state == "unknown"

    # Managed again, with the master switch off: nothing counts either.
    entry.runtime_data.set_managed(_sid(POOL), True)
    entry.runtime_data.set_active(False)
    await _run(hass, entry, freezer, 30, export=2000)
    assert _value(hass, "avoidable_spill_today") == 0
    objectives = _sensor(hass, "objectives_met")
    assert objectives.state == "unknown"
    assert objectives.attributes["loads"]["Pool"]["objective"]["excluded"] == "paused"


async def test_a_load_counts_once_it_was_managed_with_sun(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """15 December: the pump met its hours with sun; at its deadline something else had taken it from SolarSplit."""
    await hass.config.async_set_time_zone("Europe/Madrid")
    freezer.move_to("2026-12-15 11:00:00+01:00")
    entry = await _setup(hass, shadow=False, loads=[
        _load("Pool", POOL, 530, 1, **{CONF_MIN_HOURS: 1, CONF_DEADLINE: "17:00:00"}),
    ])
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=1000)
    assert len(switch_on) == 1
    hass.states.async_set(POOL, "on")
    await _run(hass, entry, freezer, 61, export=400)  # its hour, with surplus
    assert _value(hass, "objectives_met") == 100

    # 15:14: a boost takes the pump (Manage off) and keeps it running past the deadline.
    freezer.move_to("2026-12-15 15:14:19+01:00")
    entry.runtime_data.set_managed(_sid(POOL), False)
    await _run(hass, entry, freezer, 1, export=400)
    objective = _sensor(hass, "objectives_met").attributes["loads"]["Pool"]["objective"]
    assert objective == {
        "type": "hours", "value": 100.0, "counted": True, "excluded": "unmanaged", "blocked": False, "final": False,
    }
    freezer.move_to("2026-12-15 17:00:30+01:00")
    await _cycle(hass, entry, export=100)
    objective = _sensor(hass, "objectives_met").attributes["loads"]["Pool"]["objective"]
    assert objective == {
        "type": "hours", "value": 100.0, "counted": True, "excluded": "unmanaged", "blocked": False, "final": True,
    }
    assert _value(hass, "objectives_met") == 100 and _sensor(hass, "day_score").state != "unknown"

    # 17:14: the boost ends and gives the pump back. The day keeps its result.
    freezer.move_to("2026-12-15 17:14:20+01:00")
    hass.states.async_set(POOL, "off")
    await _cycle(hass, entry, export=0)
    freezer.move_to("2026-12-15 17:14:39+01:00")
    entry.runtime_data.set_managed(_sid(POOL), True)
    await _cycle(hass, entry, export=0)
    assert _value(hass, "objectives_met") == 100
    assert _sensor(hass, "objectives_met").attributes["loads"]["Pool"]["objective"]["counted"] is True
    assert _state_of(hass, "load_reason") != "switched_off"


async def test_a_manual_load_is_not_measured(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _morning(freezer)
    hass.states.async_set(SUN, "off")
    entry = await _setup(
        hass, shadow=False, pool="on", loads=[_load("Pool", POOL, 530, 1, **{CONF_MIN_HOURS: 2})],
        **{CONF_SOLAR_ENTITY: SUN},
    )
    entry.runtime_data.memory[_sid(POOL)].commanded = False  # SolarSplit left it off: somebody switched it on
    hass.states.async_set(SUN, "on")  # manual since before the first sun
    await _run(hass, entry, freezer, 30, export=1000)
    assert hass.states.get(_entity(hass, f"{_sid(POOL)}_load_state")).state == "manual"
    assert _value(hass, "solar_used_today") == 0 and _value(hass, "avoidable_spill_today") == 0
    assert _sensor(hass, "avoidable_spill_today").attributes["spill_total"] == pytest.approx(0.5)
    objectives = _sensor(hass, "objectives_met")
    assert objectives.state == "unknown"  # its hours are the user's business while it is manual
    assert objectives.attributes["loads"]["Pool"]["objective"]["excluded"] == "manual"


async def test_nothing_is_scored_before_the_first_sun(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=1))  # 01:00
    hass.states.async_set(SUN, "off")
    entry = await _setup(hass, loads=[_load("Pool", POOL, 530, 1, **{CONF_MIN_HOURS: 2})], **{CONF_SOLAR_ENTITY: SUN})
    await _run(hass, entry, freezer, 5, imp=400)
    assert _sensor(hass, "day_score").state == "unknown"
    assert _sensor(hass, "objectives_met").state == "unknown"
    assert _sensor(hass, "objectives_met").attributes["loads"]["Pool"]["objective"]["value"] == 0.0
    hass.states.async_set(SUN, "on")
    await _run(hass, entry, freezer, 1)
    assert _value(hass, "objectives_met") == 0 and _value(hass, "day_score") == 0
    # The next day has no production at all: it is not kept, and the averages do not see it.
    hass.states.async_set(SUN, "off")
    freezer.move_to(dt_util.start_of_local_day() + timedelta(days=1, hours=1))
    await _cycle(hass, entry, imp=400)
    freezer.move_to(dt_util.start_of_local_day() + timedelta(days=1, hours=1))
    await _cycle(hass, entry, imp=400)
    score = _sensor(hass, "day_score")
    assert score.state == "unknown" and [day["day_score"] for day in score.attributes["history"]] == [0.0]


async def test_a_relay_waiting_for_its_delay_makes_the_spill_avoidable(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    entry = await _setup(hass, loads=[_load("Pool", POOL, 530, 1, on_delay=3600)])
    await _run(hass, entry, freezer, 30, export=1000)
    assert hass.states.get(_entity(hass, f"{_sid(POOL)}_load_reason")).state == "on_delay"
    assert _value(hass, "avoidable_spill_today") == pytest.approx(0.265)
    assert _value(hass, "solar_use") == 0


async def test_objectives_of_hours_urgency_and_requests(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _morning(freezer)
    hass.states.async_set(RISK, "off")
    entry, _ = await _setup_heater(hass, shadow=True, loads=[
        _load("Pool", POOL, 530, 3, **{CONF_MIN_HOURS: 2}),
        _heater(1, **{CONF_URGENCY_ENTITY: RISK}),
        _load("Living room", AC, 900, 4, **{CONF_HVAC_MODE: "cool", CONF_ON_DEMAND: True}),
    ])
    await _run(hass, entry, freezer, 30)
    loads = _sensor(hass, "objectives_met").attributes["loads"]
    assert loads["Pool"]["objective"]["value"] == 0.0
    assert loads["Water heater"]["objective"] == {
        "type": "urgency", "value": 100.0, "counted": True, "excluded": None, "blocked": False, "final": False,
    }
    assert loads["Living room"]["objective"]["counted"] is False  # nobody asked for it today
    assert _value(hass, "objectives_met") == 50.0

    hass.states.async_set(POOL, "on")  # the pump runs for an hour
    hass.states.async_set(RISK, "on")  # ...the first 10 minutes of it with TankWise at risk
    hass.states.async_set(AC, "cool")  # ...and somebody switches the air conditioner on
    await _run(hass, entry, freezer, 10)
    hass.states.async_set(RISK, "off")
    await _run(hass, entry, freezer, 50)
    loads = _sensor(hass, "objectives_met").attributes["loads"]
    assert loads["Pool"]["objective"]["value"] == pytest.approx(50.0, abs=0.5)
    assert loads["Water heater"]["objective"]["value"] == pytest.approx(100 * 80 / 90, abs=0.1)
    assert loads["Living room"]["objective"]["value"] == 100.0
    assert _value(hass, "objectives_met") == pytest.approx((50 + 88.9 + 100) / 3, abs=0.3)

    # Taken out now, after it was managed with sun: it still counts, with its hours.
    entry.runtime_data.set_managed(_sid(POOL), False)
    await _run(hass, entry, freezer, 1)
    loads = _sensor(hass, "objectives_met").attributes["loads"]
    assert loads["Pool"]["objective"]["excluded"] == "unmanaged" and loads["Pool"]["objective"]["counted"] is True
    assert _value(hass, "objectives_met") == pytest.approx((50 + 89.0 + 100) / 3, abs=0.5)


async def test_the_day_survives_a_restart(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    entry = await _held_heater(hass)
    await _run(hass, entry, freezer, 30, export=500)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[STORE]["data"]["day"]["solar_used"] == pytest.approx(0.4)
    assert _value(hass, "solar_used_today") == pytest.approx(0.4)
    assert _value(hass, "solar_use") == pytest.approx(61.5)
    await _run(hass, entry, freezer, 30, export=500)
    assert _value(hass, "solar_used_today") == pytest.approx(0.8)
    assert _value(hass, "avoidable_spill_today") == pytest.approx(0.5)
    # Removing the entry removes the saved metrics with it.
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert STORE not in hass_storage


async def test_saved_metrics_that_cannot_be_read_do_not_stop_the_start(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    _morning(freezer)
    hass_storage[STORE] = {"version": 1, "key": STORE, "data": {"day": "broken", "lines": 3}}
    entry = await _held_heater(hass)
    await _run(hass, entry, freezer, 30, export=500)
    assert _value(hass, "solar_used_today") == pytest.approx(0.4)


async def test_the_totals_reset_at_local_midnight(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=23, minutes=30))
    entry = await _held_heater(hass)
    await _run(hass, entry, freezer, 29, export=500)
    used = _value(hass, "solar_used_today")
    assert used == pytest.approx(0.8 * 29 / 60, abs=1e-3)
    yesterday = dt_util.now().date().isoformat()
    # Six cycles, 00:00 to 00:05 of the next day. A cycle belongs to the day it runs in:
    # the one at 00:00 brings the last minute before midnight with it.
    await _run(hass, entry, freezer, 6, export=0)
    assert _value(hass, "solar_used_today") == pytest.approx(0.8 * 6 / 60, abs=1e-3)
    assert _value(hass, "avoidable_spill_today") == 0
    assert dt_util.parse_datetime(_sensor(hass, "solar_used_today").attributes["last_reset"]) == (
        dt_util.start_of_local_day()
    )
    (day,) = _sensor(hass, "day_score").attributes["history"]
    assert day["date"] == yesterday and day["solar_used"] == pytest.approx(0.4, abs=0.02)
    assert "loads" not in day
    assert _sensor(hass, "solar_use").attributes["average_7d"] == pytest.approx(61.5)
    assert _sensor(hass, "day_score").attributes["average_7d"] == pytest.approx(61.5)


HOURS = "sensor.pool_filtered_hours_today"
MINIMUM = "sensor.pool_guaranteed_hours"
DEADLINE = "sensor.pool_filtration_deadline"


def _pool(hass: HomeAssistant, key: str = "objective") -> Any:
    return _sensor(hass, "objectives_met").attributes["loads"]["Pool"][key]


def _pool_entities(hass: HomeAssistant, done: float, day: int = 0) -> None:
    """What another integration says of the pump: hours done today, and the deadline as a date and time."""
    midnight = dt_util.start_of_local_day() + timedelta(days=day)
    hass.states.async_set(HOURS, str(done), {"unit_of_measurement": "h"})
    hass.states.async_set(MINIMUM, "2.0", {"unit_of_measurement": "h"})
    hass.states.async_set(DEADLINE, dt_util.as_utc(midnight + timedelta(hours=17)).isoformat())


def _boost_day(hass: HomeAssistant, freezer: FrozenDateTimeFactory, at: str, done: float, minimum: float) -> None:
    """17 December at a local time, with what PoolWise says of the pump then."""
    freezer.move_to(f"2026-12-17 {at}+01:00")
    hass.states.async_set(HOURS, str(done), {"unit_of_measurement": "h"})
    hass.states.async_set(MINIMUM, str(minimum), {"unit_of_measurement": "h"})


async def test_hours_of_the_load_s_sensor_count_whoever_ran_it(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """17 December: 1.93 h managed by SolarSplit, then a boost (Manage off) up to 3.56 h by the deadline."""
    await hass.config.async_set_time_zone("Europe/Madrid")
    _boost_day(hass, freezer, "14:00:03", 0.32, 2.0)
    entry = await _setup(hass, shadow=False, loads=[_load("Pool", POOL, 530, 3, **{
        CONF_HOURS_SENSOR: HOURS, CONF_MIN_ENTITY: MINIMUM, CONF_DEADLINE: "17:00:00",
    })])
    switch_on = async_mock_service(hass, "switch", "turn_on")
    await _cycle(hass, entry, export=1000)
    assert len(switch_on) == 1
    hass.states.async_set(POOL, "on")
    _boost_day(hass, freezer, "15:36:41", 1.93, 2.0)
    await _cycle(hass, entry, export=400)
    assert _pool(hass)["value"] == 96.5 and _pool(hass)["excluded"] is None
    # The boost of the pool integration takes the pump: Manage off, and it keeps running.
    entry.runtime_data.set_managed(_sid(POOL), False)
    _boost_day(hass, freezer, "16:10:00", 2.49, 2.0)
    await _cycle(hass, entry, imp=530)
    assert _pool(hass) == {
        "type": "hours", "value": 100.0, "counted": True, "excluded": "unmanaged", "blocked": False, "final": False,
    }
    _boost_day(hass, freezer, "17:00:02", 3.56, 2.0)
    await _cycle(hass, entry, imp=530)
    assert _pool(hass) == {
        "type": "hours", "value": 100.0, "counted": True, "excluded": "unmanaged", "blocked": False, "final": True,
    }
    assert _value(hass, "objectives_met") == 100


async def test_the_minimum_read_at_the_deadline_is_the_one_that_counts(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """What 17 December really was: the minimum entity went from 2 h to 3.5 h at 15:37, with 3.38 h done at 17:00."""
    await hass.config.async_set_time_zone("Europe/Madrid")
    _boost_day(hass, freezer, "15:36:41", 1.93, 2.0)
    entry = await _setup(hass, shadow=False, pool="on", loads=[_load("Pool", POOL, 530, 3, **{
        CONF_HOURS_SENSOR: HOURS, CONF_MIN_ENTITY: MINIMUM, CONF_DEADLINE: "17:00:00",
    })])
    await _cycle(hass, entry, imp=530)
    entry.runtime_data.set_managed(_sid(POOL), False)
    _boost_day(hass, freezer, "15:37:02", 1.94, 3.5)  # the pool integration asks for more hours today
    await _cycle(hass, entry, imp=530)
    assert _pool(hass)["value"] == 55.4
    _boost_day(hass, freezer, "17:00:02", 3.38, 3.5)
    await _cycle(hass, entry, imp=530)
    assert _pool(hass) == {
        "type": "hours", "value": 96.6, "counted": True, "excluded": "unmanaged", "blocked": False, "final": True,
    }
    # Hours made after the deadline, or a minimum raised again, do not change a closed objective.
    _boost_day(hass, freezer, "17:07:17", 3.5, 4.0)
    await _cycle(hass, entry, imp=530)
    assert _pool(hass)["value"] == 96.6


async def test_a_minimum_met_with_a_boost_alone_counts(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Manage off since before the first sun: the load is excluded, and its minimum is met all the same."""
    await hass.config.async_set_time_zone("Europe/Madrid")
    _boost_day(hass, freezer, "10:00:00", 0.0, 2.0)
    hass.states.async_set(SUN, "off")
    entry = await _setup(hass, shadow=False, loads=[_load("Pool", POOL, 530, 3, **{
        CONF_HOURS_SENSOR: HOURS, CONF_MIN_ENTITY: MINIMUM, CONF_DEADLINE: "17:00:00",
    })], **{CONF_SOLAR_ENTITY: SUN})
    entry.runtime_data.set_managed(_sid(POOL), False)
    hass.states.async_set(SUN, "on")
    hass.states.async_set(POOL, "on")
    _boost_day(hass, freezer, "11:00:00", 1.0, 2.0)
    await _cycle(hass, entry, imp=530)
    assert _pool(hass) == {
        "type": "hours", "value": 50.0, "counted": False, "excluded": "unmanaged", "blocked": False, "final": False,
    }
    assert _sensor(hass, "objectives_met").state == "unknown"
    _boost_day(hass, freezer, "12:05:00", 2.08, 2.0)
    await _cycle(hass, entry, imp=530)
    assert _pool(hass) == {
        "type": "hours", "value": 100.0, "counted": True, "excluded": "unmanaged", "blocked": False, "final": False,
    }
    assert _value(hass, "objectives_met") == 100


async def test_the_own_count_includes_the_time_not_managed(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Without a sensor of hours SolarSplit counts the time the load is on, managed or not."""
    await hass.config.async_set_time_zone("Europe/Madrid")
    freezer.move_to("2026-12-17 14:00:00+01:00")
    entry = await _setup(hass, shadow=False, loads=[_load("Pool", POOL, 530, 3, **{
        CONF_MIN_HOURS: 2, CONF_DEADLINE: "17:00:00",
    })])
    await _cycle(hass, entry, export=1000)
    hass.states.async_set(POOL, "on")
    await _run(hass, entry, freezer, 30, export=400)  # half an hour with SolarSplit
    assert _pool(hass)["value"] == pytest.approx(25, abs=1)
    entry.runtime_data.set_managed(_sid(POOL), False)  # a boost keeps it on for two more hours
    await _run(hass, entry, freezer, 120, imp=530)
    assert float(_state_of(hass, "on_today")) == pytest.approx(2.5, abs=0.02)
    assert _pool(hass) == {
        "type": "hours", "value": 100.0, "counted": True, "excluded": "unmanaged", "blocked": False, "final": False,
    }
    assert _value(hass, "objectives_met") == 100


async def test_a_closed_objective_does_not_pass_to_the_next_day(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A real night: yesterday met and closed, and the pump's entities move on 11 s after midnight."""
    midnight = dt_util.start_of_local_day() + timedelta(days=1)
    freezer.move_to(midnight - timedelta(hours=7, minutes=5))  # 16:55
    _pool_entities(hass, 2.769)
    entry = await _setup(hass, loads=[_load("Pool", POOL, 530, 3, **{
        CONF_HOURS_SENSOR: HOURS, CONF_MIN_ENTITY: MINIMUM, CONF_DEADLINE_ENTITY: DEADLINE,
    })])
    await _run(hass, entry, freezer, 10)  # 17:05: closed with what it did
    assert _pool(hass) == {
        "type": "hours", "value": 100.0, "counted": True, "excluded": None, "blocked": False, "final": True,
    }
    freezer.move_to(midnight - timedelta(seconds=5))
    await _cycle(hass, entry)
    for _ in range(2):  # 00:00:00 and 00:00:05: SolarSplit is in the new day, the entities are not
        freezer.tick(timedelta(seconds=5))
        await _cycle(hass, entry)
        assert _pool(hass)["final"] is False and _pool(hass)["value"] is None
    freezer.tick(timedelta(seconds=6))
    _pool_entities(hass, 0.0)  # 00:00:11
    await _cycle(hass, entry)
    freezer.move_to(midnight + timedelta(hours=11))
    await _cycle(hass, entry)
    opened = {"type": "hours", "value": 0.0, "counted": True, "excluded": None, "blocked": False, "final": False}
    assert _pool(hass) == opened
    assert _value(hass, "objectives_met") == 0.0
    (day,) = _sensor(hass, "day_score").attributes["history"]
    assert day["objectives_met"] == 100.0  # yesterday keeps its result

    # The integration is reloaded in the middle of the morning: the same.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _pool(hass) == opened
    await _run(hass, entry, freezer, 1)
    assert _pool(hass) == opened and _value(hass, "objectives_met") == 0.0


async def test_a_result_closed_too_early_by_0_12_0_is_open_again(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: FrozenDateTimeFactory
) -> None:
    """The store of such a night: today's objective closed at 100 % with the deadline still to come."""
    _morning(freezer)
    _pool_entities(hass, 0.0)
    today = dt_util.now().date().isoformat()
    hass_storage[STORE] = {"version": 1, "key": STORE, "data": {
        "day": {"date": today, "sun": True, "loads": {_sid(POOL): {"counted": True}}},
        "final": {_sid(POOL): {
            "key": f"{dt_util.start_of_local_day().timestamp():.0f}", "value": 1.0, "excluded": None,
            "blocked": False, "counted": True,
        }},
    }}
    entry = await _setup(hass, loads=[_load("Pool", POOL, 530, 3, **{
        CONF_HOURS_SENSOR: HOURS, CONF_MIN_ENTITY: MINIMUM, CONF_DEADLINE_ENTITY: DEADLINE,
    })])
    await _run(hass, entry, freezer, 1)
    assert _pool(hass)["value"] == 0.0 and _pool(hass)["final"] is False
    assert _value(hass, "objectives_met") == 0.0


async def test_the_hours_done_before_a_reload_are_kept(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """SolarSplit's own count of hours: a day met, then a morning with half an hour and a reload."""
    midnight = dt_util.start_of_local_day() + timedelta(days=1)
    freezer.move_to(midnight - timedelta(hours=10))  # 14:00
    entry = await _setup(hass, loads=[_load("Pool", POOL, 530, 3, **{CONF_MIN_HOURS: 2, CONF_DEADLINE: "17:00:00"})])
    hass.states.async_set(POOL, "on")
    await _run(hass, entry, freezer, 125)
    hass.states.async_set(POOL, "off")
    await _run(hass, entry, freezer, 60)  # 17:05
    assert _pool(hass)["value"] == 100.0 and _pool(hass)["final"] is True

    freezer.move_to(midnight + timedelta(hours=10))
    await _cycle(hass, entry)
    assert _pool(hass)["value"] == 0.0 and _pool(hass)["final"] is False
    hass.states.async_set(POOL, "on")
    await _run(hass, entry, freezer, 30)
    hass.states.async_set(POOL, "off")
    await _run(hass, entry, freezer, 30)  # 11:00
    assert _pool(hass)["value"] == pytest.approx(25.0, abs=0.5)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _run(hass, entry, freezer, 1)
    assert _pool(hass)["value"] == pytest.approx(25.0, abs=0.5) and _pool(hass)["final"] is False
    assert float(_state_of(hass, "on_today")) == pytest.approx(0.5, abs=0.02)
    assert float(_state_of(hass, "objective_pending")) == pytest.approx(1.5, abs=0.02)


async def test_a_restart_across_midnight_leaves_the_day_in_the_history(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    midnight = dt_util.start_of_local_day() + timedelta(days=1)
    freezer.move_to(midnight - timedelta(hours=8))  # 16:00
    loads = [_load("Pool", POOL, 530, 3, **{CONF_MIN_HOURS: 2, CONF_DEADLINE: "17:00:00"})]
    entry = await _setup(hass, pool="on", loads=loads)
    await _run(hass, entry, freezer, 60)
    hass.states.async_set(POOL, "off")
    await _run(hass, entry, freezer, 5)  # 17:05: one hour of the two
    assert _pool(hass)["value"] == pytest.approx(50.0, abs=1) and _pool(hass)["final"] is True
    yesterday = dt_util.now().date().isoformat()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    freezer.move_to(midnight + timedelta(hours=9))  # Home Assistant was stopped all night
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    metrics = entry.runtime_data.metrics
    (day,) = metrics.history
    assert day["date"] == yesterday and day["objectives_met"] == pytest.approx(50.0, abs=1)
    assert metrics.day.date == dt_util.now().date().isoformat()
    assert _pool(hass)["value"] == 0.0 and _pool(hass)["final"] is False
    assert float(_state_of(hass, "on_today")) == 0


async def test_websocket_day_line(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, hass_admin_user: MockUser,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=23, minutes=40))
    hass.states.async_set(PV, "2000", {"unit_of_measurement": "W"})
    entry = await _held_heater(hass, **{CONF_PV_SENSOR: PV})
    await _run(hass, entry, freezer, 10, export=500)  # 23:40 to 23:50
    today = dt_util.now().date()

    async def connect() -> Any:
        # A token issued now: the clock was moved, and the one of the fixture is no longer valid.
        refresh = await hass.auth.async_create_refresh_token(hass_admin_user, CLIENT_ID)
        return await hass_ws_client(hass, hass.auth.async_create_access_token(refresh))

    client = await connect()

    await client.send_json_auto_id({"type": "solarsplit/day", "entry_id": ENTRY_ID})
    result = (await client.receive_json())["result"]
    assert result["date"] == today.isoformat() and result["entry_id"] == ENTRY_ID
    assert result["start"] == dt_util.start_of_local_day(today).isoformat()
    assert (result["slot_minutes"], result["slots_per_day"], len(result["slots"])) == (5, 288, 288)
    assert result["loads"] == {_sid("switch.water_heater"): "Water heater"}
    measured = {index: slot for index, slot in enumerate(result["slots"]) if slot is not None}
    assert list(measured) == [284, 285, 286]  # 23:40, 23:45 and the cycle at 23:50
    assert measured[284] == {
        "seconds": 240, "production": 2000, "export": 500, "import": 0,
        "loads": {_sid("switch.water_heater"): 800}, "avoidable": True, "avoidable_spill": 500,
        "export_limited": False, "curtailed": 0,
    }
    assert (measured[285]["seconds"], measured[286]["seconds"]) == (300, 60)
    assert result["summary"]["solar_used"] == pytest.approx(0.8 * 10 / 60, abs=1e-3)
    assert result["title"] == entry.title
    assert result["entities"] == {
        "solar_used_today": "sensor.solarsplit_solar_used_today",
        "avoidable_spill_today": "sensor.solarsplit_avoidable_spill_today",
        "grid_with_sun_today": "sensor.solarsplit_grid_with_sun_today",
        "solar_use": "sensor.solarsplit_solar_use",
        "objectives_met": "sensor.solarsplit_objectives_met",
        "day_score": "sensor.solarsplit_day_score",
        "budget": "sensor.solarsplit_available_budget",
        "assigned_power": "sensor.solarsplit_assigned_power",
        "mode": "sensor.solarsplit_mode",
        "last_decision": "sensor.solarsplit_last_decision",
        "active": "switch.solarsplit_surplus_management",
    }
    assert result["managed_loads"] == [{
        "id": _sid("switch.water_heater"), "name": "Water heater",
        "entities": {
            "load_state": "sensor.water_heater_state", "load_reason": "sensor.water_heater_reason",
            "on_today": "sensor.water_heater_time_on_today", "managed": "switch.water_heater_manage",
            "priority": "number.water_heater_priority",
        },
    }]
    # Without an entry ID: the first loaded entry. And the entries, for the editor of the card.
    await client.send_json_auto_id({"type": "solarsplit/day"})
    assert (await client.receive_json())["result"]["entry_id"] == ENTRY_ID
    await client.send_json_auto_id({"type": "solarsplit/entries"})
    assert (await client.receive_json())["result"] == [{"entry_id": ENTRY_ID, "title": entry.title}]

    # The next day after a restart, with a gap: yesterday's line is still there, as it was.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    freezer.move_to(dt_util.start_of_local_day() + timedelta(days=1, minutes=20))
    await _cycle(hass, entry, export=0)
    await _run(hass, entry, freezer, 2, export=0, imp=300)
    client = await connect()
    await client.send_json_auto_id({"type": "solarsplit/day", "entry_id": ENTRY_ID, "date": today.isoformat()})
    yesterday = (await client.receive_json())["result"]
    assert yesterday["slots"] == result["slots"]
    assert yesterday["summary"]["date"] == today.isoformat()
    assert yesterday["summary"]["solar_use"] == pytest.approx(61.5)
    await client.send_json_auto_id({"type": "solarsplit/day", "entry_id": ENTRY_ID})
    result = (await client.receive_json())["result"]
    assert result["date"] == (today + timedelta(days=1)).isoformat()
    assert [index for index, slot in enumerate(result["slots"]) if slot is not None] == [4]  # 00:20
    # The first cycle after the gap counts 120 s at the most, here with no import; then two minutes at 300 W.
    assert result["slots"][4] == {
        "seconds": 240, "production": 2000, "export": 0, "import": 150,
        "loads": {_sid("switch.water_heater"): 800}, "avoidable": False, "avoidable_spill": 0,
        "export_limited": False, "curtailed": 0,
    }

    # A day that is not kept: no line, no summary.
    await client.send_json_auto_id({"type": "solarsplit/day", "entry_id": ENTRY_ID, "date": "2020-01-01"})
    result = (await client.receive_json())["result"]
    assert result["slots"] == [] and result["summary"] is None

    await client.send_json_auto_id({"type": "solarsplit/day", "entry_id": ENTRY_ID, "date": "yesterday"})
    assert (await client.receive_json())["error"]["code"] == "invalid_format"
    await client.send_json_auto_id({"type": "solarsplit/day", "entry_id": "nope"})
    assert (await client.receive_json())["error"]["code"] == "not_found"


async def test_a_failure_of_the_metrics_never_breaks_the_cycle(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, caplog: pytest.LogCaptureFixture
) -> None:
    _morning(freezer)
    entry = await _setup(hass, shadow=False, loads=[_load("Pool", POOL, 530, 1)])
    switch_on = []
    hass.services.async_register("switch", "turn_on", lambda call: switch_on.append(call))
    with patch.object(Metrics, "record", side_effect=RuntimeError("boom")):
        await _run(hass, entry, freezer, 3, export=2000)
        assert entry.runtime_data.last_update_success
        assert len(switch_on) == 1  # the pump was switched on all the same
        assert hass.states.get(_entity(hass, f"{ENTRY_ID}_last_decision")).state in ("turn_on", "none")
    assert caplog.text.count("Could not record the metrics of this cycle") == 1  # logged once, not every cycle
    hass.states.async_set(POOL, "on")
    await _run(hass, entry, freezer, 30, export=0)  # measuring goes on by itself afterwards
    assert _value(hass, "solar_used_today") == pytest.approx(0.265)


async def test_the_score_weights_are_options(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _morning(freezer)
    entry = await _setup(hass, pool="on", loads=[
        _load("Pool", POOL, 530, 1, **{CONF_MIN_HOURS: 2}), _load("Living room", AC, 900, 2, on_delay=3600),
    ])
    assert get_settings(entry)[CONF_SCORE_USE_WEIGHT] == 60 and get_settings(entry)[CONF_SCORE_OBJECTIVES_WEIGHT] == 40
    await _run(hass, entry, freezer, 60, export=1590)  # the air conditioner waits for its delay
    use, objectives = _value(hass, "solar_use"), _value(hass, "objectives_met")
    assert use == pytest.approx(100 * 530 / 1430, abs=0.1) and objectives == pytest.approx(50.0, abs=0.5)
    assert _value(hass, "day_score") == pytest.approx(0.6 * use + 0.4 * objectives, abs=0.1)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], _submit(result, {CONF_SCORE_USE_WEIGHT: 20, CONF_SCORE_OBJECTIVES_WEIGHT: 80})
    )
    result = await _export_step(hass, result)
    await hass.async_block_till_done()
    # Reloaded with the new weights, and the day measured so far is kept.
    assert _value(hass, "solar_use") == use
    assert _value(hass, "day_score") == pytest.approx(0.2 * use + 0.8 * objectives, abs=0.1)
    assert _sensor(hass, "day_score").attributes["use_weight"] == 20


async def test_unreadable_power_is_not_measured_as_zero(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    _morning(freezer)
    entry = await _held_heater(hass)
    hass.states.async_set(HEATER_POWER, "unavailable")
    await _run(hass, entry, freezer, 30, export=500)
    assert _value(hass, "solar_used_today") == 0 and _value(hass, "avoidable_spill_today") == 0
    assert _sensor(hass, "avoidable_spill_today").attributes["spill_total"] == pytest.approx(0.25)
