"""Expected surplus from the solar forecast inside Home Assistant."""

from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.solarsplit.const import (
    CONF_BUY_PRICE_SENSOR,
    CONF_DEADLINE,
    CONF_EXPORT_CONFIRM_ENTITY,
    CONF_EXPORT_CONFIRM_FREE,
    CONF_EXPORT_MODE,
    CONF_EXPORT_SWITCH,
    CONF_FORECAST_ENTRIES,
    CONF_MAINTENANCE_ENTITY,
    CONF_MIN_HOURS,
    CONF_PV_SENSOR,
    CONF_SELL_PRICE_SENSOR,
    EXPORT_MODE_MANAGE,
)
from custom_components.solarsplit.coordinator import MODE_NO_SOLAR, MODE_NORMAL
from custom_components.solarsplit.forecast import (
    async_forecast_entries,
    async_read_forecast,
)
from custom_components.solarsplit.planner import plan

from .conftest import EXPORT
from .test_coordinator import (
    ENTRY_ID,
    POOL,
    _cycle,
    _entity,
    _setup,
    _sid,
    _state,
    _sub_id,
)
from .test_objectives import BUY, SELL, _at, _objective, _plan_hours, _pump, _set_prices

PV = "sensor.pv_power"
READ = "custom_components.solarsplit.coordinator.async_read_forecast"


def _local_hour(hour: int, days: int = 0) -> str:
    """ISO time of a local hour of today (or a later day)."""
    return (dt_util.start_of_local_day() + timedelta(days=days, hours=hour)).isoformat()


def _wh_start(hour: int) -> float:
    """Timestamp of a local hour start of today."""
    return (dt_util.start_of_local_day() + timedelta(hours=hour)).timestamp()


def _wh(hours: dict[int, float], days: int = 0) -> dict[float, float]:
    """A summed forecast: Wh per local hour start."""
    start = dt_util.start_of_local_day() + timedelta(days=days)
    return {(start + timedelta(hours=h)).timestamp(): wh for h, wh in hours.items()}


async def _forecast_setup(
    hass: HomeAssistant, memory: dict | None, hass_storage: dict[str, Any], pool: str = "off",
    load: dict | None = None, cheap: dict[int, float] | None = None, **settings: Any,
) -> MockConfigEntry:
    """The pump needs 1 h before 17:00; the cheapest hour is 08:00, then 14:00 (or `cheap`)."""
    _set_prices(hass, cheap or {8: 0.04, 14: 0.05})
    if memory is not None:
        hass_storage[f"solarsplit.{ENTRY_ID}"] = {
            "version": 1, "key": f"solarsplit.{ENTRY_ID}",
            "data": {"saved_at": dt_util.utcnow().timestamp(), "loads": {}, **memory},
        }
    return await _setup(
        hass, pool=pool, loads=[_pump(**{CONF_MIN_HOURS: 1, CONF_DEADLINE: "17:00:00", **(load or {})})],
        **{CONF_BUY_PRICE_SENSOR: BUY, **settings},
    )


def _profile(hour: int, watts: float) -> dict[str, list[list[float]]]:
    """A day of history with one reading at an hour."""
    hours = [[0.0, 0] for _ in range(24)]
    hours[hour] = [watts, 1]
    return {"2026-01-01": hours}


