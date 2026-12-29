"""The metrics without Home Assistant: energy per cycle, avoidable spill, objectives, day change, the line."""

import json
from dataclasses import replace
from typing import Any

import pytest

from custom_components.solarsplit.engine import (
    EngineConfig,
    GridFeed,
    LoadKind,
    LoadState,
    Measurements,
    Reason,
    Regulator,
    decide,
)
from custom_components.solarsplit.metrics import (
    EXCLUDED_NOT_AVAILABLE,
    EXCLUDED_UNMANAGED,
    GRID_CAUSES,
    HISTORY_DAYS,
    OBJECTIVE_HOURS,
    OBJECTIVE_REQUEST,
    OBJECTIVE_URGENCY,
    SLOTS_PER_DAY,
    SPILL_CAUSES,
    CycleSample,
    LoadSample,
    Metrics,
    ObjectiveSample,
    day_score,
    grid_split,
    load_samples,
    solar_use,
    spill_shares,
    spill_split,
)

CFG = EngineConfig(safety_margin=100, on_margin=100, import_tolerance=150, settle_time=30)
DAY = "2026-12-14"
NOON = 12 * 60  # minutes after midnight


def run(
    metrics: Metrics, minutes: int, *loads: LoadSample, export: float | None = 0, imp: float | None = 0,
    start: int = NOON, day: str = DAY, **extra: Any,
) -> None:
    """One cycle per minute for `minutes`, all with the same readings."""
    for minute in range(start, start + minutes):
        metrics.record(CycleSample(
            time=minute * 60.0, day=day, slot=minute // 5, elapsed=60, export_w=export, import_w=imp,
            **{"solar": True, "maintenance": False, "safety_margin": 100, **extra},
            loads=loads,
        ))


def heater(power: float = 1000, room: float = 0, **extra: Any) -> LoadSample:
    return LoadSample(id="heater", name="Water heater", order=(2,), power_w=power, managed=True, room_w=room, **extra)


def pump(power: float = 0, **extra: Any) -> LoadSample:
    return LoadSample(id="pump", name="Pool pump", order=(1,), power_w=power, **extra)


# ----------------------------------------------------------------------
# Energy per cycle
# ----------------------------------------------------------------------


def test_everything_used() -> None:
    m = Metrics()
    run(m, 60, heater(1000))
    assert m.day.solar_used == pytest.approx(1.0)
    assert m.day.grid_with_sun == m.day.spill_total == m.day.spill_avoidable == 0
    assert m.solar_use == 1.0
    assert m.day.loads["heater"].solar_kwh == pytest.approx(1.0)


def test_import_is_charged_to_the_managed_loads_first() -> None:
    m = Metrics()
    run(m, 60, heater(1000), imp=300)
    assert m.day.solar_used == pytest.approx(0.7)
    assert m.day.grid_with_sun == pytest.approx(0.3)
    run(m, 60, heater(1000), imp=1500, start=NOON + 60)  # the house draws more than the loads: all grid
    assert m.day.solar_used == pytest.approx(0.7)
    assert m.day.grid_with_sun == pytest.approx(1.3)


def test_solar_energy_is_shared_in_proportion_to_each_load() -> None:
    m = Metrics()
    run(m, 60, heater(1500), pump(500, managed=True), imp=400)
    assert m.day.solar_used == pytest.approx(1.6)
    assert m.day.loads["heater"].solar_kwh == pytest.approx(1.2)
    assert m.day.loads["pump"].solar_kwh == pytest.approx(0.4)


def test_avoidable_spill_is_the_export_up_to_the_room_of_the_loads() -> None:
    m = Metrics()
    run(m, 60, heater(1000, room=600), export=400)
    assert m.day.spill_avoidable == pytest.approx(0.4)
    run(m, 60, heater(1000, room=600), export=900, start=NOON + 60)  # more than it could take
    assert m.day.spill_avoidable == pytest.approx(1.0)
    assert m.day.spill_total == pytest.approx(1.3)
    assert m.solar_use == pytest.approx(2.0 / 3.0)


def test_export_within_the_safety_margin_is_not_avoidable() -> None:
    m = Metrics()
    run(m, 60, heater(1000, room=600), export=80)
    assert m.day.spill_total == pytest.approx(0.08) and m.day.spill_avoidable == 0
    assert m.solar_use == 1.0


def test_spill_with_everything_full_is_not_avoidable() -> None:
    m = Metrics()
    run(m, 60, heater(0), pump(530, managed=True), export=2000)
    assert m.day.spill_total == pytest.approx(2.0)
    assert m.day.spill_avoidable == 0 and m.day.spill_while_blocked == 0
    assert m.solar_use == 1.0