async def test_forecast_covers_the_minimum(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    # 3000 Wh forecast at 12:00 and a house that uses 900 W then: 2100 W of surplus for the 530 W pump.
    _at(freezer, 8)
    with patch(READ, return_value=_wh({12: 3000})):
        entry = await _forecast_setup(
            hass, {"base": _profile(12, 900)}, hass_storage, **{CONF_FORECAST_ENTRIES: ["forecast_1"]}
        )
        await _cycle(hass, entry, export=0)
    assert _plan_hours(hass, entry) == [] and _plan_hours(hass, entry, grid=False) == [(0, 12)]
    cost = _objective(hass, entry, "objective_cost").attributes
    assert cost["surplus_source"] == "forecast" and cost["plan"][0]["source"] == "forecast"


async def test_forecast_less_the_learned_base_load_is_not_enough(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    # The house uses 2800 W at 12:00: 200 W left, the pump needs the grid (08:00, the cheapest).
    _at(freezer, 8)
    with patch(READ, return_value=_wh({12: 3000})):
        entry = await _forecast_setup(
            hass, {"base": _profile(12, 2800)}, hass_storage, **{CONF_FORECAST_ENTRIES: ["forecast_1"]}
        )
        await _cycle(hass, entry, export=0)
    assert _plan_hours(hass, entry) == [(0, 8)]
    assert _objective(hass, entry, "objective_cost").attributes["surplus_source"] == "forecast"


async def test_forecast_without_consumption_history_uses_the_fixed_base_load(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _at(freezer, 8)
    # 900 Wh at 12:00 less the default 400 W: 500 W, short of the pump's 530 W. 12:00 needs
    # the grid for 30 W only, so it is still the cheapest hour (about 0.02 €/kWh).
    with patch(READ, return_value=_wh({12: 900})):
        entry = await _forecast_setup(hass, None, hass_storage, **{CONF_FORECAST_ENTRIES: ["forecast_1"]})
        await _cycle(hass, entry, export=0)
    assert _plan_hours(hass, entry) == [(0, 12)]
    [slot] = _objective(hass, entry, "objective_cost").attributes["plan"]
    covered = 500 / 530
    assert slot["price"] == pytest.approx((1 - covered) * 0.30, abs=1e-4)  # no sell price: the sun is free


async def test_fixed_base_load_setting(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _at(freezer, 8)
    with patch(READ, return_value=_wh({12: 900})):
        entry = await _forecast_setup(
            hass, None, hass_storage, **{CONF_FORECAST_ENTRIES: ["forecast_1"], "base_load": 300}
        )
        await _cycle(hass, entry, export=0)
    assert _plan_hours(hass, entry) == [] and _plan_hours(hass, entry, grid=False) == [(0, 12)]


async def test_without_forecast_the_learned_surplus(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _at(freezer, 8)
    entry = await _forecast_setup(hass, {"surplus": _profile(13, 1500)}, hass_storage)
    await _cycle(hass, entry, export=0)
    assert _plan_hours(hass, entry, grid=False) == [(0, 13)]
    assert _objective(hass, entry, "objective_cost").attributes["surplus_source"] == "learned"


async def test_without_forecast_or_history_no_surplus(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _at(freezer, 8)
    entry = await _forecast_setup(hass, None, hass_storage)
    await _cycle(hass, entry, export=0)
    assert _plan_hours(hass, entry) == [(0, 8)]
    assert _objective(hass, entry, "objective_cost").attributes["surplus_source"] == "none"


async def test_forecast_without_data_falls_back_to_the_learned_surplus(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _at(freezer, 8)
    with patch(READ, return_value=None):  # the entries give nothing (not loaded, removed)
        entry = await _forecast_setup(
            hass, {"surplus": _profile(13, 1500)}, hass_storage, **{CONF_FORECAST_ENTRIES: ["forecast_1"]}
        )
        await _cycle(hass, entry, export=0)
    assert _plan_hours(hass, entry, grid=False) == [(0, 13)]
    assert _objective(hass, entry, "objective_cost").attributes["surplus_source"] == "learned"


async def test_partial_forecast(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    # From 18:00 to 16:00 tomorrow. The forecast covers only today: tonight's hours (listed by
    # nobody) produce nothing; tomorrow, not covered, uses the surplus learned at 13:00.
    _at(freezer, 18 + 10 / 60)
    with patch(READ, return_value=_wh({12: 3000})):
        entry = await _forecast_setup(
            hass, {"surplus": _profile(13, 1500)}, hass_storage, load={"day_start": "18:00:00", CONF_DEADLINE: "16:00:00"},
            **{CONF_FORECAST_ENTRIES: ["forecast_1"]},
        )
        await _cycle(hass, entry, export=0)
    assert _plan_hours(hass, entry) == [] and _plan_hours(hass, entry, grid=False) == [(1, 13)]
    cost = _objective(hass, entry, "objective_cost").attributes
    assert cost["plan"][0]["source"] == "learned"
    assert cost["surplus_source"] == "forecast"  # tonight's hours came from the forecast


async def test_base_load_is_learned_without_solarsplit_loads(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _at(freezer, 12)
    hass.states.async_set(PV, "3000", {"unit_of_measurement": "W"})
    hass.states.async_set(EXPORT, "1000", {"unit_of_measurement": "W"})  # from the first cycle on
    entry = await _forecast_setup(hass, None, hass_storage, pool="on", **{CONF_PV_SENSOR: PV})
    await _cycle(hass, entry, export=1000, imp=0)
    # The house: 3000 W of PV - 1000 W exported = 2000 W, of which 530 W are the pump.
    base = entry.runtime_data.base
    assert base.known(12) and base.expected(12) == pytest.approx(2000 - 530)


def _core(year: int, month: int) -> Any:
    """Run as that Home Assistant version, whatever the installed one."""
    return patch.multiple("custom_components.solarsplit.forecast", MAJOR_VERSION=year, MINOR_VERSION=month)


async def _read(hass: HomeAssistant, domain: str, hours: list[dict[str, float]]) -> dict[float, float] | None:
    """The summed forecast of one loaded entry of `domain` per dict of `hours`."""
    entries = [MockConfigEntry(domain=domain, title=f"String {i}") for i in range(1, len(hours) + 1)]
    for entry in entries:
        entry.add_to_hass(hass)
    values = {entry.entry_id: wh for entry, wh in zip(entries, hours, strict=True)}

    async def forecast(hass: HomeAssistant, entry_id: str) -> dict:
        return {"wh_hours": values[entry_id]}

    async def platform(hass: HomeAssistant, found: str) -> Any:
        # The energy platform of the integration (its library is not installed in the tests)
        return forecast if found == domain else None

    with patch("custom_components.solarsplit.forecast._forecast_function", side_effect=platform):
        assert [label for _, label in await async_forecast_entries(hass)] == [
            f"{entry.title} ({domain})" for entry in entries
        ]
        # Not loaded: no forecast
        assert await async_read_forecast(hass, list(values)) is None
        for entry in entries:
            entry.mock_state(hass, ConfigEntryState.LOADED)
        total = await async_read_forecast(hass, list(values))
        for entry in entries:  # so the teardown does not unload (and import) the integration
            entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    return total


# Forecast.Solar gave the end of each period until Home Assistant 2026.10 (13:00 was what
# is produced from 12:00 to 13:00) and gives the start since 2026.11.
PERIOD_END_CORES = [(2025, 6), (2026, 10)]
PERIOD_START_CORES = [(2026, 11), (2026, 12), (2027, 1)]


@pytest.mark.parametrize(
    ("core", "hour"),
    [(core, 12) for core in PERIOD_END_CORES] + [(core, 13) for core in PERIOD_START_CORES],
)
async def test_forecast_entries_are_read_and_summed(hass: HomeAssistant, core: tuple[int, int], hour: int) -> None:
    with _core(*core):
        total = await _read(hass, "forecast_solar", [{_local_hour(13): 1000}, {_local_hour(13): 500}])
    assert total == {_wh_start(hour): 1500}


async def test_the_sunrise_value_belongs_to_its_own_hour(hass: HomeAssistant) -> None:
    sunrise = (dt_util.start_of_local_day() + timedelta(hours=8, minutes=5)).isoformat()
    with _core(2026, 12):
        total = await _read(hass, "forecast_solar", [{sunrise: 40, _local_hour(9): 300}])
    assert total == {_wh_start(8): 40, _wh_start(9): 300}


@pytest.mark.parametrize("core", PERIOD_END_CORES + PERIOD_START_CORES)
async def test_another_integration_gives_the_period_start_on_any_version(
    hass: HomeAssistant, core: tuple[int, int]
) -> None:
    with _core(*core):
        total = await _read(hass, "other_forecast", [{_local_hour(13): 1000}])
    assert total == {_wh_start(13): 1000}


async def test_plan_with_todays_prices_and_sun_at_every_hour(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    # The real case: minimum 3 h, window 10:00-17:00, deadline 17:00, sun forecast all day.
    _at(freezer, 9 + 5 / 60)
    sell = {9: 0.12495, 10: 0.0527, 11: 0.00503, 12: 0.00512, 13: 0.00516, 14: 0.00669, 15: 0.04645, 16: 0.10332}
    hass.states.async_set(BUY, "0.19", {f"price_{h:02d}h": 0.2 for h in range(24)})
    hass.states.async_set("sensor.sell", "0.12", {f"price_{h:02d}h": sell.get(h, 0.15) for h in range(24)})
    with patch(READ, return_value=_wh({h: 3000 for h in range(9, 17)})):
        entry = await _setup(
            hass, loads=[_pump(**{
                CONF_MIN_HOURS: 3, CONF_DEADLINE: "17:00:00", "min_priority": 1,
                "window_start": "10:00:00", "window_end": "17:00:00",
            })],
            **{CONF_BUY_PRICE_SENSOR: BUY, "sell_price_sensor": "sensor.sell", CONF_FORECAST_ENTRIES: ["f"]},
        )
        await _cycle(hass, entry, export=2000)
    # The first sunny hours, as the pump will use them: from 09:05, 3 h take until 12:05.
    # The sell price only prices the published cost.
    assert _plan_hours(hass, entry, grid=False) == [(0, 9), (0, 10), (0, 11), (0, 12)]
    expected = 0.53 * (55 / 60 * sell[9] + sell[10] + sell[11] + 5 / 60 * sell[12])
    assert float(_objective(hass, entry, "objective_cost").state) == pytest.approx(expected, abs=1e-4)
    # At 09:00 the pump already has its priority until the minimum (1)
    attr = hass.states.get(_entity(hass, f"{_sub_id(entry, POOL)}_load_state")).attributes
    assert attr["effective_priority"] == 1


async def test_no_grid_fill_until_the_forecast_arrives_after_a_start(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    # 10:00 is the cheapest hour and, without the forecast, there is no sun to count on.
    # The forecast arrives 3 minutes after the start: plenty of sun at 12:00.
    _at(freezer, 10)
    _set_prices(hass, {10: 0.04})
    forecast: dict[float, float] | None = None
    with patch(READ, side_effect=lambda hass, entries: forecast):
        entry = await _setup(
            hass, loads=[_pump(**{CONF_MIN_HOURS: 1, CONF_DEADLINE: "17:00:00"})],
            **{CONF_BUY_PRICE_SENSOR: BUY, CONF_FORECAST_ENTRIES: ["forecast_1"]},
        )
        for _ in range(3):
            freezer.tick(timedelta(minutes=1) - timedelta(seconds=1))
            await _cycle(hass, entry, export=0)
            cost = _objective(hass, entry, "objective_cost").attributes
            assert cost["provisional"] is True and _plan_hours(hass, entry) == [(0, 10)]
            assert _state(hass, entry, "load_reason", POOL) != "grid_fill"
        forecast = _wh({12: 3000})
        freezer.tick(timedelta(seconds=10))
        await _cycle(hass, entry, export=0)
    cost = _objective(hass, entry, "objective_cost").attributes
    assert cost["provisional"] is False and cost["surplus_source"] == "forecast"
    assert _plan_hours(hass, entry) == [] and _plan_hours(hass, entry, grid=False) == [(0, 12)]
    assert _state(hass, entry, "load_reason", POOL) == "no_budget"


async def test_grid_fill_after_15_minutes_without_the_forecast(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    # The forecast never arrives: after 15 minutes the plan made with what was learned is used.
    _at(freezer, 10)
    with patch(READ, return_value=None):
        entry = await _forecast_setup(
            hass, {"surplus": _profile(15, 300)}, hass_storage, cheap={10: 0.04},
            **{CONF_FORECAST_ENTRIES: ["forecast_1"]},
        )
        await _cycle(hass, entry, export=0)
        assert _state(hass, entry, "load_reason", POOL) == "no_budget"
        assert _objective(hass, entry, "objective_cost").attributes["provisional"] is True
        freezer.tick(timedelta(minutes=14))
        await _cycle(hass, entry, export=0)
        assert _state(hass, entry, "load_reason", POOL) == "no_budget"
        freezer.tick(timedelta(minutes=1))
        await _cycle(hass, entry, export=0)
    cost = _objective(hass, entry, "objective_cost").attributes
    assert cost["provisional"] is False and cost["surplus_source"] == "learned"
    assert _plan_hours(hass, entry) == [(0, 10)]
    assert _state(hass, entry, "load_reason", POOL) == "grid_fill"


async def test_without_forecast_entries_the_plan_is_never_provisional(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _at(freezer, 10)
    entry = await _forecast_setup(hass, None, hass_storage, cheap={10: 0.04})
    await _cycle(hass, entry, export=0)
    assert _objective(hass, entry, "objective_cost").attributes["provisional"] is False
    assert _state(hass, entry, "load_reason", POOL) == "grid_fill"


# The forecast factor learned while the forecast was read one hour early

FACTOR = {"2026-12-27": [9000.0, 8300.0], "2026-12-28": [7100.0, 6400.0]}


def _memory_0_15_1(**export: Any) -> dict[str, Any]:
    """What 0.15.1 saved: learned hours, a blocked load with its counters, a pending release, the factor."""
    now = dt_util.utcnow().timestamp()
    return {
        "active": False,
        "last_action": now - 600,
        "surplus": _profile(13, 1500),
        "base": _profile(13, 700),
        "grid": {"day": dt_util.now().date().isoformat(), "backup_switches": 2},
        "export": {
            "select": "free", "commanded": False,
            "pending": {"since": now - 60, "cause": "decision", "attempts": 1, "tried": now - 60},
            "factor": FACTOR, **export,
        },
        "loads": {_sid(POOL): {
            "managed": False, "switched_off": True, "today": dt_util.now().date().isoformat(), "on_today": 1800,
        }},
    }


def _nothing_else_lost(entry: MockConfigEntry) -> None:
    coordinator = entry.runtime_data
    assert coordinator.active is False
    assert coordinator.profile.expected(13) == 1500 and coordinator.base.expected(13) == 700
    assert coordinator.backup_switches == 2
    assert coordinator.export_select == "free" and coordinator.export_pending.cause == "decision"
    memory = coordinator.memory[_sid(POOL)]
    assert (memory.managed, memory.switched_off, memory.on_today) == (False, True, 1800)


@pytest.mark.parametrize("core", PERIOD_START_CORES)
async def test_the_factor_of_0_15_1_is_dropped_once_where_the_forecast_was_early(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], core: tuple[int, int]
) -> None:
    _at(freezer, 12)
    metrics = {"version": 1, "key": f"solarsplit.{ENTRY_ID}.metrics", "data": {"history": [{"date": "2026-12-27"}]}}
    hass_storage[f"solarsplit.{ENTRY_ID}.metrics"] = metrics
    with _core(*core):
        entry = await _forecast_setup(hass, _memory_0_15_1(), hass_storage)
        coordinator = entry.runtime_data
        assert coordinator.forecast_factor.days == {} and coordinator.forecast_factor.value == 1.0
        _nothing_else_lost(entry)
        assert coordinator.metrics.as_dict()["history"] == metrics["data"]["history"]
        # What is learned from now on is saved with the mark, and kept by the next restarts
        coordinator.forecast_factor.add("2026-12-29", 3000, 2800, 3600)
        learned = dict(coordinator.forecast_factor.days)
        for _ in range(2):
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done()
            assert hass_storage[f"solarsplit.{ENTRY_ID}"]["data"]["export"]["factor_aligned"] is True
            assert entry.runtime_data.forecast_factor.days == learned


@pytest.mark.parametrize("core", PERIOD_END_CORES)
async def test_the_factor_of_0_15_1_is_kept_where_the_forecast_was_right(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], core: tuple[int, int]
) -> None:
    _at(freezer, 12)
    with _core(*core):
        entry = await _forecast_setup(hass, _memory_0_15_1(), hass_storage)
    assert entry.runtime_data.forecast_factor.days == FACTOR
    _nothing_else_lost(entry)


@pytest.mark.parametrize("core", PERIOD_END_CORES + PERIOD_START_CORES)
async def test_a_factor_saved_with_the_mark_is_kept(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], core: tuple[int, int]
) -> None:
    _at(freezer, 12)
    with _core(*core):
        entry = await _forecast_setup(hass, _memory_0_15_1(factor_aligned=True), hass_storage)
    assert entry.runtime_data.forecast_factor.days == FACTOR
    _nothing_else_lost(entry)


# The forecast corrected hour by hour with the real production

LIMITED = "binary_sensor.export_limited"


def _learned_hours(hours: dict[int, tuple[float, float]], days: int = 4) -> dict[str, Any]:
    """A saved correction: the same (produced Wh, forecast Wh) at each hour on the last `days` days."""
    cells = [list(hours[h]) if h in hours else None for h in range(24)]
    today = dt_util.now().date()
    return {"days": {(today - timedelta(days=n)).isoformat(): cells for n in range(1, days + 1)}, "open": None}


async def _measure(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory, minutes: int, pv: float
) -> None:
    """Cycles every 2 minutes with that production."""
    for _ in range(minutes // 2):
        freezer.tick(timedelta(seconds=120))
        hass.states.async_set(PV, str(pv), {"unit_of_measurement": "W"})
        await _cycle(hass, entry, export=0)


async def test_the_shaded_hour_is_corrected_in_the_plan_and_nowhere_else(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    # 3000 Wh forecast at 12:00 and 13:00, but 12:00 is in the shade on every day seen
    # (1842 forecast, 243 produced): 396 Wh, less than the 900 W the house uses then.
    _at(freezer, 12)
    hass.states.async_set(PV, "400", {"unit_of_measurement": "W"})
    memory = {"base": _profile(12, 900), "correction": _learned_hours({12: (243, 1842)})}
    forecast = _wh({12: 3000, 13: 3000})
    with patch(READ, return_value=forecast):
        entry = await _forecast_setup(
            hass, memory, hass_storage, cheap={16: 0.04},
            **{CONF_FORECAST_ENTRIES: ["forecast_1"], CONF_PV_SENSOR: PV},
        )
        await _cycle(hass, entry, export=0)
    coordinator = entry.runtime_data
    assert coordinator.correction.factors[12] == pytest.approx(0.132, abs=1e-3)
    # The plan no longer counts on 12:00: the sun of 13:00 (2600 W with the default base load).
    assert _plan_hours(hass, entry) == [] and _plan_hours(hass, entry, grid=False) == [(0, 13)]
    hours = coordinator._surplus_forecast(dt_util.utcnow().timestamp())["hours"]
    assert hours[_local_hour(12)]["expected_w"] == 0 and hours[_local_hour(13)]["expected_w"] == 2600
    # The original forecast is kept, and the possible production and the forecast factor use it.
    assert coordinator.forecast == forecast
    assert coordinator.data.export.possible_w == 3000 and coordinator.data.export.factor == 1.0
    assert coordinator.forecast_factor.days == {}
    diagnostics = coordinator.diagnostics()["forecast_correction"]
    assert diagnostics["enabled"] is True
    assert diagnostics["hours"]["12"] == {
        "days": 4, "factor": pytest.approx(0.1319, abs=1e-4), "applied": True,
        "error_wh": pytest.approx(4 * 1599), "error_corrected_wh": pytest.approx(0, abs=1),
    }


async def test_with_the_option_off_the_plan_uses_the_original_forecast(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    async def plan_of(index: int, memory: dict[str, Any], **settings: Any) -> tuple[Any, Any]:
        _at(freezer, 12)
        hass.states.async_set(PV, "400", {"unit_of_measurement": "W"})
        with patch(READ, return_value=_wh({12: 3000, 13: 3000})):
            entry = await _forecast_setup(
                hass, memory, hass_storage, cheap={16: 0.04},
                **{CONF_FORECAST_ENTRIES: ["forecast_1"], CONF_PV_SENSOR: PV, **settings},
            )
            await _cycle(hass, entry, export=0)
        coordinator = entry.runtime_data
        result = (coordinator.plans, coordinator._surplus_forecast(dt_util.utcnow().timestamp()))
        assert await hass.config_entries.async_remove(entry.entry_id)
        await hass.async_block_till_done()
        return result

    base = {"base": _profile(12, 900)}
    learned = {**base, "correction": _learned_hours({12: (243, 1842)})}
    original = await plan_of(0, base)  # nothing learned: what 0.15.2 planned
    off = await plan_of(1, learned, forecast_correction=False)
    on = await plan_of(2, learned)
    assert off == original
    assert on != original
    assert [slot.start for slot in original[0][_sid(POOL)].slots] == [_wh_start(12)]  # the shaded hour


async def test_a_whole_free_hour_is_learned_and_a_limited_one_is_not(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _at(freezer, 11)
    hass.states.async_set(PV, "1500", {"unit_of_measurement": "W"})
    hass.states.async_set(LIMITED, "off")
    with patch(READ, return_value=_wh({11: 2000, 12: 2000, 13: 2000})):
        entry = await _forecast_setup(
            hass, None, hass_storage, forecast_correction=False,  # off: it still learns
            **{CONF_FORECAST_ENTRIES: ["forecast_1"], CONF_PV_SENSOR: PV, "zero_injection_entity": LIMITED},
        )
        coordinator = entry.runtime_data
        await _measure(hass, entry, freezer, 60, 1500)  # until 12:00
        today = dt_util.now().date().isoformat()
        produced, forecast = coordinator.correction.days[today][11]
        # Against the Wh of the hour (2000), not the power the forecast is interpolated to.
        assert forecast == 2000 and produced == pytest.approx(1500 * 58 / 60, abs=1)
        # From 12:00 the export is limited: the production is not the possible one.
        hass.states.async_set(LIMITED, "on")
        await _measure(hass, entry, freezer, 60, 300)
        assert coordinator.correction.days[today][12] is None
        # Half an hour limited, half free: measured in part, dropped.
        await _measure(hass, entry, freezer, 30, 300)
        hass.states.async_set(LIMITED, "off")
        await _measure(hass, entry, freezer, 32, 1500)
        assert coordinator.correction.days[today][13] is None
    # Saved, and back after a restart.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[f"solarsplit.{ENTRY_ID}"]["data"]["correction"]["days"][today][11] == [produced, 2000]
    assert entry.runtime_data.correction.days[today][11] == [produced, 2000]


async def test_the_plan_is_not_remade_within_the_hour_because_of_the_factors(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    # Three days learned at 11:00: the fourth one, today's, turns the correction on at 12:00.
    _at(freezer, 11)
    hass.states.async_set(PV, "1000", {"unit_of_measurement": "W"})
    memory = {"correction": _learned_hours({11: (1000, 2000)}, days=3)}
    with (
        patch(READ, return_value=_wh({h: 2000 for h in range(11, 17)})),
        patch("custom_components.solarsplit.coordinator.plan", wraps=plan) as planned,
    ):
        entry = await _forecast_setup(
            hass, memory, hass_storage, **{CONF_FORECAST_ENTRIES: ["forecast_1"], CONF_PV_SENSOR: PV}
        )
        coordinator = entry.runtime_data
        await _measure(hass, entry, freezer, 58, 1000)  # until 11:58
        assert planned.call_count == 1
        assert coordinator.correction.open["seconds"] > 3000  # learning all along, the factors still
        assert coordinator._plan_key[-1] == (1.0,) * 24
        await _measure(hass, entry, freezer, 2, 1000)  # 12:00: the hour closes
        assert planned.call_count == 2
        assert coordinator.correction.hours[11].applied
        assert coordinator._plan_key[-1][11] == pytest.approx(0.5, abs=0.01)
        await _measure(hass, entry, freezer, 30, 1000)
        assert planned.call_count == 2


async def test_a_memory_of_0_15_2_loads_and_starts_without_history(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any]
) -> None:
    _at(freezer, 12)
    with _core(2026, 10):
        entry = await _forecast_setup(hass, _memory_0_15_1(factor_aligned=True), hass_storage)
    coordinator = entry.runtime_data
    assert coordinator.correction.days == {} and coordinator.correction.open is None
    assert coordinator.correction.factors == (1.0,) * 24
    assert coordinator.forecast_factor.days == FACTOR
    _nothing_else_lost(entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[f"solarsplit.{ENTRY_ID}"]["version"] == 1
    assert hass_storage[f"solarsplit.{ENTRY_ID}"]["data"]["correction"] == {"days": {}, "open": None}
    _nothing_else_lost(entry)


# The hours without solar production count too, while the forecast gives them sun

DAWN = {8: 582, 9: 1842, 10: 2669}  # Wh the forecast gave on a real morning (2026-12-29)
LEARNING = {CONF_FORECAST_ENTRIES: ["forecast_1"], CONF_PV_SENSOR: PV}


@pytest.fixture
def read() -> Any:
    """The forecast read, patched for the whole test: it is read again as the hours go by."""
    with patch(READ, return_value={}) as mock:
        yield mock


async def _minutes(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory, minutes: int, pv: float | None
) -> None:
    """Cycles every minute with that production; None: the PV sensor is unavailable."""
    for _ in range(minutes):
        freezer.tick(timedelta(seconds=60))
        hass.states.async_set(PV, "unavailable" if pv is None else str(pv), {"unit_of_measurement": "W"})
        await _cycle(hass, entry, export=0)


async def _dawn_setup(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], read: Any, hour: int,
    memory: dict | None = None, pv: float = 0, forecast: dict[int, float] | None = None, **settings: Any,
) -> MockConfigEntry:
    # The production comes up from nothing: inside the band of the threshold (50 to 100 W)
    # it is still no production.
    _at(freezer, hour)
    hass.states.async_set(PV, str(pv), {"unit_of_measurement": "W"})
    read.return_value = _wh(DAWN if forecast is None else forecast)
    return await _forecast_setup(hass, memory, hass_storage, **(LEARNING | settings))


async def _shaded_nine(hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory) -> float:
    """09:00 to 10:00 as it was: under the threshold until 09:10, 280 W after; the Wh of the 59 minutes measured."""
    coordinator = entry.runtime_data
    await _minutes(hass, entry, freezer, 10, 60)
    assert coordinator.data.mode == MODE_NO_SOLAR and coordinator.solar is False
    assert coordinator.forecast_factor.days == {}  # the forecast factor still learns with sun only
    await _minutes(hass, entry, freezer, 50, 280)  # the cycle at 10:00 closes the hour
    assert coordinator.data.mode == MODE_NORMAL
    return (10 * 60 + 49 * 280) / 60


async def test_the_hour_of_dawn_counts_with_its_time_without_production(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], read: Any
) -> None:
    # 1842 Wh forecast from 09:00, and the production only passes the 100 W threshold at
    # 09:10: with the time without production left out, the hour was dropped every day.
    entry = await _dawn_setup(hass, freezer, hass_storage, read, 9)
    coordinator = entry.runtime_data
    wh = await _shaded_nine(hass, entry, freezer)
    produced, forecast = coordinator.correction.days[dt_util.now().date().isoformat()][9]
    assert forecast == 1842 and produced == pytest.approx(wh, abs=0.1)
    assert produced / forecast == pytest.approx(0.13, abs=0.005)
    # The forecast factor has only the 50 minutes with sun.
    assert sum(coordinator.forecast_factor.days[coordinator._today]) > 0


async def test_a_whole_hour_under_the_threshold_counts_and_the_forecast_factor_does_not_move(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], read: Any
) -> None:
    entry = await _dawn_setup(hass, freezer, hass_storage, read, 8)
    coordinator = entry.runtime_data
    await _minutes(hass, entry, freezer, 60, 52)
    assert coordinator.data.mode == MODE_NO_SOLAR
    assert coordinator.correction.days[dt_util.now().date().isoformat()][8] == [pytest.approx(52 * 59 / 60, abs=0.1), 582]
    assert coordinator.forecast_factor.days == {} and coordinator.forecast_factor.value == 1.0
    assert coordinator.data.export.factor == 1.0


async def test_four_shaded_dawns_correct_the_hour_in_the_plan(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], read: Any
) -> None:
    # Three days learned at 09:00 (243 Wh of 1842) and today's, measured through the time without production.
    memory = {"correction": _learned_hours({9: (243, 1842)}, days=3)}
    entry = await _dawn_setup(hass, freezer, hass_storage, read, 9, memory)
    coordinator = entry.runtime_data
    assert coordinator.correction.factors[9] == 1.0
    await _shaded_nine(hass, entry, freezer)
    info = coordinator.correction.hours[9]
    assert info.days == 4 and info.applied and info.factor == pytest.approx(0.13, abs=0.005)
    assert coordinator._plan_key[-1][9] == pytest.approx(0.13, abs=0.005)
    start = _wh_start(9)
    assert coordinator._planning_forecast()[start] == pytest.approx(1842 * info.factor)
    assert coordinator.forecast[start] == 1842  # the original forecast is kept


@pytest.mark.parametrize("forecast", [{9: 1842}, {3: 0, 9: 1842}])
async def test_at_night_nothing_is_kept(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], read: Any, forecast: dict[int, float]
) -> None:
    # The forecast does not list 03:00, or gives it nothing; the inverter draws a few W.
    entry = await _dawn_setup(hass, freezer, hass_storage, read, 3, pv=-5, forecast=forecast)
    coordinator = entry.runtime_data
    await _minutes(hass, entry, freezer, 61, -5)
    assert coordinator.data.mode == MODE_NO_SOLAR
    assert coordinator.correction.days == {} and coordinator.correction.open is None


async def test_without_production_a_missing_reading_is_not_0_w(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], read: Any
) -> None:
    entry = await _dawn_setup(hass, freezer, hass_storage, read, 8)
    coordinator = entry.runtime_data
    await _minutes(hass, entry, freezer, 20, 52)
    await _minutes(hass, entry, freezer, 8, None)  # more than 10 % of the hour
    await _minutes(hass, entry, freezer, 31, 52)
    # A reading below zero (the inverter at rest) is a valid one: 0 W, and the hour counts.
    await _minutes(hass, entry, freezer, 61, -5)
    assert coordinator.correction.days[dt_util.now().date().isoformat()][8] is None
    assert coordinator.correction.days[dt_util.now().date().isoformat()][9] == [0, 1842]


@pytest.mark.parametrize("case", ["limited", "unconfirmed", "maintenance"])
async def test_without_production_a_limited_unconfirmed_or_maintenance_hour_does_not_count(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], read: Any, case: str
) -> None:
    confirm, maintenance, limit = "binary_sensor.inverter_export_limit", "input_boolean.maintenance", "switch.export_limit"
    settings: dict[str, Any] = {
        "limited": {"zero_injection_entity": LIMITED},
        # Manage mode with the price above zero: SolarSplit leaves the export free, the inverter does not show it.
        "unconfirmed": {
            "shadow": False, CONF_EXPORT_MODE: EXPORT_MODE_MANAGE, CONF_SELL_PRICE_SENSOR: SELL,
            CONF_EXPORT_SWITCH: limit, CONF_EXPORT_CONFIRM_ENTITY: confirm, CONF_EXPORT_CONFIRM_FREE: "off",
        },
        "maintenance": {CONF_MAINTENANCE_ENTITY: maintenance},
    }[case]
    blocker = {"limited": LIMITED, "unconfirmed": confirm, "maintenance": maintenance}[case]
    hass.states.async_set(blocker, "on")
    hass.states.async_set(limit, "off")
    entry = await _dawn_setup(hass, freezer, hass_storage, read, 8, **settings)
    coordinator = entry.runtime_data
    await _minutes(hass, entry, freezer, 60, 52)
    assert coordinator.solar is False
    assert coordinator.correction.days == {} and coordinator.correction.open is None
    # Once nothing may hold the production back, the next hour counts.
    hass.states.async_set(blocker, "off")
    await _minutes(hass, entry, freezer, 60, 52)
    if case != "maintenance":  # its margin still runs after the entity goes off
        assert coordinator.correction.days[dt_util.now().date().isoformat()][9] is not None


async def test_a_memory_of_0_16_0_with_history_loads_and_keeps_adding_days(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, hass_storage: dict[str, Any], read: Any
) -> None:
    saved = _learned_hours({10: (2053, 2669), 11: (3069, 3148)}, days=3)
    saved["open"] = None
    entry = await _dawn_setup(hass, freezer, hass_storage, read, 8, {"correction": saved})
    coordinator = entry.runtime_data
    assert coordinator.correction.days == saved["days"]
    assert coordinator.correction.hours[10].days == 3 and coordinator.correction.hours[8].days == 0
    await _minutes(hass, entry, freezer, 60, 52)
    today = dt_util.now().date().isoformat()
    assert coordinator.correction.hours[8].days == 1 and coordinator.correction.hours[10].days == 3
    assert {day: cells for day, cells in coordinator.correction.days.items() if day != today} == saved["days"]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    stored = hass_storage[f"solarsplit.{ENTRY_ID}"]
    assert stored["version"] == 1 and len(stored["data"]["correction"]["days"]) == 4
    assert stored["data"]["correction"]["days"][today][8] == [pytest.approx(52 * 59 / 60, abs=0.1), 582]