def test_spill_while_a_load_is_blocked_is_avoidable_and_also_counted_apart() -> None:
    m = Metrics()
    run(m, 60, heater(0), pump(0, blocked_w=530, blocked_need_w=730), export=2000)
    assert m.day.spill_while_blocked == pytest.approx(0.53)
    assert m.day.spill_avoidable == pytest.approx(0.53)  # the block is SolarSplit's own: it is its spill
    assert m.solar_use == 0
    assert m.line(DAY)[NOON // 5]["avoidable_spill"] == 530
    run(m, 60, heater(0), pump(0, blocked_w=530, blocked_need_w=730), export=600, start=NOON + 60)
    assert m.day.spill_avoidable == pytest.approx(0.53)  # not enough export to have started it
    # With a load that was free too, the blocked part is only its own.
    run(m, 60, heater(1000, room=600), pump(0, blocked_w=530, blocked_need_w=730), export=2000, start=NOON + 120)
    assert m.day.spill_avoidable == pytest.approx(0.53 + 1.13)
    assert m.day.spill_while_blocked == pytest.approx(1.06)


def test_a_manual_load_is_not_a_managed_load() -> None:
    m = Metrics()
    run(m, 60, pump(530, managed=False), export=1000)
    assert m.day.solar_used == 0 and m.day.spill_avoidable == 0
    assert m.day.spill_total == pytest.approx(1.0)
    assert m.solar_use is None  # nothing used and nothing avoidable: unknown, not 100 %


def test_nothing_is_measured_without_solar_production() -> None:
    m = Metrics()
    run(m, 60, heater(1000, room=600), export=400, solar=False)
    assert m.day.solar_used == m.day.spill_total == m.day.measured_s == 0
    assert m.line(DAY)[NOON // 5]["export"] == 400  # the line still shows the day


def test_nothing_is_measured_in_a_maintenance_window() -> None:
    m = Metrics()
    run(m, 60, heater(1000, room=600), export=400, maintenance=True)
    assert m.day.solar_used == m.day.spill_total == 0
    assert m.line(DAY) == []


def test_nothing_is_measured_while_the_grid_is_unknown() -> None:
    m = Metrics()
    run(m, 60, heater(1000), export=None, imp=None)
    assert m.day.solar_used == 0 and m.line(DAY) == []


def test_production_and_savings() -> None:
    m = Metrics()
    run(m, 60, heater(1000))
    assert m.day.production is None and m.day.savings is None  # no PV sensor, no prices: unknown, not 0
    run(m, 60, heater(1000), start=NOON + 60, pv_w=3000, price=0.15)
    assert m.day.production == pytest.approx(3.0)
    assert m.day.savings == pytest.approx(0.15)
    run(m, 60, heater(1000), start=NOON + 120, imp=1000, pv_w=0, price=0.25)  # all from the grid: nothing saved
    assert m.day.savings == pytest.approx(0.15)


def test_a_restart_in_the_middle_of_the_day_keeps_the_totals() -> None:
    m = Metrics()
    run(m, 30, heater(1000, room=600), export=400, pv_w=2000, price=0.2)
    saved = json.loads(json.dumps(m.as_dict()))
    again = Metrics()
    again.restore(saved)
    assert again.summary() == m.summary()
    assert again.line(DAY) == m.line(DAY)
    run(again, 30, heater(1000, room=600), export=400, pv_w=2000, price=0.2, start=NOON + 30)
    assert again.day.solar_used == pytest.approx(1.0)
    assert again.day.spill_avoidable == pytest.approx(0.4)
    assert again.day.production == pytest.approx(2.0)
    assert again.day.savings == pytest.approx(0.2)


def test_the_day_change_resets_the_totals_and_keeps_a_summary() -> None:
    m = Metrics()
    run(m, 60, heater(1000, room=600), export=400)
    run(m, 30, heater(1000), day="2026-12-15", start=NOON)
    assert m.day.date == "2026-12-15"
    assert m.day.solar_used == pytest.approx(0.5) and m.day.spill_avoidable == 0
    (yesterday,) = m.history
    assert yesterday["date"] == DAY
    assert yesterday["solar_used"] == 1.0 and yesterday["spill_avoidable"] == 0.4
    assert yesterday["solar_use"] == 71.4
    assert yesterday["loads"]["Water heater"]["solar_kwh"] == 1.0
    assert m.average("solar_use") == 71.4
    assert m.summary_of(DAY) == yesterday and m.summary_of("2026-12-15") == m.summary()


def test_a_day_closed_after_a_restart_goes_to_the_history() -> None:
    m = Metrics()
    run(m, 60, heater(1000))
    again = Metrics()
    again.restore(json.loads(json.dumps(m.as_dict())))
    run(again, 1, heater(1000), day="2026-12-16")  # Home Assistant was stopped over two midnights
    assert [day["date"] for day in again.history] == [DAY]
    assert again.day.solar_used == pytest.approx(1 / 60)


def test_the_history_keeps_seven_days_and_the_line_two() -> None:
    m = Metrics()
    for n in range(1, 11):
        run(m, 5, heater(1000), day=f"2026-12-{n:02d}")
    assert [day["date"] for day in m.history] == [f"2026-12-{n:02d}" for n in range(3, 3 + HISTORY_DAYS)]
    assert sorted(m.lines) == ["2026-12-09", "2026-12-10"]
    assert m.line("2026-12-08") == [] and m.summary_of("2026-12-08") is not None


# ----------------------------------------------------------------------
# What the engine decided: which spill was avoidable
# ----------------------------------------------------------------------


def _relay(**extra: Any) -> LoadState:
    return LoadState(id="pump", priority=1, nominal_w=530, is_on=False, **extra)


def _regulable(power: float = 800, **extra: Any) -> LoadState:
    return LoadState(
        id="heater", priority=2, nominal_w=1600, is_on=True, actual_w=power, kind=LoadKind.REGULABLE,
        regulator=Regulator(auto=True, current=1600, minimum=0, maximum=1600), **extra,
    )


def _split(export: float, *states: LoadState, now: float = 1000.0, **kwargs: Any) -> tuple[dict, float, float]:
    """Run the engine over a cycle and return each load's reason and the W avoidable and blocked."""
    decision = decide(now, Measurements(export, 0), list(states), CFG, **kwargs)
    samples = load_samples(list(states), decision, CFG)
    assert [sample.id for sample in samples] == [state.id for state in states]
    return {s.id: str(decision.reasons.get(s.id, decision.reason)) for s in states}, *spill_split(export, samples, 100)


def test_a_relay_held_by_its_own_timing_makes_the_spill_avoidable() -> None:
    reasons, avoidable, blocked = _split(1000, _relay(on_delay=60))
    assert reasons["pump"] == "on_delay" and (avoidable, blocked) == (530, 0)
    reasons, avoidable, _ = _split(1000, _relay(min_off=300, last_change=900.0))
    assert reasons["pump"] == "min_off_time" and avoidable == 530
    # The settle time after another change holds it too.
    decision = decide(1000.0, Measurements(1000, 0), [_relay()], CFG, last_action=990.0)
    assert decision.reason == "settling"
    assert spill_split(1000, load_samples([_relay()], decision, CFG), 100) == (530, 0)


def test_no_budget_is_only_avoidable_when_the_export_covered_the_load() -> None:
    reasons, avoidable, _ = _split(600, _relay())
    assert reasons["pump"] == "no_budget" and avoidable == 0  # 530 W and the margins do not fit in 600 W
    # A relay waiting for the one before it, with export that covers it.
    first = replace(_relay(), id="ac", priority=1, nominal_w=2000)
    second = replace(_relay(no_skip=True), priority=2)
    reasons, avoidable, _ = _split(900, first, second)
    assert reasons == {"ac": "no_budget", "pump": "waiting_higher"} and avoidable == 530


@pytest.mark.parametrize(("extra", "reason"), [
    ({"manual": True}, "manual"),
    ({"managed": False}, "unmanaged"),
    ({"available": False}, "unavailable"),
    ({"eligible": False}, "not_eligible"),
    ({"hours_today": 3.0, "target_hours": 3.0}, "target_reached"),
    ({"in_season": False}, "out_of_season"),
    ({"on_demand": True, "request": False}, "waiting_request"),
    ({"global_ok": False}, "global_condition"),
])
def test_what_is_outside_solarsplit_s_control_is_not_avoidable(extra: dict, reason: str) -> None:
    reasons, avoidable, blocked = _split(3000, _relay(**extra))
    assert reasons["pump"] == reason and (avoidable, blocked) == (0, 0)


def test_paused_or_zero_injection_is_not_avoidable() -> None:
    _, avoidable, blocked = _split(3000, _relay(), _regulable(), active=False)
    assert (avoidable, blocked) == (0, 0)


def test_a_blocked_relay_is_counted_apart() -> None:
    reasons, avoidable, blocked = _split(3000, _relay(switched_off=True))
    assert reasons["pump"] == "switched_off" and (avoidable, blocked) == (0, 530)
    # Blocked, but it had nothing left to do today: nothing was lost with it.
    _, _, blocked = _split(3000, _relay(switched_off=True, hours_today=3.0, target_hours=3.0))
    assert blocked == 0


def test_a_regulable_load_has_room_until_it_is_saturated() -> None:
    reasons, avoidable, _ = _split(500, _regulable(800))
    assert reasons["heater"] == "full_power" and avoidable == 500  # 800 W of room: all the export
    _, avoidable, _ = _split(1200, _regulable(800))
    assert avoidable == 800
    # The thermostat cut it (the peer says the tank takes no heat): saturated, nothing avoidable.
    _, avoidable, _ = _split(1200, _regulable(0, accepts=False))
    assert avoidable == 0
    # Saturated as seen in the surplus, for the saturation time already.
    _, avoidable, _ = _split(1200, _regulable(0, saturated_since=900.0))
    assert avoidable == 0
    # Its element takes 1200 W at the most: only 400 W of room.
    _, avoidable, _ = _split(1200, _regulable(800, rated_w=1200))
    assert avoidable == 400
    # Outside its automatic mode it is not SolarSplit's.
    external = replace(_regulable(800), regulator=Regulator(auto=False, current=1600, minimum=0, maximum=1600))
    reasons, avoidable, _ = _split(1200, external)
    assert reasons["heater"] == "external" and avoidable == 0


def test_a_grid_feed_load_has_room_from_its_minimum() -> None:
    charger = LoadState(
        id="charger", priority=4, nominal_w=3680, is_on=False, actual_w=0, kind=LoadKind.GRID_FEED,
        feed=GridFeed(1380, 3680),
    )
    _, avoidable, _ = _split(1000, charger)
    assert avoidable == 0  # below the 6 A it needs to start
    _, avoidable, _ = _split(2000, charger)
    assert avoidable == 2000
    _, avoidable, _ = _split(2000, replace(charger, eligible=False))  # the car is not plugged in
    assert avoidable == 0


def test_the_spill_goes_to_the_loads_in_priority_order() -> None:
    loads = [
        LoadSample(id="heater", order=(2,), room_w=600),
        LoadSample(id="pump", order=(1,), room_w=530, need_w=730),
        LoadSample(id="ac", order=(3,), blocked_w=900, blocked_need_w=1100),
    ]
    assert spill_split(700, loads, 100) == (600, 0)  # the pump cannot start with 700 W: the heater takes 600
    assert spill_split(1000, loads, 100) == (1000, 0)  # the pump first, the heater the other 470
    assert spill_split(2500, loads, 100) == (1130, 900)  # what is left covers the blocked one
    assert spill_split(100, loads, 100) == (0, 0)


# ----------------------------------------------------------------------
# Objectives
# ----------------------------------------------------------------------


def hours(done: float | None, minimum: float | None = 2, deadline: float = 20 * 3600, **extra: Any) -> LoadSample:
    return pump(objective=ObjectiveSample(
        OBJECTIVE_HOURS, key="day-1", done=done, minimum=minimum, deadline=deadline, **extra,
    ))


def test_minimum_hours_met_count_for_a_load_that_was_never_managed() -> None:
    """A pump run by a boost all day, its Manage switch off: its hours come from its own sensor."""
    m = Metrics()
    run(m, 1, hours(1.0, excluded=EXCLUDED_UNMANAGED))
    # Not met yet and never SolarSplit's: left out, and the breakdown says why.
    assert m.objectives["pump"] == {
        "type": "hours", "value": 0.5, "counted": False, "excluded": "unmanaged", "blocked": False, "final": False,
    }
    assert m.objectives_met is None
    run(m, 1, hours(2.4, excluded=EXCLUDED_UNMANAGED))
    assert m.objectives["pump"] == {
        "type": "hours", "value": 1.0, "counted": True, "excluded": "unmanaged", "blocked": False, "final": False,
    }
    assert m.objectives_met == 1.0
    # Closed at the deadline as met, still excluded.
    run(m, 1, hours(2.4, excluded=EXCLUDED_UNMANAGED), start=20 * 60)
    assert m.objectives["pump"]["final"] is True and m.objectives["pump"]["counted"] is True
    assert m.objectives_met == 1.0


def urgency(active: bool, **extra: Any) -> LoadSample:
    return heater(objective=ObjectiveSample(OBJECTIVE_URGENCY, active=active, **extra))


def request(active: bool, held: bool = False, **extra: Any) -> LoadSample:
    return LoadSample(
        id="ac", name="Living room", order=(3,), power_w=0,
        objective=ObjectiveSample(OBJECTIVE_REQUEST, active=active, held=held, **extra),
    )


def test_hours_done_over_the_minimum_capped_at_100() -> None:
    m = Metrics()
    run(m, 1, hours(1.0))
    assert m.objectives_met == 0.5
    assert m.objectives["pump"] == {
        "type": "hours", "value": 0.5, "counted": True, "excluded": None, "blocked": False, "final": False,
    }
    run(m, 1, hours(3.0))
    assert m.objectives_met == 1.0
    run(m, 1, hours(0.0))
    assert m.objectives_met == 0.0


def test_hours_are_final_once_the_deadline_has_passed() -> None:
    m = Metrics()
    run(m, 1, hours(1.0), start=19 * 60)
    assert m.objectives["pump"]["final"] is False
    run(m, 1, hours(1.2), start=20 * 60)  # 20:00: the deadline
    assert m.objectives["pump"]["value"] == 0.6 and m.objectives["pump"]["final"] is True
    run(m, 1, hours(2.0), start=21 * 60)  # hours made after the deadline do not change the result
    assert m.objectives_met == 0.6
    # It survives a restart, and ends with the objective's day.
    again = Metrics()
    again.restore(json.loads(json.dumps(m.as_dict())))
    run(again, 1, hours(2.0), start=22 * 60)
    assert again.objectives_met == 0.6
    other = pump(objective=ObjectiveSample(OBJECTIVE_HOURS, key="day-2", done=0.5, minimum=2, deadline=44 * 3600))
    run(again, 1, other, day="2026-12-15", start=60)
    assert again.objectives_met == 0.25 and again.objectives["pump"]["final"] is False


def _day_two(done: float, deadline: float) -> LoadSample:
    """The pump on the second day (it starts at 24 h), as its hours and deadline entities show it."""
    return pump(objective=ObjectiveSample(
        OBJECTIVE_HOURS, key="day-2", start=24 * 3600, done=done, minimum=2, deadline=deadline,
    ))


def test_a_closed_objective_does_not_pass_to_the_next_day() -> None:
    """A real night: the hours and deadline entities moved on to the new day 11 s after midnight."""
    m = Metrics()
    first = {"key": "day-1", "start": 0.0, "minimum": 2, "deadline": 17 * 3600}
    run(m, 1, pump(objective=ObjectiveSample(OBJECTIVE_HOURS, done=2.769, **first)), start=17 * 60)
    assert m.objectives["pump"]["value"] == 1.0 and m.objectives["pump"]["final"] is True
    # 00:00, the new day: both entities still show yesterday (2.769 h, deadline yesterday at 17:00).
    run(m, 1, _day_two(2.769, 17 * 3600), day="2026-12-15", start=24 * 60)
    assert m.objectives["pump"] == {
        "type": "hours", "value": None, "counted": False, "excluded": None, "blocked": False, "final": False,
    }
    assert m.final == {} and m.objectives_met is None
    # They move on; at 11:00 the objective is open at 0 %.
    run(m, 1, _day_two(0.0, 41 * 3600), day="2026-12-15", start=35 * 60)
    assert m.objectives["pump"] == {
        "type": "hours", "value": 0.0, "counted": True, "excluded": None, "blocked": False, "final": False,
    }
    assert m.objectives_met == 0.0
    # It is closed by its own deadline, with the hours of its own day.
    run(m, 1, _day_two(0.5, 41 * 3600), day="2026-12-15", start=41 * 60)
    assert m.objectives["pump"]["value"] == 0.25 and m.objectives["pump"]["final"] is True
    (day,) = m.history
    assert day["date"] == DAY and day["objectives_met"] == 100.0


def test_an_objective_closed_before_its_deadline_is_open_again() -> None:
    """Saved by 0.12.0 on such a night: closed at 100 % under today's key, with the deadline still to come."""
    m = Metrics()
    m.restore({
        "day": {"date": "2026-12-15", "sun": True, "loads": {"pump": {"counted": True}}},
        "objectives": {"pump": {
            "type": "hours", "value": 1.0, "counted": True, "excluded": None, "blocked": False, "final": True,
        }},
        "final": {"pump": {"key": "day-2", "value": 1.0, "excluded": None, "blocked": False, "counted": True}},
    }, "2026-12-15")
    run(m, 1, _day_two(0.0, 41 * 3600), day="2026-12-15", start=35 * 60)
    assert m.objectives["pump"]["value"] == 0.0 and m.objectives["pump"]["final"] is False
    assert m.final == {}
    # A result closed by a deadline that has passed stays, also while its entity cannot be read.
    run(m, 1, _day_two(0.5, 41 * 3600), day="2026-12-15", start=41 * 60)
    unreadable = pump(objective=ObjectiveSample(
        OBJECTIVE_HOURS, key="day-2", start=24 * 3600, done=2.0, minimum=2, deadline=None,
    ))
    run(m, 1, unreadable, day="2026-12-15", start=42 * 60)
    assert m.objectives["pump"]["value"] == 0.25 and m.objectives["pump"]["final"] is True


def test_a_day_restored_on_another_date_goes_to_the_history() -> None:
    m = Metrics()
    run(m, 60, heater(1000), hours(2.5), start=20 * 60)
    assert m.objectives["pump"]["final"] is True
    saved = json.loads(json.dumps(m.as_dict()))
    # Home Assistant was stopped across midnight: nothing of that day is today's, before any cycle.
    again = Metrics()
    again.restore(saved, "2026-12-15")
    assert again.day.date == "2026-12-15" and again.day.solar_used == 0 and again.day.loads == {}
    assert again.objectives == {} and again.objectives_met is None and again.day_score is None
    (day,) = again.history
    assert day["date"] == DAY and day["solar_used"] == 1.0 and day["objectives_met"] == 100.0
    assert again.summary_of(DAY) == day and DAY in again.lines
    # The same date: the day goes on.
    same = Metrics()
    same.restore(saved, DAY)
    assert same.day.solar_used == pytest.approx(1.0) and same.history == []
    assert same.objectives["pump"]["final"] is True


def test_a_load_without_a_minimum_today_has_no_objective() -> None:
    m = Metrics()
    run(m, 1, hours(1.0, minimum=0))
    assert m.objectives == {} and m.objectives_met is None
    run(m, 1, hours(1.0, minimum=None))  # its entity cannot be read
    assert m.objectives_met is None
    run(m, 1, hours(None))  # nor the hours done
    assert m.objectives_met is None and m.objectives["pump"]["counted"] is False


def test_urgency_is_the_share_of_the_time_with_sun_out_of_urgency() -> None:
    m = Metrics()
    run(m, 45, urgency(False))
    run(m, 15, urgency(True), start=NOON + 45)
    assert m.objectives_met == 0.75
    run(m, 60, urgency(True), start=NOON + 60, solar=False)  # urgent at night: not its business
    assert m.objectives_met == 0.75
    assert m.objectives["heater"]["type"] == "urgency"


def test_a_heater_without_a_source_of_urgency_does_not_count() -> None:
    m = Metrics()
    run(m, 60, heater(1000))
    assert m.objectives_met is None
    assert m.summary()["objectives_met"] is None and m.summary()["day_score"] == 100.0


def test_requests_kept_over_requests_with_sun() -> None:
    m = Metrics()
    run(m, 60, request(False))
    assert m.objectives_met is None and m.objectives["ac"]["counted"] is False  # no request today
    run(m, 30, request(True, held=True), start=NOON + 60)
    run(m, 10, request(True, held=False), start=NOON + 90)  # switched off for lack of surplus
    assert m.objectives_met == 0.75
    run(m, 60, request(True, held=False), start=NOON + 100, solar=False)  # requested at night
    assert m.objectives_met == 0.75


@pytest.mark.parametrize("load", [
    hours(0.0, excluded=EXCLUDED_UNMANAGED), urgency(True, excluded=EXCLUDED_UNMANAGED),
    request(True, excluded=EXCLUDED_UNMANAGED),
])
def test_an_excluded_load_does_not_count(load: LoadSample) -> None:
    m = Metrics()
    run(m, 60, load)
    assert m.objectives_met is None
    assert m.objectives[load.id]["counted"] is False and m.objectives[load.id]["excluded"] == "unmanaged"
    assert m.summary()["loads"][load.name]["objective"]["excluded"] == "unmanaged"


def test_a_blocked_load_counts_with_what_it_has_done() -> None:
    m = Metrics()
    run(m, 60, hours(0.5, blocked=True), urgency(False))
    assert m.objectives["pump"] == {
        "type": "hours", "value": 0.25, "counted": True, "excluded": None, "blocked": True, "final": False,
    }
    assert m.objectives_met == pytest.approx((0.25 + 1.0) / 2)
    run(m, 1, hours(0.5, blocked=True), start=20 * 60)  # the deadline passes with the load still blocked
    assert m.objectives["pump"]["final"] is True and m.objectives["pump"]["blocked"] is True
    assert m.summary()["loads"]["Pool pump"]["objective"]["blocked"] is True


# 14 December, a sunny winter day: the W exported in every 5 minutes from 10:00 to 16:00, and
# what the water heater drew from 11:00 to 12:10, from the meters. 17.0 kWh of production.
EXPORTED = [
    157, 375, 648, 847, 1205, 1476, 1570, 1613, 1671, 1680, 1686, 1746,  # 10:00
    497, 255, 352, 410, 442, 451, 474, 525, 539, 471, 525, 548,  # 11:00: the heater takes the surplus
    357, 539, 1048, 173, 163, 437, 2117, 848, 1205, 119, 989, 2058,  # 12:00: its thermostat cuts at 12:10
    1979, 1974, 1953, 1882, 1691, 1920, 1933, 1934, 1893, 1858, 1757, 1594,  # 13:00
    1658, 1620, 1584, 1569, 1511, 1470, 1409, 1358, 1297, 1233, 1178, 1044,  # 14:00
    996, 892, 825, 763, 728, 664, 608, 528, 404, 336, 283, 0,  # 15:00
]
HEATER = [1263, 1571, 1557, 1564, 1558, 1554, 1567, 1570, 1567, 1572, 1580, 1585, 1542, 1539]


def test_a_day_with_a_load_blocked_is_a_bad_day() -> None:
    """That day the pool pump (530 W, a 2 h minimum by 17:00) was blocked by an external switch-off all day.

    The heater was outside its automatic mode until 11:00 (not SolarSplit's), took the
    surplus for 70 minutes and was full afterwards. With the pump free, 1.9 of the
    6.4 kWh exported would have been used: that, and its hours not made, must show.
    """
    m = Metrics()
    blocked = ObjectiveSample(
        OBJECTIVE_HOURS, blocked=True, key="day", done=0.0, minimum=2, deadline=17 * 3600,
    )
    for index in range(9 * 12, 17 * 12 + 4):  # production from 09:00 to 17:20
        export = EXPORTED[index - 120] if 0 <= index - 120 < len(EXPORTED) else 0
        drawn = HEATER[index - 132] if 0 <= index - 132 < len(HEATER) else 0
        run(
            m, 5, heater(drawn), pump(0, blocked_w=530, blocked_need_w=730, objective=blocked),
            export=export, start=index * 5, pv_w=2040,
        )
    day = m.summary()
    assert day["production"] == pytest.approx(17.0)
    assert day["spill_total"] == pytest.approx(6.4, abs=0.05)
    assert day["solar_used"] == pytest.approx(1.8, abs=0.01)
    assert day["spill_avoidable"] == day["spill_while_blocked"] == pytest.approx(1.9, abs=0.01)
    assert day["solar_use"] == pytest.approx(48.7, abs=0.2)
    assert day["objectives_met"] == 0.0
    assert day["loads"]["Pool pump"]["objective"] == {
        "type": "hours", "value": 0.0, "counted": True, "excluded": None, "blocked": True, "final": True,
    }
    assert day["day_score"] == pytest.approx(29.2, abs=0.2)
    # With the rules of 0.10.0 the same day read 100 % of solar use and no objective at all.


def test_nothing_is_scored_before_the_first_solar_production() -> None:
    m = Metrics()
    run(m, 60, hours(0.0), urgency(False), start=60, solar=False, imp=400)  # 01:00
    assert m.objectives["pump"]["value"] == 0.0  # the breakdown is there
    assert m.objectives_met is None and m.day_score is None and m.solar_use is None
    assert m.summary()["objectives_met"] is None and m.summary()["day_score"] is None
    run(m, 1, hours(0.0), urgency(False), start=9 * 60)  # the first cycle with production
    # 0 % of the hours and 100 % out of urgency; the heater used all its sun: 60 % + 40 % of a half.
    assert m.objectives_met == 0.5 and m.day_score == pytest.approx(0.8)
    again = Metrics()
    again.restore(json.loads(json.dumps(m.as_dict())))
    run(again, 1, hours(0.0), urgency(False), start=22 * 60, solar=False)  # after dusk the day is still scored
    assert again.objectives_met == 0.5 and again.day_score == pytest.approx(0.8)


def test_hours_made_before_dawn_count_before_the_first_solar_production() -> None:
    m = Metrics()
    run(m, 1, hours(0.5), urgency(False), start=5 * 60, solar=False)  # half an hour of grid fill at night
    assert m.objectives_met == 0.25
    assert m.day_score is None  # the day itself is not scored until there is production
    run(m, 1, hours(2.0), urgency(False), start=6 * 60, solar=False)  # met before dawn
    assert m.objectives_met == 1.0 and m.day_score is None


def test_a_day_without_solar_production_is_not_kept() -> None:
    m = Metrics()
    run(m, 60, heater(1000, room=600), hours(2.0), export=400, day="2026-12-01")
    run(m, 60, heater(0), hours(0.0), imp=500, day="2026-12-02", solar=False)  # no production all day
    run(m, 60, heater(1000), hours(1.0), day="2026-12-03")
    run(m, 1, heater(1000), day="2026-12-04")
    assert [day["date"] for day in m.history] == ["2026-12-01", "2026-12-03"]
    assert m.average("objectives_met") == 75.0  # the day without sun is not a 0 in the mean
    assert m.summary_of("2026-12-02") is None


def test_the_day_of_an_update_from_0_10_0_keeps_its_score() -> None:
    m = Metrics()
    m.restore({"day": {"date": DAY, "solar_used": 2.0, "spill_avoidable": 0.5, "measured_s": 3600.0}})
    assert m.day.sun is True and m.day_score == pytest.approx(0.8)


def test_the_objectives_met_is_the_mean_of_the_loads_that_count() -> None:
    m = Metrics()
    loads = (hours(1.0), request(True, held=True), urgency(False), LoadSample(id="plain", order=(9,)))
    run(m, 45, *loads)
    run(m, 15, hours(1.0), request(True, held=True), urgency(True), start=NOON + 45)
    assert m.objectives_met == pytest.approx((0.5 + 1.0 + 0.75) / 3)
    # Taken out after an hour of sun in SolarSplit's hands: the pump still counts, with its hours.
    run(m, 1, hours(1.0, excluded=EXCLUDED_UNMANAGED), request(True, held=True), urgency(True), start=NOON + 60)
    assert m.objectives_met == pytest.approx((0.5 + 1.0 + 45 / 61) / 3, abs=1e-3)
    assert m.objectives["pump"]["counted"] is True and m.objectives["pump"]["excluded"] == EXCLUDED_UNMANAGED


def test_a_load_managed_at_some_time_with_sun_counts_when_its_deadline_finds_it_unmanaged() -> None:
    """15 December: the pump made its hours with sun, and something else had it at the deadline."""
    m = Metrics()
    run(m, 60, hours(1.5), start=10 * 60)
    run(m, 60, hours(2.0), start=14 * 60)  # its 2 h are done, managed
    run(m, 1, hours(2.4, excluded=EXCLUDED_UNMANAGED), start=19 * 60)  # a boost has taken it
    assert m.objectives["pump"] == {
        "type": "hours", "value": 1.0, "counted": True, "excluded": EXCLUDED_UNMANAGED, "blocked": False,
        "final": False,
    }
    run(m, 1, hours(2.6, excluded=EXCLUDED_UNMANAGED), start=20 * 60)  # 20:00: the deadline, still not managed
    assert m.objectives["pump"]["final"] is True and m.objectives["pump"]["counted"] is True
    assert m.objectives_met == 1.0
    run(m, 1, hours(2.8), start=20 * 60 + 30)  # managed again: the result stays
    assert m.objectives["pump"]["counted"] is True and m.objectives_met == 1.0
    # It survives a restart.
    again = Metrics()
    again.restore(json.loads(json.dumps(m.as_dict())))
    run(again, 1, hours(2.8, excluded=EXCLUDED_UNMANAGED), start=21 * 60)
    assert again.objectives_met == 1.0


def test_a_load_that_was_never_managed_with_sun_is_left_out() -> None:
    m = Metrics()
    run(m, 30, hours(0.0), start=5 * 60, solar=False)  # managed at night only
    run(m, 60, hours(0.5, excluded=EXCLUDED_UNMANAGED), start=10 * 60)
    assert m.objectives["pump"]["counted"] is False and m.objectives_met is None
    run(m, 1, hours(0.5, excluded=EXCLUDED_UNMANAGED), start=20 * 60)  # the deadline
    assert m.objectives["pump"] == {
        "type": "hours", "value": 0.25, "counted": False, "excluded": EXCLUDED_UNMANAGED, "blocked": False,
        "final": True,
    }
    assert m.objectives_met is None


def test_a_final_result_saved_by_0_10_keeps_whether_it_counted() -> None:
    m = Metrics()
    saved = {"key": "day-1", "value": 1.0, "excluded": EXCLUDED_UNMANAGED, "blocked": False}
    m.restore({"day": {"date": "2026-12-14", "sun": True}, "final": {"pump": dict(saved)}})
    run(m, 1, hours(2.0), start=21 * 60)
    assert m.objectives["pump"]["counted"] is False
    m.restore({"day": {"date": "2026-12-14", "sun": True}, "final": {"pump": {**saved, "excluded": None}}})
    run(m, 1, hours(2.0), start=21 * 60)
    assert m.objectives["pump"]["counted"] is True


def test_solar_use_and_day_score() -> None:
    assert solar_use(0, 0) is None
    assert solar_use(3, 1) == 0.75
    assert day_score(0.75, 0.5) == pytest.approx(0.65)  # 60 / 40
    assert day_score(0.75, 0.5, 50, 50) == pytest.approx(0.625)
    assert day_score(0.75, 0.5, 3, 2) == pytest.approx(0.65)  # only the proportion matters
    assert day_score(0.75, 0.5, 0, 0) == pytest.approx(0.625)
    assert day_score(0.75, None) == 0.75 and day_score(None, 0.5) == 0.5
    assert day_score(None, None) is None
    m = Metrics(80, 20)
    run(m, 60, heater(1000, room=600), hours(1.0), export=250)
    assert m.solar_use == pytest.approx(0.8) and m.objectives_met == 0.5
    assert m.day_score == pytest.approx(0.74)
    assert m.summary()["day_score"] == 74.0


# ----------------------------------------------------------------------
# The line of the day
# ----------------------------------------------------------------------


def test_the_line_has_one_entry_per_slot_with_gaps() -> None:
    m = Metrics()
    run(m, 5, heater(1000, room=600), pump(530), export=400, imp=0, pv_w=2500)  # 12:00 to 12:05
    run(m, 2, heater(200), pump(0), export=0, imp=300, start=NOON + 15, solar=False)  # 12:15 and 12:16
    line = m.line(DAY)
    assert len(line) == SLOTS_PER_DAY
    assert [index for index, slot in enumerate(line) if slot is not None] == [144, 147]
    assert line[144] == {
        "seconds": 300, "production": 2500, "export": 400, "import": 0,
        "loads": {"heater": 1000, "pump": 530}, "avoidable": True, "avoidable_spill": 400,
        "export_limited": False, "curtailed": 0,
    }
    assert line[147] == {
        "seconds": 120, "production": None, "export": 0, "import": 300,
        "loads": {"heater": 200}, "avoidable": False, "avoidable_spill": 0,  # the pump drew nothing
        "export_limited": False, "curtailed": 0,
    }
    assert m.line("2026-12-13") == []


def test_the_line_is_the_same_after_a_restart() -> None:
    m = Metrics()
    run(m, 7, heater(1000, room=600), export=400, pv_w=2500)
    again = Metrics()
    again.restore(json.loads(json.dumps(m.as_dict())))
    assert again.line(DAY) == m.line(DAY)
    run(again, 3, heater(1000, room=600), export=400, pv_w=2500, start=NOON + 7)  # the slot goes on
    assert again.line(DAY)[145]["seconds"] == 300 and again.line(DAY)[145]["export"] == 400


def test_saved_data_from_another_version_is_restored_as_far_as_it_goes() -> None:
    m = Metrics()
    m.restore({"day": {"date": DAY, "solar_used": 2.5, "gone": 1, "loads": {"heater": {"solar_kwh": 2.5, "gone": 1}}}})
    assert m.day.solar_used == 2.5 and m.day.loads["heater"].solar_kwh == 2.5
    m.restore(None)
    assert m.day.solar_used == 2.5


# ----------------------------------------------------------------------
# The causes of the grid with sun and of the avoidable spill
# ----------------------------------------------------------------------

def _sums_match(m: Metrics) -> None:
    """The causes add up to their totals."""
    assert sum(m.day.grid_causes.values()) == pytest.approx(m.day.grid_with_sun, abs=1e-9)
    assert sum(m.day.spill_causes.values()) == pytest.approx(m.day.spill_avoidable, abs=1e-9)
    assert m.day.spill_causes.get("blocked", 0.0) == pytest.approx(m.day.spill_while_blocked, abs=1e-9)
    assert set(m.day.grid_causes) <= set(GRID_CAUSES) and set(m.day.spill_causes) <= set(SPILL_CAUSES)


@pytest.mark.parametrize(("reason", "regulated", "cause"), [
    (Reason.GRID_FILL, False, "grid_fill"), (Reason.GRID_FILL_NO_PRICE, False, "grid_fill"),
    (Reason.GRID_FILL_URGENT, False, "grid_fill"),
    (Reason.RUN_REQUEST, False, "request"), (Reason.HOLD, False, "request"),
    (Reason.MIN_ON_TIME, False, "min_on_time"),
    (Reason.OFF_DELAY, False, "off_delay"), (Reason.SETTLING, False, "off_delay"),
    (Reason.FULL_POWER, True, "regulation"), (Reason.LIMITED, True, "regulation"),
    (Reason.GRID_FEED, True, "regulation"), (Reason.GRID_FEED_RESERVED, True, "regulation"),
    (Reason.VARIABLE, True, "regulation"),
    (Reason.FITS, False, "other"), (None, False, "other"),
])
def test_grid_with_sun_goes_to_the_cause_of_the_load(reason: Reason | None, regulated: bool, cause: str) -> None:
    m = Metrics()
    run(m, 60, pump(530, managed=True, reason=reason, regulated=regulated), imp=300)
    assert m.day.grid_with_sun == pytest.approx(0.3)
    assert m.day.grid_causes == {cause: pytest.approx(0.3)}
    _sums_match(m)


def test_two_loads_with_different_causes_in_the_same_cycle() -> None:
    # 400 W imported by 2000 W of loads: 300 W are the heater's, 100 W the pump's.
    m = Metrics()
    loads = (
        heater(1500, reason=Reason.LIMITED, regulated=True),
        pump(500, managed=True, reason=Reason.MIN_ON_TIME),
    )
    run(m, 60, *loads, imp=400)
    assert m.day.grid_causes == {"regulation": pytest.approx(0.3), "min_on_time": pytest.approx(0.1)}
    _sums_match(m)
    # The house takes more than the loads draw: all their power is grid, shared the same way.
    run(m, 60, *loads, imp=5000, start=NOON + 60)
    assert m.day.grid_with_sun == pytest.approx(2.4)
    assert m.day.grid_causes == {"regulation": pytest.approx(1.8), "min_on_time": pytest.approx(0.6)}
    _sums_match(m)
    assert m.grid_causes == {"min_on_time": 0.6, "regulation": 1.8}


def test_the_grid_allowance_of_the_heater_is_its_own_cause() -> None:
    # The heater imports 800 W; its plan takes 500 W of them from the grid on purpose.
    m = Metrics()
    load = heater(1500, reason=Reason.FULL_POWER, regulated=True, allowance_w=500)
    run(m, 60, load, imp=800)
    assert m.day.grid_causes == {"grid_allowance": pytest.approx(0.5), "regulation": pytest.approx(0.3)}
    _sums_match(m)
    # Importing less than the allowance: all of it is the allowance's.
    m = Metrics()
    run(m, 60, load, imp=200)
    assert m.day.grid_causes == {"grid_allowance": pytest.approx(0.2)}
    # The allowance only covers the heater's share, never the import of another load.
    m = Metrics()
    run(m, 60, heater(1000, reason=Reason.FULL_POWER, regulated=True, allowance_w=900),
        pump(1000, managed=True, reason=Reason.HOLD), imp=1000)
    assert m.day.grid_causes == {"grid_allowance": pytest.approx(0.5), "request": pytest.approx(0.5)}
    _sums_match(m)


def test_the_engine_gives_the_metrics_the_reason_and_the_allowance() -> None:
    states = [
        _regulable(1500, allowance_w=500, average_w=1500),
        replace(_relay(), is_on=True, actual_w=530, min_on=900, last_change=900.0, owned=True),
    ]
    decision = decide(1000.0, Measurements(0, 2500), states, CFG)
    heater_sample, pump_sample = load_samples(states, decision, CFG)
    assert (heater_sample.regulated, heater_sample.allowance_w) == (True, 500)
    assert (pump_sample.regulated, pump_sample.reason) == (False, Reason.MIN_ON_TIME)
    # The house takes more than both draw: all their power is grid.
    causes = grid_split(2500, [replace(heater_sample, managed=True), replace(pump_sample, managed=True)])
    assert causes == {
        "grid_allowance": pytest.approx(500), "regulation": pytest.approx(1000), "min_on_time": pytest.approx(530),
    }


@pytest.mark.parametrize(("reason", "regulated", "cause"), [
    (Reason.ON_DELAY, False, "on_delay"), (Reason.MIN_OFF_TIME, False, "min_off_time"),
    (Reason.SETTLING, False, "settling"), (Reason.WAITING_HIGHER, False, "waiting_higher"),
    (Reason.NO_BUDGET, False, "no_budget"), (Reason.SOURCE_CHANGE, False, "source_change"),
    (Reason.FULL_POWER, True, "regulation"), (Reason.GRID_FEED, True, "regulation"),
    (Reason.NO_BUDGET, True, "no_budget"),
    (Reason.FITS, False, "other"), (Reason.OFF_DELAY, False, "other"),
])
def test_avoidable_spill_goes_to_the_cause_of_the_load(reason: Reason, regulated: bool, cause: str) -> None:
    m = Metrics()
    run(m, 60, pump(0, room_w=530, reason=reason, regulated=regulated), export=400)
    assert m.day.spill_avoidable == pytest.approx(0.4)
    assert m.day.spill_causes == {cause: pytest.approx(0.4)}
    _sums_match(m)


def test_the_spill_of_two_loads_in_the_same_cycle_and_of_a_blocked_one() -> None:
    # 1500 W exported: the pump waits its delay (530 W), the heater is being regulated
    # (600 W of room) and what is left could have gone to the blocked towel rail.
    m = Metrics()
    loads = (
        pump(0, room_w=530, need_w=730, reason=Reason.ON_DELAY),
        heater(1000, room=600, reason=Reason.LIMITED, regulated=True),
        LoadSample(id="rail", order=(3,), power_w=0, blocked_w=300, blocked_need_w=300, reason=Reason.SWITCHED_OFF),
    )
    shares = spill_shares(1500, loads, 100)
    assert [(load.id, take, blocked) for load, take, blocked in shares] == [
        ("pump", 530, False), ("heater", 600, False), ("rail", 300, True),
    ]
    assert spill_split(1500, loads, 100) == (1130, 300)
    run(m, 60, *loads, export=1500)
    assert m.day.spill_avoidable == pytest.approx(1.43) and m.day.spill_while_blocked == pytest.approx(0.3)
    assert m.day.spill_causes == {
        "on_delay": pytest.approx(0.53), "regulation": pytest.approx(0.6), "blocked": pytest.approx(0.3),
    }
    _sums_match(m)
    assert m.spill_causes == {"on_delay": 0.53, "regulation": 0.6, "blocked": 0.3}
    # Curtailed surplus a load could have taken is avoidable too, with the same cause.
    run(m, 60, loads[0], export=0, start=NOON + 60, export_limited=True, curtailed_w=800)
    assert m.day.spill_causes["on_delay"] == pytest.approx(1.06)
    _sums_match(m)


def test_the_causes_are_in_the_summary_and_only_above_0() -> None:
    m = Metrics()
    run(m, 60, heater(1000, reason=Reason.FULL_POWER, regulated=True))
    summary = m.summary()
    assert summary["grid_with_sun_causes"] == {} and summary["spill_avoidable_causes"] == {}
    run(m, 60, heater(1000, room=600, reason=Reason.LIMITED, regulated=True), export=400, start=NOON + 60)
    run(m, 1, pump(530, managed=True, reason=Reason.MIN_ON_TIME), imp=0.01, start=NOON + 120)  # rounds to 0
    summary = m.summary()
    assert summary["spill_avoidable_causes"] == {"regulation": 0.4}
    assert summary["grid_with_sun_causes"] == {}
    run(m, 1, heater(1000), start=NOON, day="2026-12-15")
    assert m.history[-1]["spill_avoidable_causes"] == {"regulation": 0.4}
    assert m.day.spill_causes == {} and m.day.grid_causes == {}


def test_a_day_and_a_history_of_0_15_2_are_restored_without_causes() -> None:
    saved = {
        "day": {
            "date": DAY, "solar_used": 2.5, "grid_with_sun": 0.36, "spill_avoidable": 0.43, "spill_total": 1.2,
            "spill_while_blocked": 0.0, "curtailed": 0.0, "production": 20.1, "savings": 0.31, "measured_s": 20000,
            "sun": True, "loads": {"heater": {"solar_kwh": 2.5, "sun_s": 20000, "urgent_s": 0, "counted": True}},
        },
        "history": [{"date": "2026-12-13", "solar_used": 3.1, "grid_with_sun": 0.2, "spill_avoidable": 0.5,
                     "solar_use": 86.1, "objectives_met": 100.0, "day_score": 91.7, "loads": {}}],
    }
    m = Metrics()
    m.restore(json.loads(json.dumps(saved)), DAY)
    assert m.day.grid_with_sun == 0.36 and m.day.spill_avoidable == 0.43
    assert m.day.grid_causes == {} and m.day.spill_causes == {}
    assert m.grid_causes == {} and m.spill_causes == {}
    summary = m.summary()
    assert summary["grid_with_sun"] == 0.36 and summary["grid_with_sun_causes"] == {}
    assert m.history == saved["history"]  # an earlier day is kept as it was saved
    assert m.summary_of("2026-12-13").get("grid_with_sun_causes") is None
    assert m.average("day_score") == 91.7
    # From here on the causes of the day of the update only cover what is measured since.
    run(m, 60, heater(1000, reason=Reason.LIMITED, regulated=True), imp=300)
    assert m.day.grid_with_sun == pytest.approx(0.66) and m.day.grid_causes == {"regulation": pytest.approx(0.3)}
    again = Metrics()
    again.restore(json.loads(json.dumps(m.as_dict())), DAY)
    assert again.day.grid_causes == {"regulation": pytest.approx(0.3)}
    run(m, 1, heater(1000), start=NOON, day="2026-12-15")
    assert [day["date"] for day in m.history] == ["2026-12-13", DAY]


# ----------------------------------------------------------------------
# A grid-feed load that is not available has no urgency to meet
# ----------------------------------------------------------------------


def charger(active: bool = False, available: bool = True, **extra: Any) -> LoadSample:
    return LoadSample(
        id="charger", name="Charger", order=(4,), power_w=0, regulated=True,
        objective=ObjectiveSample(OBJECTIVE_URGENCY, active=active, available=available, **extra),
    )


def test_a_car_that_is_never_plugged_in_does_not_count() -> None:
    m = Metrics()
    run(m, 600, charger(available=False), urgency(False))
    assert m.objectives["charger"] == {
        "type": "urgency", "value": None, "counted": False, "excluded": EXCLUDED_NOT_AVAILABLE,
        "blocked": False, "final": False,
    }
    assert m.day.loads["charger"].sun_s == 0 and m.day.loads["charger"].counted is False
    assert m.objectives_met == 1.0  # the heater alone
    # Before: it counted as 100 % and raised the mean of a day when the heater was urgent.
    m = Metrics()
    run(m, 60, charger(available=False), urgency(True))
    assert m.objectives_met == 0.0


def test_a_car_plugged_in_for_two_hours_counts_with_that_time() -> None:
    m = Metrics()
    run(m, 240, charger(available=False))
    run(m, 30, charger(active=True), start=NOON + 240)  # plugged in, urgent for half an hour
    run(m, 90, charger(), start=NOON + 270)
    assert m.day.loads["charger"].sun_s == 2 * 3600
    assert m.objectives["charger"]["value"] == 0.75 and m.objectives["charger"]["counted"] is True
    assert m.objectives["charger"]["excluded"] is None
    # Unplugged again: it still counts, with the time it was there.
    run(m, 120, charger(available=False), start=NOON + 360)
    assert m.day.loads["charger"].sun_s == 2 * 3600
    assert m.objectives["charger"] == {
        "type": "urgency", "value": 0.75, "counted": True, "excluded": EXCLUDED_NOT_AVAILABLE,
        "blocked": False, "final": False,
    }
    assert m.objectives_met == 0.75


def test_the_urgency_of_the_other_loads_does_not_change() -> None:
    m = Metrics()
    run(m, 45, urgency(False))
    run(m, 15, urgency(True), start=NOON + 45)
    assert m.objectives["heater"] == {
        "type": "urgency", "value": 0.75, "counted": True, "excluded": None, "blocked": False, "final": False,
    }
    # Another exclusion goes first: the user's choice is the reason shown.
    m = Metrics()
    run(m, 60, charger(available=False, excluded=EXCLUDED_UNMANAGED))
    assert m.objectives["charger"]["excluded"] == EXCLUDED_UNMANAGED
