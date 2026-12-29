"""Control engine, without Home Assistant."""

from dataclasses import replace

from custom_components.solarsplit.engine import (
    Action,
    Decision,
    EngineConfig,
    LoadKind,
    LoadState,
    Measurements,
    Reason,
    Regulator,
    compute_budget,
    decide,
)

CFG = EngineConfig(safety_margin=100, on_margin=100, import_tolerance=150, settle_time=30)
NOW = 10_000.0


def pool(**kw) -> LoadState:
    return LoadState(**{"id": "pool", "priority": 1, "nominal_w": 750, "is_on": False, **kw})


def heater(**kw) -> LoadState:
    return LoadState(**{"id": "heater", "priority": 2, "nominal_w": 1500, "is_on": False, **kw})


def ac(**kw) -> LoadState:
    return LoadState(**{"id": "ac", "priority": 3, "nominal_w": 900, "is_on": False, **kw})


def test_budget_adds_back_controlled_loads() -> None:
    loads = [pool(is_on=True, actual_w=700), heater(is_on=True), ac(is_on=True, manual=True)]
    budget = compute_budget(Measurements(export_w=300, import_w=0), loads, CFG)
    assert budget == 300 + 700 + 1500 - 100  # the manual load is not ours to reassign


def test_switches_on_first_priority_that_fits() -> None:
    d = decide(NOW, Measurements(1000, 0), [pool(), heater(), ac()], CFG)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_ON, "pool", Reason.FITS)
    assert d.desired == {"pool": True, "heater": False, "ac": False}


def test_one_change_per_cycle_and_skips_priorities() -> None:
    # 2000 W: pool (750+100) fits, heater (1500) no longer does, ac (900) does
    d = decide(NOW, Measurements(2100, 0), [pool(), heater(), ac()], CFG)
    assert d.desired == {"pool": True, "heater": False, "ac": True}
    assert (d.action, d.load_id) == (Action.TURN_ON, "pool")


def test_no_skip_waits_for_higher_priorities() -> None:
    d = decide(NOW, Measurements(1100, 0), [pool(is_on=True), heater(), ac(no_skip=True)], CFG)
    assert d.reasons["ac"] is Reason.WAITING_HIGHER
    assert d.action is Action.NONE


def test_not_eligible_load_does_not_block_no_skip() -> None:
    d = decide(NOW, Measurements(1100, 0), [pool(eligible=False), ac(no_skip=True)], CFG)
    assert d.reasons["pool"] is Reason.NOT_ELIGIBLE
    assert (d.action, d.load_id) == (Action.TURN_ON, "ac")


def test_on_load_tolerates_small_import() -> None:
    d = decide(NOW, Measurements(0, 40), [pool(is_on=True)], CFG)
    assert d.desired["pool"] and d.action is Action.NONE


def test_deficit_switches_off_lowest_priority_first() -> None:
    loads = [pool(is_on=True), ac(is_on=True)]
    d = decide(NOW, Measurements(0, 400), loads, CFG)
    assert (d.action, d.load_id) == (Action.TURN_OFF, "ac")


def test_min_on_time_blocks_switch_off_and_switch_on() -> None:
    loads = [pool(is_on=True), ac(is_on=True, min_on=900, last_change=NOW - 60), heater()]
    d = decide(NOW, Measurements(0, 400), loads, CFG)
    assert d.action is Action.NONE
    assert d.reasons["ac"] is Reason.MIN_ON_TIME


def test_min_off_time_blocks_switch_on() -> None:
    d = decide(NOW, Measurements(1000, 0), [pool(min_off=300, last_change=NOW - 10)], CFG)
    assert d.action is Action.NONE
    assert d.reasons["pool"] is Reason.MIN_OFF_TIME


def test_settle_time_after_last_action() -> None:
    d = decide(NOW, Measurements(1000, 0), [pool()], CFG, last_action=NOW - 5)
    assert (d.action, d.reason) == (Action.NONE, Reason.SETTLING)


def test_paused_does_nothing() -> None:
    d = decide(NOW, Measurements(5000, 0), [pool()], CFG, active=False)
    assert (d.action, d.reason) == (Action.NONE, Reason.PAUSED)


def test_variable_load_takes_its_share_first() -> None:
    # FreeDS heater uses 1200 W of a 1300 W surplus; pool must not count on it
    loads = [heater(priority=1, kind=LoadKind.VARIABLE, actual_w=1200), pool(priority=2)]
    d = decide(NOW, Measurements(100, 0), loads, CFG)
    assert d.reasons["heater"] is Reason.VARIABLE
    assert d.desired == {"pool": False}


def test_unmanaged_and_manual_loads_are_ignored() -> None:
    d = decide(NOW, Measurements(5000, 0), [pool(managed=False), ac(manual=True)], CFG)
    assert d.reasons == {"pool": Reason.UNMANAGED, "ac": Reason.MANUAL}
    assert d.action is Action.NONE


def test_global_condition_and_unavailable_leave_loads_as_they_are() -> None:
    # Deficit, but neither load is ours to switch off, nor is its power reassigned
    loads = [pool(is_on=True, global_ok=False), ac(is_on=True, available=False), heater()]
    d = decide(NOW, Measurements(0, 400), loads, CFG)
    assert d.reasons["pool"] is Reason.GLOBAL_CONDITION
    assert d.reasons["ac"] is Reason.UNAVAILABLE
    assert d.budget == -500 and d.action is Action.NONE


def test_global_shutdown_switches_off_owned_loads_only() -> None:
    loads = [
        pool(is_on=True, owned=True, global_ok=False, off_delay=300),  # ours: off, without waiting
        ac(is_on=True, owned=False, global_ok=False),  # switched on by someone else: untouched
        heater(is_on=True, owned=True, global_ok=False, manual=True),  # manual: untouched
    ]
    d = decide(NOW, Measurements(5000, 0), loads, CFG)
    assert d.reasons == {
        "pool": Reason.GLOBAL_SHUTDOWN, "ac": Reason.GLOBAL_CONDITION, "heater": Reason.MANUAL,
    }
    assert (d.action, d.load_id, d.reason) == (Action.TURN_OFF, "pool", Reason.GLOBAL_SHUTDOWN)


def test_global_shutdown_respects_min_on_time() -> None:
    load = pool(is_on=True, owned=True, global_ok=False, min_on=900, last_change=NOW - 60)
    d = decide(NOW, Measurements(5000, 0), [load], CFG)
    assert d.action is Action.NONE and d.reasons["pool"] is Reason.MIN_ON_TIME


def test_global_shutdown_skips_variable_loads() -> None:
    load = heater(is_on=True, owned=True, global_ok=False, kind=LoadKind.VARIABLE, actual_w=800)
    d = decide(NOW, Measurements(0, 0), [load], CFG)
    assert d.reasons["heater"] is Reason.GLOBAL_CONDITION and d.action is Action.NONE


def cycle(now: float, meas: Measurements, load: LoadState) -> tuple[Decision, LoadState]:
    """Run one cycle and store the marks back, as the coordinator does."""
    d = decide(now, meas, [load], CFG)
    return d, replace(load, on_since=d.on_since.get(load.id), off_since=d.off_since.get(load.id))


def test_on_delay_not_met_does_not_act() -> None:
    load = pool(on_delay=60)
    d, load = cycle(NOW, Measurements(1000, 0), load)
    assert d.action is Action.NONE and d.reasons["pool"] is Reason.ON_DELAY
    assert load.on_since == NOW
    d, load = cycle(NOW + 30, Measurements(1000, 0), load)
    assert d.action is Action.NONE and load.on_since == NOW


def test_on_delay_met_acts() -> None:
    load = pool(on_delay=60)
    _, load = cycle(NOW, Measurements(1000, 0), load)
    d, _ = cycle(NOW + 60, Measurements(1000, 0), load)
    assert (d.action, d.load_id) == (Action.TURN_ON, "pool")


def test_on_delay_restarts_when_condition_breaks() -> None:
    load = pool(on_delay=60)
    _, load = cycle(NOW, Measurements(1000, 0), load)
    d, load = cycle(NOW + 40, Measurements(200, 0), load)  # a cloud
    assert load.on_since is None and d.on_since == {}
    d, load = cycle(NOW + 50, Measurements(1000, 0), load)
    assert load.on_since == NOW + 50
    d, load = cycle(NOW + 70, Measurements(1000, 0), load)  # 70 s since the first mark, 20 s of this run
    assert d.action is Action.NONE and d.reasons["pool"] is Reason.ON_DELAY
    d, _ = cycle(NOW + 110, Measurements(1000, 0), load)
    assert d.action is Action.TURN_ON


def test_off_delay_not_met_then_met() -> None:
    load = pool(is_on=True, off_delay=30)
    d, load = cycle(NOW, Measurements(0, 400), load)
    assert d.action is Action.NONE and d.reasons["pool"] is Reason.OFF_DELAY
    d, load = cycle(NOW + 30, Measurements(0, 400), load)
    assert (d.action, d.load_id) == (Action.TURN_OFF, "pool")


def test_off_delay_restarts_when_condition_breaks() -> None:
    load = pool(is_on=True, off_delay=30)
    _, load = cycle(NOW, Measurements(0, 400), load)
    _, load = cycle(NOW + 20, Measurements(300, 0), load)  # the sun is back
    assert load.off_since is None
    d, load = cycle(NOW + 35, Measurements(0, 400), load)
    assert d.action is Action.NONE and load.off_since == NOW + 35


def test_marks_progress_while_settling() -> None:
    d = decide(NOW, Measurements(1000, 0), [pool(on_delay=60)], CFG, last_action=NOW - 5)
    assert d.reason is Reason.SETTLING and d.on_since == {"pool": NOW}


def test_unknown_grid_decides_nothing_and_resets_marks() -> None:
    load = pool(on_delay=60, on_since=NOW - 30)
    d = decide(NOW, None, [load, ac(is_on=True)], CFG)
    assert (d.action, d.reason, d.budget) == (Action.NONE, Reason.GRID_UNKNOWN, None)
    assert d.desired == {} and d.on_since == {} and d.off_since == {}


def test_pause_reason_is_reported() -> None:
    d = decide(NOW, Measurements(5000, 0), [pool()], CFG, active=False, pause_reason=Reason.MODE_UNKNOWN)
    assert (d.action, d.reason) == (Action.NONE, Reason.MODE_UNKNOWN)


def test_unknown_global_condition_leaves_loads_as_they_are() -> None:
    # Not a shutdown: an entity that stops reporting is not the condition failing
    loads = [pool(is_on=True, owned=True, global_ok=None), ac(global_ok=None)]
    d = decide(NOW, Measurements(0, 2000), loads, CFG)
    assert d.reasons == {"pool": Reason.GLOBAL_UNKNOWN, "ac": Reason.GLOBAL_UNKNOWN}
    assert d.action is Action.NONE and d.budget == -2100  # the pool's power is not reassigned


def test_unknown_usage_condition_leaves_the_load_as_it_is() -> None:
    loads = [ac(is_on=True, eligible=None), pool()]
    d = decide(NOW, Measurements(0, 0), loads, CFG)
    assert d.reasons["ac"] is Reason.CONDITION_UNKNOWN and "ac" not in d.desired
    assert d.action is Action.NONE  # the 900 W it draws are not handed to the pool


def test_switched_off_load_is_never_switched_on() -> None:
    d = decide(NOW, Measurements(5000, 0), [pool(switched_off=True), ac()], CFG)
    assert d.reasons["pool"] is Reason.SWITCHED_OFF and "pool" not in d.desired
    assert (d.action, d.load_id) == (Action.TURN_ON, "ac")
    assert not d.reasons["ac"] is Reason.WAITING_HIGHER  # it does not hold the loads behind it



def heater_load(actual_w: float = 0, priority: int = 2, **reg) -> LoadState:
    """A water heater behind a diverter: limit 0-1600 W, now at its maximum."""
    regulator = Regulator(**{"auto": True, "current": 1600, "minimum": 0, "maximum": 1600, **reg})
    return LoadState(
        id="water_heater", priority=priority, nominal_w=1600, is_on=True, actual_w=actual_w,
        kind=LoadKind.REGULABLE, regulator=regulator,
    )


def charger(actual_w: float = 750, **kw) -> LoadState:
    """An EV charger that follows the surplus by itself (a variable load), first in line."""
    return LoadState(**{
        "id": "charger", "priority": 1, "nominal_w": 3700, "is_on": True, "actual_w": actual_w,
        "kind": LoadKind.VARIABLE, **kw,
    })


def test_regulable_first_in_line_keeps_its_maximum() -> None:
    # The diverter takes 1200 W; the pool (after it) only gets what it leaves
    d = decide(NOW, Measurements(50, 0), [heater_load(1200, priority=1, current=1600), pool(priority=2)], CFG)
    assert d.reasons["water_heater"] is Reason.FULL_POWER and d.limits == {"water_heater": 1600}
    assert d.writes == {} and d.desired == {"pool": False}
    assert d.budget == 50 + 1200 - 100  # its power is surplus, counted in the budget


def test_regulable_before_loads_that_are_off_keeps_its_maximum() -> None:
    d = decide(NOW, Measurements(50, 0), [pool(eligible=False, priority=1), heater_load(1200)], CFG)
    assert d.limits == {"water_heater": 1600} and d.writes == {}


def test_regulable_behind_a_relay_keeps_its_maximum() -> None:
    # Budget 50 + 1200 - 100 = 1150: the pool (750) enters with what the heater draws, and the
    # diverter gives way when it starts. A limit would only hold the heater back meanwhile.
    d = decide(NOW, Measurements(50, 0), [pool(), heater_load(1200)], CFG)
    assert (d.action, d.load_id) == (Action.TURN_ON, "pool")
    assert d.reasons["water_heater"] is Reason.FULL_POWER and d.limits == {"water_heater": 1600} and d.writes == {}
    d = decide(NOW, Measurements(50, 0), [pool(is_on=True), heater_load(450)], CFG)
    assert d.reasons["water_heater"] is Reason.FULL_POWER and d.writes == {}


def test_regulable_behind_a_self_regulating_load_gets_what_is_left() -> None:
    # Budget 50 + 750 + 1200 - 100 = 1900: the charger keeps its 750, the heater gets 1150
    d = decide(NOW, Measurements(50, 0), [charger(), heater_load(1200)], CFG)
    assert d.reasons["water_heater"] is Reason.LIMITED
    assert d.limits == {"water_heater": 1150} and d.writes == {"water_heater": 1150}
    # A regulable load ahead counts the same
    ahead = replace(heater_load(1000, priority=1), id="diverter")
    d = decide(NOW, Measurements(50, 0), [ahead, heater_load(400)], CFG)
    # Budget 50 + 1000 + 400 - 100 = 1350: the one ahead claims all of it until it is saturated
    assert d.reasons["water_heater"] is Reason.LIMITED and d.limits["water_heater"] == 0


def test_budget_uses_averages_sampled_with_the_grid() -> None:
    # A jumpy meter: the heater reads 1100 W now, 500 W on average, as the grid has seen it
    loads = [replace(heater_load(1100), average_w=500)]
    assert compute_budget(Measurements(300, 0), loads, CFG) == 300 + 500 - 100
    assert compute_budget(Measurements(300, 0), [heater_load(1100)], CFG) == 300 + 1100 - 100


def test_regulable_limit_is_clamped() -> None:
    d = decide(NOW, Measurements(0, 0), [charger(), heater_load(0, minimum=200)], CFG)
    assert d.limits == {"water_heater": 200}  # remaining is -100
    d = decide(NOW, Measurements(5000, 0), [charger(), heater_load(0, current=500)], CFG)
    assert d.limits == {"water_heater": 1600} and d.reasons["water_heater"] is Reason.FULL_POWER


def test_regulable_writes_only_big_changes() -> None:
    loads = [charger(), heater_load(400, current=420)]  # remaining 50 + 750 + 400 - 100 - 750 = 350
    d = decide(NOW, Measurements(50, 0), loads, CFG)
    assert d.limits == {"water_heater": 350} and d.writes == {}  # 100 W change needed
    d = decide(NOW, Measurements(0, 0), loads, CFG)
    assert d.writes == {"water_heater": 300}


def test_regulable_bounds_are_always_written() -> None:
    d = decide(NOW, Measurements(5000, 0), [charger(), heater_load(0, current=1550)], CFG)
    assert d.writes == {"water_heater": 1600}
    d = decide(NOW, Measurements(0, 30), [charger(), heater_load(0, current=50)], CFG)
    assert d.writes == {"water_heater": 0}


def test_regulable_writes_at_most_every_interval() -> None:
    loads = [charger(), heater_load(0, current=1600, written=NOW - 10, interval=30)]
    d = decide(NOW, Measurements(0, 0), loads, CFG)
    assert d.limits == {"water_heater": 0} and d.writes == {}
    loads = [charger(), heater_load(0, current=1600, written=NOW - 30, interval=30)]
    assert decide(NOW, Measurements(0, 0), loads, CFG).writes == {"water_heater": 0}


def test_regulable_rise_does_not_wait_while_surplus_is_exported() -> None:
    # Held at 300 W five seconds after a write, with 900 W exported now: raised at once
    loads = [charger(), heater_load(300, current=300, written=NOW - 5)]
    d = decide(NOW, Measurements(400, 0, export_now_w=900, import_now_w=0), loads, CFG)
    assert d.limits == {"water_heater": 600} and d.writes == {"water_heater": 600}
    # Without the latest readings the smoothed ones stand in
    assert decide(NOW, Measurements(400, 0), loads, CFG).writes == {"water_heater": 600}


def test_regulable_rise_waits_without_surplus_exported_now() -> None:
    # The smoothed surplus still remembers a sunny spell, but nothing is exported now
    loads = [charger(), heater_load(300, current=300, written=NOW - 5)]
    meas = Measurements(400, 0, export_now_w=100, import_now_w=0)
    d = decide(NOW, meas, loads, CFG)
    assert d.limits == {"water_heater": 600} and d.writes == {}
    assert decide(NOW + 25, meas, loads, CFG).writes == {"water_heater": 600}


def test_regulable_rise_waits_when_saturated() -> None:
    # A thermostat cut: surplus exported, but the load cannot take more, so the limit is not why
    loads = [charger(), replace(heater_load(0, current=300, written=NOW - 5), saturated_since=NOW - 60)]
    d = decide(NOW, Measurements(700, 0, export_now_w=700, import_now_w=0), loads, CFG)
    assert d.saturated == ("water_heater",) and d.limits == {"water_heater": 600} and d.writes == {}


def test_regulable_drop_still_waits_while_surplus_is_exported() -> None:
    loads = [charger(), heater_load(900, current=1600, written=NOW - 5)]
    d = decide(NOW, Measurements(0, 0, export_now_w=300, import_now_w=0), loads, CFG)
    assert d.limits == {"water_heater": 800} and d.writes == {}


def test_regulable_outside_auto_is_grid_power() -> None:
    # Manual or off on the diverter: its 1600 W are not surplus to hand out
    loads = [heater_load(1600, priority=1, auto=False), pool(priority=2)]
    d = decide(NOW, Measurements(0, 1600), loads, CFG)
    assert d.reasons["water_heater"] is Reason.EXTERNAL and d.limits == {}
    assert d.budget == -1700 and d.desired == {"pool": False}


def test_regulable_limit_is_restored_when_solarsplit_lets_go() -> None:
    lowered = {"current": 300, "lowered": True, "written": NOW - 1}
    cases = [
        decide(NOW, Measurements(0, 0), [heater_load(auto=False, **lowered)], CFG),
        decide(NOW, Measurements(0, 0), [replace(heater_load(**lowered), managed=False)], CFG),
        decide(NOW, Measurements(0, 0), [replace(heater_load(**lowered), global_ok=False)], CFG),
        decide(NOW, Measurements(0, 0), [heater_load(**lowered)], CFG, active=False),
    ]
    assert [d.writes for d in cases] == [{"water_heater": 1600}] * 4
    # Only a limit SolarSplit lowered is restored, and never on unknown data
    assert decide(NOW, Measurements(0, 0), [heater_load(auto=False, current=300)], CFG).writes == {}
    assert decide(NOW, Measurements(0, 0), [heater_load(auto=False, current=1600, lowered=True)], CFG).writes == {}
    # Unknown grid: a limit still in use is left as it is; one SolarSplit no longer uses is given back
    assert decide(NOW, None, [heater_load(**lowered)], CFG).writes == {}
    assert decide(NOW, None, [heater_load(auto=False, **lowered)], CFG).writes == {"water_heater": 1600}
    assert decide(NOW, None, [replace(heater_load(**lowered), managed=False)], CFG).writes == {"water_heater": 1600}
    unavailable = replace(heater_load(auto=False, **lowered), available=False)
    assert decide(NOW, Measurements(0, 0), [unavailable], CFG).writes == {}


def test_regulable_switched_off_is_left_alone() -> None:
    d = decide(NOW, Measurements(0, 0), [replace(heater_load(current=300), switched_off=True, is_on=False)], CFG)
    assert d.reasons["water_heater"] is Reason.SWITCHED_OFF and d.writes == {}


def test_regulable_not_eligible_gets_its_minimum() -> None:
    d = decide(NOW, Measurements(3000, 0), [replace(heater_load(500), eligible=False)], CFG)
    assert d.reasons["water_heater"] is Reason.NOT_ELIGIBLE and d.writes == {"water_heater": 0}


def test_regulable_is_never_switched() -> None:
    d = decide(NOW, Measurements(0, 3000), [replace(heater_load(1600), owned=True, global_ok=False)], CFG)
    assert d.action is Action.NONE and d.reasons["water_heater"] is Reason.GLOBAL_CONDITION


def test_daily_target_reached_switches_off_and_is_reported() -> None:
    loads = [pool(is_on=True, hours_today=7.0, target_hours=7.0), ac()]
    d = decide(NOW, Measurements(1000, 0), loads, CFG)
    assert d.reasons["pool"] is Reason.TARGET_REACHED and d.target_reached == ("pool",)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_OFF, "pool", Reason.TARGET_REACHED)
    assert d.desired["ac"] is True  # the pool's power goes to the next load, which is not held back


def test_daily_target_not_reached_yet() -> None:
    d = decide(NOW, Measurements(1000, 0), [pool(hours_today=3.5, target_hours=7.0)], CFG)
    assert d.reasons["pool"] is Reason.FITS and d.target_reached == ()


def test_daily_target_stays_reached_for_the_day() -> None:
    # The target was raised, or the hours sensor dropped: still done until tomorrow
    d = decide(NOW, Measurements(1000, 0), [pool(hours_today=2.0, target_hours=8.0, target_done=True)], CFG)
    assert d.reasons["pool"] is Reason.TARGET_REACHED and d.action is Action.NONE


def test_daily_target_respects_min_on_time() -> None:
    load = pool(is_on=True, hours_today=7.0, target_hours=7.0, min_on=900, last_change=NOW - 60)
    d = decide(NOW, Measurements(1000, 0), [load], CFG)
    assert d.action is Action.NONE and d.reasons["pool"] is Reason.MIN_ON_TIME
    assert d.target_reached == ("pool",)


def test_regulable_with_target_reached_gets_its_minimum() -> None:
    d = decide(NOW, Measurements(3000, 0), [replace(heater_load(500), hours_today=3, target_hours=2)], CFG)
    assert d.reasons["water_heater"] is Reason.TARGET_REACHED and d.writes == {"water_heater": 0}


# On demand and season


def test_on_demand_load_never_starts_without_a_request() -> None:
    """Even first in line and with plenty of surplus."""
    d = decide(NOW, Measurements(5000, 0), [pool(on_demand=True), ac()], CFG)
    assert d.reasons["pool"] is Reason.WAITING_REQUEST
    assert "pool" not in d.desired
    assert (d.action, d.load_id) == (Action.TURN_ON, "ac")


def test_on_demand_load_with_a_request_is_managed_by_priority() -> None:
    d = decide(NOW, Measurements(1000, 0), [pool(on_demand=True, request=True)], CFG)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_ON, "pool", Reason.FITS)
    # No surplus: switched off like any load, after its delays and minimum on time.
    on = pool(on_demand=True, request=True, is_on=True, owned=True, last_change=NOW - 60, min_on=300)
    d = decide(NOW, Measurements(0, 500), [on], CFG)
    assert d.desired == {"pool": False}
    assert d.reasons["pool"] is Reason.MIN_ON_TIME
    d = decide(NOW, Measurements(0, 500), [replace(on, min_on=0)], CFG)
    assert (d.action, d.load_id) == (Action.TURN_OFF, "pool")


def test_on_demand_load_without_a_request_is_not_ours() -> None:
    """Its power is not reassigned: someone else's load is the house's consumption."""
    loads = [pool(on_demand=True, is_on=True, actual_w=700)]
    assert compute_budget(Measurements(300, 0), loads, CFG) == 300 - 100
    loads = [pool(on_demand=True, request=True, is_on=True, actual_w=700)]
    assert compute_budget(Measurements(300, 0), loads, CFG) == 300 + 700 - 100


def test_on_demand_load_left_on_by_us_without_a_request_goes_off() -> None:
    d = decide(NOW, Measurements(5000, 0), [pool(on_demand=True, is_on=True, owned=True)], CFG)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_OFF, "pool", Reason.WAITING_REQUEST)


def test_out_of_season_load_is_not_eligible() -> None:
    d = decide(NOW, Measurements(5000, 0), [pool(in_season=False), ac()], CFG)
    assert d.reasons["pool"] is Reason.OUT_OF_SEASON
    assert (d.action, d.load_id) == (Action.TURN_ON, "ac")


def test_out_of_season_switches_off_only_what_solarsplit_switched_on() -> None:
    ours = pool(in_season=False, is_on=True, owned=True, off_delay=600)
    d = decide(NOW, Measurements(5000, 0), [ours], CFG)
    # Deliberate, like a global shutdown: no off delay.
    assert (d.action, d.load_id, d.reason) == (Action.TURN_OFF, "pool", Reason.OUT_OF_SEASON)
    d = decide(NOW, Measurements(5000, 0), [replace(ours, last_change=NOW - 60, min_on=300)], CFG)
    assert d.reasons["pool"] is Reason.MIN_ON_TIME
    theirs = pool(in_season=False, is_on=True, actual_w=700)
    d = decide(NOW, Measurements(300, 0), [theirs], CFG)
    assert d.action is Action.NONE and d.reasons["pool"] is Reason.OUT_OF_SEASON
    assert d.budget == 300 - 100  # not ours: not reassigned


def test_unknown_season_leaves_the_load() -> None:
    d = decide(NOW, Measurements(5000, 0), [pool(in_season=None, is_on=True, owned=True)], CFG)
    assert d.action is Action.NONE and d.reasons["pool"] is Reason.SEASON_UNKNOWN


def test_season_and_usage_condition_must_both_hold() -> None:
    d = decide(NOW, Measurements(5000, 0), [pool(in_season=True, eligible=False)], CFG)
    assert d.reasons["pool"] is Reason.NOT_ELIGIBLE
    d = decide(NOW, Measurements(5000, 0), [pool(in_season=False, eligible=True)], CFG)
    assert d.reasons["pool"] is Reason.OUT_OF_SEASON


def test_regulable_out_of_season_gets_its_minimum() -> None:
    reg = Regulator(auto=True, current=1600, minimum=0, maximum=1600)
    load = heater(kind=LoadKind.REGULABLE, regulator=reg, is_on=True, actual_w=0, in_season=False)
    d = decide(NOW, Measurements(3000, 0), [load], CFG)
    assert d.limits["heater"] == 0 and d.reasons["heater"] is Reason.OUT_OF_SEASON


def test_on_demand_out_of_season_and_unmanaged() -> None:
    """Combinations: the season and Manage come before the request."""
    asked = pool(on_demand=True, request=True)
    d = decide(NOW, Measurements(5000, 0), [replace(asked, in_season=False)], CFG)
    assert d.reasons["pool"] is Reason.OUT_OF_SEASON and d.action is Action.NONE
    d = decide(NOW, Measurements(5000, 0), [replace(asked, managed=False)], CFG)
    assert d.reasons["pool"] is Reason.UNMANAGED and d.action is Action.NONE


# Priority until the minimum, urgency, grid fill and saturation


def pool_pump(**kw) -> LoadState:
    """A pool pump with a minimum: priority 3, 1 while the minimum is missing."""
    return LoadState(**{"id": "pool_pump", "priority": 3, "nominal_w": 530, "is_on": False, "min_priority": 1, **kw})


def water_heater(**kw) -> LoadState:
    """A water heater behind a diverter, priority 2, urgent priority 1, drawing nothing yet."""
    regulator = Regulator(auto=True, current=1600, minimum=0, maximum=1600)
    return LoadState(**{
        "id": "water_heater", "priority": 2, "nominal_w": 1600, "is_on": True, "actual_w": 0,
        "kind": LoadKind.REGULABLE, "regulator": regulator, "urgency_priority": 1, **kw,
    })


def test_priority_until_the_minimum_and_after() -> None:
    meas = Measurements(1100, 0)  # 1000 W: room for one of them
    pump = replace(pool_pump(), priority=5)
    # The minimum still missing: priority 1
    planned = replace(pump, min_pending=True)
    d = decide(NOW, meas, [planned, ac(priority=2)], CFG)
    assert planned.effective_priority == 1
    assert (d.action, d.load_id) == (Action.TURN_ON, "pool_pump")
    # Minimum met: back to priority 5
    d = decide(NOW, meas, [pump, ac(priority=2)], CFG)
    assert pump.effective_priority == 5
    assert (d.action, d.load_id) == (Action.TURN_ON, "ac") and d.reasons["pool_pump"] is Reason.NO_BUDGET


def test_priority_until_the_minimum_applies_in_any_hour_with_surplus() -> None:
    # Minimum missing in an hour the plan did not choose: the priority until the minimum
    # all the same. Using the sun now always means less grid later.
    pump = pool_pump(priority=5, min_pending=True, planned=False)
    assert pump.effective_priority == 1 and pump.plan_priority == 1
    d = decide(NOW, Measurements(1100, 0), [pump, ac(priority=2)], CFG)
    assert (d.action, d.load_id) == (Action.TURN_ON, "pool_pump")
    assert d.reasons["ac"] is Reason.NO_BUDGET


def test_urgency_puts_the_heater_ahead_of_a_minimum_and_then_lets_go() -> None:
    meas = Measurements(1200, 0)
    pump = pool_pump(min_pending=True)  # its minimum is missing: priority 1
    d = decide(NOW, meas, [water_heater(urgent=True), pump], CFG)
    # Urgent priority 1 against priority 1 until the minimum: the urgent load goes first,
    # and keeps what it could take up to its limit, so the pump does not start.
    assert water_heater(urgent=True).effective_priority == 1
    assert d.reasons["water_heater"] is Reason.FULL_POWER and d.limits["water_heater"] == 1600
    assert d.reasons["pool_pump"] is Reason.NO_BUDGET and d.action is Action.NONE
    d = decide(NOW, meas, [water_heater(), pump], CFG)  # urgency off: the normal order is back
    assert (d.action, d.load_id) == (Action.TURN_ON, "pool_pump")
    # A relay ahead does not limit it: the diverter gives way when the pump starts
    assert d.reasons["water_heater"] is Reason.FULL_POWER and d.limits["water_heater"] == 1600


def test_a_load_a_person_asked_for_goes_before_an_urgent_heater() -> None:
    # An AC at 1 with Before urgent loads, switched on by someone, against the urgent
    # heater at 1: the AC first.
    requested = ac(priority=1, on_demand=True, request=True, request_first=True)
    heater_ = water_heater(urgent=True)
    d = decide(NOW, Measurements(1200, 0), [heater_, requested], CFG)
    assert (d.action, d.load_id) == (Action.TURN_ON, "ac")
    # Without the option the urgent heater keeps the tie, as before.
    d2 = decide(NOW, Measurements(1200, 0), [heater_, replace(requested, request_first=False)], CFG)
    assert d2.action is Action.NONE and d2.reasons["ac"] is Reason.NO_BUDGET
    # Nobody asked for it: not eligible, and the heater has the sun.
    d = decide(NOW, Measurements(1200, 0), [heater_, replace(requested, request=False)], CFG)
    assert d.reasons["ac"] is Reason.WAITING_REQUEST
    assert d.limits["water_heater"] == 1600


def test_unsaturated_regulable_keeps_what_it_could_take() -> None:
    # Just started drawing less than offered: not saturated yet, the relay behind it waits.
    d = decide(NOW, Measurements(1200, 0), [water_heater(urgency_priority=None), ac()], CFG)
    assert d.reasons["ac"] is Reason.NO_BUDGET and d.action is Action.NONE
    assert d.saturated_since == {"water_heater": NOW} and d.saturated == ()


def test_saturated_regulable_lets_a_relay_through() -> None:
    # A thermostat cut: 0 W with surplus still exported for a minute.
    heater_ = water_heater(saturated_since=NOW - 60)
    d = decide(NOW, Measurements(1200, 0), [heater_, ac()], CFG)
    assert d.saturated == ("water_heater",)
    assert (d.action, d.load_id, d.reasons["ac"]) == (Action.TURN_ON, "ac", Reason.FITS)


def test_regulable_at_full_output_is_saturated() -> None:
    # Drawing all it can (1550 W at 100 %, close to its limit): what it cannot take is free for the relay.
    reg = Regulator(auto=True, current=1600, minimum=0, maximum=1600, output=100)
    heater_ = water_heater(actual_w=1550, regulator=reg, saturated_since=NOW - 60)
    d = decide(NOW, Measurements(1100, 0), [heater_, ac()], CFG)
    assert d.saturated == ("water_heater",) and d.reasons["ac"] is Reason.FITS
    # The same draw at 60 %: it could take up to its limit, the relay waits
    reg = replace(reg, output=60)
    d = decide(NOW, Measurements(1100, 0), [replace(heater_, regulator=reg), ac()], CFG)
    assert d.saturated == () and d.saturated_since == {} and d.reasons["ac"] is Reason.NO_BUDGET


def test_grid_fill_switches_on_without_surplus_or_on_delay() -> None:
    load = pool_pump(grid_fill=Reason.GRID_FILL, min_pending=True, on_delay=300)
    d = decide(NOW, Measurements(0, 300), [load, ac()], CFG)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_ON, "pool_pump", Reason.GRID_FILL)
    d = decide(NOW, Measurements(0, 300), [replace(load, grid_fill=Reason.GRID_FILL_NO_PRICE)], CFG)
    assert d.reason is Reason.GRID_FILL_NO_PRICE


def test_grid_fill_respects_min_off_time() -> None:
    load = pool_pump(grid_fill=Reason.GRID_FILL, min_off=600, last_change=NOW - 60)
    d = decide(NOW, Measurements(0, 300), [load], CFG)
    assert d.action is Action.NONE and d.reasons["pool_pump"] is Reason.MIN_OFF_TIME


def test_grid_fill_power_is_not_surplus() -> None:
    # On from the grid: its 530 W are not added back to the budget, so the AC cannot use them.
    load = pool_pump(is_on=True, grid_fill=Reason.GRID_FILL)
    assert compute_budget(Measurements(0, 530), [load], CFG) == -630
    d = decide(NOW, Measurements(0, 530), [load, ac()], CFG)
    assert d.desired == {"pool_pump": True, "ac": False} and d.action is Action.NONE


def test_grid_fill_stays_under_the_contracted_power() -> None:
    cfg = replace(CFG, grid_limit=8200)  # 9200 W contracted, 1000 W margin
    load = pool_pump(grid_fill=Reason.GRID_FILL)
    d = decide(NOW, Measurements(0, 7800), [load], cfg)
    assert d.action is Action.NONE and d.reasons["pool_pump"] is Reason.GRID_LIMIT
    d = decide(NOW, Measurements(0, 7600), [load], cfg)
    assert (d.action, d.load_id) == (Action.TURN_ON, "pool_pump")
    # Already on and the house now draws more: switched off at once (no off delay)
    on = replace(load, is_on=True, off_delay=300)
    d = decide(NOW, Measurements(0, 8500), [on], cfg)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_OFF, "pool_pump", Reason.GRID_LIMIT)


# Without solar production


def test_night_leaves_alone_what_solarsplit_did_not_switch_on() -> None:
    # Deficit at night: an on-demand AC with a request and a pump switched on by an automation stay on.
    asked = ac(is_on=True, on_demand=True, request=True, owned=True, solar=False)
    by_hand = pool(is_on=True, owned=False, solar=False)
    d = decide(NOW, Measurements(0, 2000), [by_hand, asked], CFG)
    assert d.action is Action.NONE
    assert d.reasons == {"pool": Reason.NO_SOLAR, "ac": Reason.NO_SOLAR}
    assert compute_budget(Measurements(0, 2000), [by_hand, asked], CFG) == -2100  # not reassigned


def test_night_switches_off_what_solarsplit_switched_on_by_surplus() -> None:
    mine = pool(is_on=True, owned=True, solar=False, off_delay=30, off_since=NOW - 30)
    d = decide(NOW, Measurements(0, 400), [mine], CFG)
    assert (d.action, d.load_id, d.reasons["pool"]) == (Action.TURN_OFF, "pool", Reason.NO_BUDGET)


def test_night_switches_nothing_on_by_surplus() -> None:
    d = decide(NOW, Measurements(3000, 0), [pool(solar=False)], CFG)  # a reading glitch, a battery...
    assert d.action is Action.NONE and d.reasons["pool"] is Reason.NO_SOLAR


def test_night_grid_fill_follows_its_plan() -> None:
    d = decide(NOW, Measurements(0, 300), [pool_pump(solar=False, grid_fill=Reason.GRID_FILL)], CFG)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_ON, "pool_pump", Reason.GRID_FILL)


def test_night_gives_a_regulable_load_its_maximum_and_writes_nothing_else() -> None:
    lowered = replace(heater_load(0, current=400, lowered=True), solar=False)
    d = decide(NOW, Measurements(0, 300), [lowered], CFG)
    assert d.reasons["water_heater"] is Reason.NO_SOLAR and d.limits == {} and d.writes == {"water_heater": 1600}
    at_max = replace(heater_load(1500), solar=False)  # heating from the grid for TankWise
    d = decide(NOW, Measurements(0, 1500), [at_max], CFG)
    assert d.writes == {} and compute_budget(Measurements(0, 1500), [at_max], CFG) == -1600


# Hold: a maintenance window, or a grid reading that has just changed of sensor


def test_hold_switches_nothing_even_with_the_on_delay_met() -> None:
    # The on delay ran out just as maintenance started: nothing is switched, and the mark resets.
    load = pool(on_delay=60, on_since=NOW - 120)
    assert decide(NOW, Measurements(1000, 0), [load], CFG).action is Action.TURN_ON
    d = decide(NOW, Measurements(1000, 0), [load], CFG, hold=Reason.MAINTENANCE)
    assert (d.action, d.load_id, d.reason) == (Action.NONE, None, Reason.MAINTENANCE)
    assert d.desired == {"pool": True} and d.reasons["pool"] is Reason.MAINTENANCE
    assert d.on_since == {} and d.budget == 900
    # Afterwards the delay must be met again, from scratch.
    after = decide(NOW + 5, Measurements(1000, 0), [replace(load, on_since=None)], CFG)
    assert after.action is Action.NONE and after.reasons["pool"] is Reason.ON_DELAY
    assert after.on_since == {"pool": NOW + 5}


def test_hold_switches_nothing_off_and_resets_the_off_delay() -> None:
    load = pool(is_on=True, owned=True, off_delay=30, off_since=NOW - 60)
    assert decide(NOW, Measurements(0, 900), [load], CFG).action is Action.TURN_OFF
    d = decide(NOW, Measurements(0, 900), [load], CFG, hold=Reason.MAINTENANCE)
    assert d.action is Action.NONE and d.off_since == {} and d.reasons["pool"] is Reason.MAINTENANCE


def test_hold_stops_grid_fill_and_a_global_shutdown() -> None:
    fill = pool(grid_fill=Reason.GRID_FILL, min_pending=True)
    assert decide(NOW, Measurements(0, 300), [fill], CFG).action is Action.TURN_ON
    d = decide(NOW, Measurements(0, 300), [fill], CFG, hold=Reason.MAINTENANCE)
    assert d.action is Action.NONE and d.reasons["pool"] is Reason.MAINTENANCE
    shutdown = ac(is_on=True, owned=True, global_ok=False)
    assert decide(NOW, Measurements(0, 0), [shutdown], CFG).action is Action.TURN_OFF
    assert decide(NOW, Measurements(0, 0), [shutdown], CFG, hold=Reason.SOURCE_CHANGE).action is Action.NONE


def test_hold_leaves_loads_that_want_no_change_with_their_reason() -> None:
    d = decide(NOW, Measurements(100, 0), [pool(is_on=True, actual_w=700), ac()], CFG, hold=Reason.MAINTENANCE)
    assert d.reasons == {"pool": Reason.FITS, "ac": Reason.NO_BUDGET}
    assert (d.action, d.reason) == (Action.NONE, Reason.MAINTENANCE)


# ----------------------------------------------------------------------
# Requests of a cooperative participant: safety stop, run and hold
# ----------------------------------------------------------------------


def test_safety_stop_switches_off_at_once_and_never_on() -> None:
    """No minimum on time, no off delay, no settle time, no maintenance hold; and no surplus switches it on."""
    pump = LoadState("pump", 1, 530, True, owned=True, min_on=1800, off_delay=300, last_change=990.0, stop=True)
    decision = decide(1000.0, Measurements(2000, 0), [pump], EngineConfig(), last_action=995.0, hold=Reason.MAINTENANCE)
    assert (decision.action, decision.load_id, decision.reason) == (Action.TURN_OFF, "pump", Reason.SAFETY_STOP)
    off = LoadState("pump", 1, 530, False, stop=True, run=True, hold=True)
    decision = decide(2000.0, Measurements(3000, 0), [off], EngineConfig())
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.SAFETY_STOP
    assert decision.desired["pump"] is False


def test_run_request_switches_on_whatever_the_surplus() -> None:
    """At night, with its daily target met and out of its conditions: on, and its power is not surplus."""
    pump = LoadState(
        "pump", 1, 530, False, run=True, solar=False, target_done=True, eligible=False, global_ok=False,
        on_delay=300,
    )
    other = LoadState("other", 2, 400, True, owned=True, actual_w=400)
    decision = decide(1000.0, Measurements(0, 900), [pump, other], EngineConfig())
    assert (decision.action, decision.load_id, decision.reason) == (Action.TURN_ON, "pump", Reason.RUN_REQUEST)
    running = LoadState("pump", 1, 530, True, owned=True, actual_w=530, run=True, solar=False)
    assert not running.controlled
    assert compute_budget(Measurements(0, 530), [running], EngineConfig()) == -630
    decision = decide(1000.0, Measurements(0, 530), [running], EngineConfig())
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.RUN_REQUEST


def test_run_request_waits_for_the_minimum_off_time_only() -> None:
    pump = LoadState("pump", 1, 530, False, run=True, min_off=600, last_change=900.0)
    decision = decide(1000.0, Measurements(0, 0), [pump], EngineConfig(), last_action=999.0)
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.MIN_OFF_TIME
    decision = decide(1600.0, Measurements(0, 0), [pump], EngineConfig(), last_action=1599.0)
    assert decision.action is Action.TURN_ON  # the settle time does not hold a request


def test_run_request_works_with_the_grid_unknown_or_the_export_limited() -> None:
    pump = LoadState("pump", 1, 530, False, run=True)
    assert decide(1000.0, None, [pump], EngineConfig()).action is Action.TURN_ON
    assert decide(1000.0, Measurements(0, 0), [pump], EngineConfig(), active=False).action is Action.TURN_ON
    # Not with the master switch off: the loop leaves every load as it is.
    paused = decide(1000.0, Measurements(0, 0), [pump], EngineConfig(), active=False, direct=False)
    assert paused.action is Action.NONE and paused.reason is Reason.PAUSED and paused.desired == {}


def test_requests_give_way_to_the_power_limit() -> None:
    cfg = EngineConfig(grid_limit=3000)
    pump = LoadState("pump", 1, 530, False, run=True)
    decision = decide(1000.0, Measurements(0, 2800), [pump], cfg)
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.GRID_LIMIT
    held = LoadState("pump", 1, 530, True, owned=True, hold=True, last_change=0.0)
    decision = decide(1000.0, Measurements(0, 3200), [held], cfg)
    assert (decision.action, decision.reason) == (Action.TURN_OFF, Reason.GRID_LIMIT)


def test_hold_keeps_a_load_on_but_never_switches_it_on() -> None:
    held = LoadState("pump", 1, 530, True, owned=True, actual_w=530, hold=True, target_done=True)
    decision = decide(1000.0, Measurements(0, 900), [held], EngineConfig())
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.HOLD
    off = LoadState("pump", 1, 530, False, hold=True)
    decision = decide(1000.0, Measurements(0, 900), [off], EngineConfig())
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.NO_BUDGET


def test_requests_do_not_touch_a_load_that_is_not_ours() -> None:
    """Not managed, manual or blocked by an external switch-off: the walk says why, nothing is switched."""
    for extra, reason in (
        ({"managed": False}, Reason.UNMANAGED), ({"manual": True}, Reason.MANUAL),
        ({"switched_off": True}, Reason.SWITCHED_OFF), ({"available": False}, Reason.UNAVAILABLE),
    ):
        pump = LoadState("pump", 1, 530, False, run=True, **extra)
        decision = decide(1000.0, Measurements(0, 0), [pump], EngineConfig())
        assert decision.action is Action.NONE and decision.reasons["pump"] is reason


def test_a_run_request_at_night_keeps_the_load_on_whatever_the_budget() -> None:
    """A real night: the pump asked to run with the house importing 1.2 kW, for well over 30 minutes."""
    cfg = EngineConfig()
    pump = LoadState(
        "pump", 1, 460, False, run=True, solar=False, min_on=900, min_off=300, on_delay=300, off_delay=120,
    )
    decision = decide(0.0, Measurements(0, 1230), [pump], cfg)
    assert (decision.action, decision.reason, decision.budget) == (Action.TURN_ON, Reason.RUN_REQUEST, -1330)
    last_action, requested = 0.0, False
    for now in range(5, 2405, 5):  # 40 minutes of cycles
        running = replace(
            pump, is_on=True, owned=True, actual_w=460, last_change=0.0, requested=requested,
        )
        decision = decide(float(now), Measurements(0, 1690), [running], cfg, last_action=last_action)
        assert decision.action is Action.NONE, now
        assert decision.reasons["pump"] is Reason.RUN_REQUEST and decision.off_since == {}
        requested = "pump" in decision.requested
    assert requested


def test_the_end_of_a_request_at_night_switches_off_for_that_reason() -> None:
    """Never for lack of budget, and without the off delay: the stop was announced while the request ran."""
    cfg = EngineConfig()
    over = LoadState(
        "pump", 1, 460, True, owned=True, actual_w=460, solar=False, requested=True,
        min_on=900, off_delay=120, last_change=0.0,
    )
    decision = decide(1500.0, Measurements(0, 1690), [over], cfg, last_action=0.0)
    assert (decision.action, decision.load_id, decision.reason) == (Action.TURN_OFF, "pump", Reason.REQUEST_END)
    assert decision.requested == ("pump",)  # until it is seen off
    # The minimum on time still protects the motor.
    short = replace(over, last_change=1000.0)
    decision = decide(1500.0, Measurements(0, 1690), [short], cfg, last_action=1000.0)
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.MIN_ON_TIME
    assert decision.requested == ("pump",)
    # Once off, the mark ends and the night rule leaves it alone.
    off = replace(over, is_on=False, requested=False)
    decision = decide(1600.0, Measurements(0, 1230), [off], cfg, last_action=1500.0)
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.NO_SOLAR
    assert decision.requested == ()


def test_a_hold_that_ends_at_night_is_a_request_that_ends() -> None:
    held = LoadState("pump", 1, 460, True, owned=True, actual_w=460, solar=False, hold=True, last_change=0.0)
    decision = decide(1000.0, Measurements(0, 1690), [held], EngineConfig())
    assert decision.reasons["pump"] is Reason.HOLD and decision.requested == ("pump",)
    decision = decide(1005.0, Measurements(0, 1690), [replace(held, hold=False, requested=True)], EngineConfig())
    assert (decision.action, decision.reason) == (Action.TURN_OFF, Reason.REQUEST_END)


def test_a_request_that_ends_leaves_alone_what_is_not_ours_or_has_another_reason_to_run() -> None:
    cfg = EngineConfig()
    base = LoadState(
        "pump", 1, 460, True, owned=True, actual_w=460, solar=False, requested=True, last_change=0.0,
    )
    # Somebody else switched it on before the request: it is not ours to switch off.
    decision = decide(1000.0, Measurements(0, 1690), [replace(base, owned=False)], cfg)
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.NO_SOLAR
    # Not managed any more, or changed by hand: left as it is.
    for extra, reason in (({"managed": False}, Reason.UNMANAGED), ({"manual": True}, Reason.MANUAL)):
        decision = decide(1000.0, Measurements(0, 1690), [replace(base, **extra)], cfg)
        assert decision.action is Action.NONE and decision.reasons["pump"] is reason
    # The plan buys this hour from the grid: it goes on with its plan, and the mark ends.
    decision = decide(1000.0, Measurements(0, 1690), [replace(base, grid_fill=Reason.GRID_FILL)], cfg)
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.GRID_FILL
    assert decision.requested == ()
    # Another request is still active: it rules.
    decision = decide(1000.0, Measurements(0, 1690), [replace(base, run=True)], cfg)
    assert decision.action is Action.NONE and decision.reasons["pump"] is Reason.RUN_REQUEST
    # Maintenance holds this switch-off like any other.
    decision = decide(1000.0, Measurements(0, 1690), [base], cfg, hold=Reason.MAINTENANCE)
    assert (decision.action, decision.reason) == (Action.NONE, Reason.MAINTENANCE)
    assert decision.reasons["pump"] is Reason.MAINTENANCE and decision.requested == ("pump",)
    # The master switch is off: nothing is switched, and the mark is kept for later.
    decision = decide(1000.0, Measurements(0, 1690), [base], cfg, active=False, direct=False)
    assert decision.action is Action.NONE and decision.requested == ("pump",)
    # The grid is unknown: the end of a request needs no reading, like the request itself.
    decision = decide(1000.0, None, [base], cfg)
    assert (decision.action, decision.reason) == (Action.TURN_OFF, Reason.REQUEST_END)


def test_with_sun_the_end_of_a_request_goes_back_to_the_surplus_as_before() -> None:
    """Nothing changes in the day: the load follows the budget, with its delays, and the mark ends."""
    cfg = EngineConfig()
    over = LoadState(
        "pump", 1, 460, True, owned=True, actual_w=460, requested=True, off_delay=120, last_change=0.0,
    )
    plenty = decide(1000.0, Measurements(900, 0), [over], cfg)
    assert plenty.action is Action.NONE and plenty.reasons["pump"] is Reason.FITS and plenty.requested == ()
    short = decide(1000.0, Measurements(0, 400), [over], cfg)
    assert short.action is Action.NONE and short.reasons["pump"] is Reason.OFF_DELAY
    assert short.off_since == {"pump": 1000.0} and short.requested == ()
    late = decide(1120.0, Measurements(0, 400), [replace(over, requested=False, off_since=1000.0)], cfg)
    assert (late.action, late.reason) == (Action.TURN_OFF, Reason.NO_BUDGET)
    # And exactly what a load without the mark does.
    plain = replace(over, requested=False)
    for meas in (Measurements(900, 0), Measurements(0, 400)):
        with_mark, without = decide(1000.0, meas, [over], cfg), decide(1000.0, meas, [plain], cfg)
        assert replace(with_mark, requested=()) == replace(without, requested=())


def test_maintenance_holds_every_switch_in_every_mode() -> None:
    """Normal, without production, urgent, with the export limited: no switch on, no switch off."""
    cfg = EngineConfig(grid_limit=3000)
    cases = [
        # normal: plenty of surplus for a load that is off, none for one that is on
        (Measurements(2000, 0), [pool()], {}),
        (Measurements(0, 900), [pool(is_on=True, owned=True, last_change=0.0)], {}),
        # urgent
        (Measurements(2000, 0), [pool(urgent=True, urgency_priority=1)], {}),
        # no production: a run request, its end, grid fill and its end
        (Measurements(0, 1200), [pool(run=True, solar=False)], {}),
        (Measurements(0, 1200), [pool(is_on=True, owned=True, solar=False, requested=True, last_change=0.0)], {}),
        (Measurements(0, 1200), [pool(solar=False, grid_fill=Reason.GRID_FILL)], {}),
        (Measurements(0, 1200), [pool(is_on=True, owned=True, solar=False, last_change=0.0)], {}),
        # the export is limited and the loop is not sharing: requests still come
        (Measurements(0, 0), [pool(run=True)], {"active": False}),
        (Measurements(0, 3500), [pool(is_on=True, owned=True, hold=True, last_change=0.0)], {"active": False}),
        # a global shutdown
        (Measurements(2000, 0), [pool(is_on=True, owned=True, global_ok=False, last_change=0.0)], {}),
    ]
    for meas, loads, kwargs in cases:
        free = decide(NOW, meas, loads, cfg, **kwargs)
        assert free.action is not Action.NONE, loads  # it would switch without the window
        held = decide(NOW, meas, loads, cfg, hold=Reason.MAINTENANCE, **kwargs)
        assert held.action is Action.NONE and held.load_id is None, loads
        assert held.on_since == {} and held.off_since == {}
        assert held.reason is Reason.MAINTENANCE and held.reasons["pool"] is Reason.MAINTENANCE


def test_hot_water_at_risk_is_walked_first_and_the_rank_breaks_ties() -> None:
    heater = LoadState("heater", 5, 1600, True, urgent=True, urgency_priority=3, hot_water=True)
    pump = LoadState("pump", 1, 530, False, urgent=True, urgency_priority=1)
    assert min([pump, heater], key=lambda load: load.order).id == "heater"
    calm = replace(heater, urgent=False)
    assert min([pump, calm], key=lambda load: load.order).id == "pump"
    a, b = LoadState("a", 2, 100, False, rank=2), LoadState("b", 2, 100, False, rank=0)
    assert min([a, b], key=lambda load: load.order).id == "b"


# ----------------------------------------------------------------------
# The surplus of this instant must cover a load that is about to be switched on
# ----------------------------------------------------------------------


def pump(**kw) -> LoadState:
    return LoadState(**{"id": "pump", "priority": 1, "nominal_w": 530, "is_on": False, "on_delay": 300, **kw})


def diverter(**kw) -> LoadState:
    regulator = Regulator(auto=True, current=2000, minimum=0, maximum=2000)
    return LoadState(**{
        "id": "diverter", "priority": 2, "nominal_w": 2000, "is_on": True, "kind": LoadKind.REGULABLE,
        "regulator": regulator, **kw,
    })


def test_surplus_gone_this_instant_holds_the_switch_on() -> None:
    # A real case: the wait was over, the smoothed budget still said 1296 W, and the grid
    # was already importing 310 W.
    waited = pump(on_since=NOW - 300, min_on=900)
    d = decide(NOW, Measurements(1396, 0, 0, 310), [waited], CFG)
    assert d.budget == 1296
    assert d.action is Action.NONE
    assert d.desired["pump"] is True
    assert d.reasons["pump"] is Reason.ON_DELAY
    assert d.on_since == {"pump": NOW - 300}  # the mark is kept


def test_surplus_back_in_the_next_cycle_switches_on_without_waiting_again() -> None:
    first = decide(NOW, Measurements(1396, 0, 0, 310), [pump(on_since=NOW - 300)], CFG)
    again = pump(on_since=first.on_since["pump"])
    d = decide(NOW + 5, Measurements(1396, 0, 1396, 0), [again], CFG)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_ON, "pump", Reason.FITS)


def test_surplus_really_gone_drops_the_mark_as_always() -> None:
    d = decide(NOW + 10, Measurements(655, 0, 0, 310), [pump(on_since=NOW - 300)], CFG)
    assert d.reasons["pump"] is Reason.NO_BUDGET
    assert d.on_since == {}


def test_instant_surplus_threshold_is_the_nominal_power_without_the_on_margin() -> None:
    # 630 W exported now, less the 100 W of safety margin: exactly the 530 W of the load.
    d = decide(NOW, Measurements(1396, 0, 630, 0), [pump(on_since=NOW - 300)], CFG)
    assert (d.action, d.load_id) == (Action.TURN_ON, "pump")
    d = decide(NOW, Measurements(1396, 0, 629, 0), [pump(on_since=NOW - 300)], CFG)
    assert d.action is Action.NONE and d.reasons["pump"] is Reason.ON_DELAY


def test_power_of_a_regulable_load_behind_counts_as_instant_surplus() -> None:
    # The diverter behind absorbs 900 W, so only 50 W are exported: that power is surplus.
    loads = [pump(on_since=NOW - 300), diverter(actual_w=900)]
    d = decide(NOW, Measurements(50, 0, 50, 0), loads, CFG)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_ON, "pump", Reason.FITS)


def test_reserve_of_an_unsaturated_regulable_load_ahead_is_not_instant_surplus() -> None:
    # The diverter ahead draws 500 W and may take up to 2000 W: what it reserves is its own.
    # Counting only what it draws, 700 + 500 - 100 - 500 = 600 W would switch the pump on.
    loads = [diverter(priority=1, actual_w=500), pump(priority=2, on_since=NOW - 300)]
    d = decide(NOW, Measurements(2600, 0, 700, 0), loads, CFG)
    assert d.desired["pump"] is True  # the smoothed budget leaves 1000 W behind the diverter
    assert d.action is Action.NONE
    assert d.reasons["pump"] is Reason.ON_DELAY
    assert d.on_since == {"pump": NOW - 300}


def test_a_load_held_by_the_instant_surplus_keeps_its_reserve() -> None:
    big = pool(nominal_w=1000, on_since=NOW - 300, on_delay=300)
    small = ac(nominal_w=300, priority=2, on_since=NOW - 300, on_delay=300)
    # Smoothed: both fit. Now: 800 W, not enough for the first one, and the second
    # one cannot take what the first one reserves.
    d = decide(NOW, Measurements(1700, 0, 900, 0), [big, small], CFG)
    assert d.desired == {"pool": True, "ac": True}
    assert d.action is Action.NONE
    assert d.reasons == {"pool": Reason.ON_DELAY, "ac": Reason.ON_DELAY}
    assert d.on_since == {"pool": NOW - 300, "ac": NOW - 300}
    # Without the reserve of the first one, the 800 W would have switched the second one on.
    d = decide(NOW, Measurements(1700, 0, 900, 0), [small], CFG)
    assert (d.action, d.load_id) == (Action.TURN_ON, "ac")
    d = decide(NOW, Measurements(1700, 0, 1500, 0), [big, small], CFG)
    assert (d.action, d.load_id) == (Action.TURN_ON, "pool")


def test_without_instant_readings_the_smoothed_budget_decides_alone() -> None:
    d = decide(NOW, Measurements(1396, 0), [pump(on_since=NOW - 300)], CFG)
    assert (d.action, d.load_id) == (Action.TURN_ON, "pump")
    d = decide(NOW, Measurements(1396, 0, None, 310), [pump(on_since=NOW - 300)], CFG)
    assert (d.action, d.load_id) == (Action.TURN_ON, "pump")


def test_instant_surplus_does_not_hold_grid_fill_nor_a_run_request() -> None:
    importing = Measurements(0, 310, 0, 310)
    d = decide(NOW, importing, [pump(grid_fill=Reason.GRID_FILL, min_pending=True)], CFG)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_ON, "pump", Reason.GRID_FILL)
    d = decide(NOW, importing, [pump(run=True)], CFG)
    assert (d.action, d.load_id, d.reason) == (Action.TURN_ON, "pump", Reason.RUN_REQUEST)
    # A hold keeps a load on, and no switch-off looks at the instant surplus.
    d = decide(NOW, importing, [pump(is_on=True, hold=True, actual_w=530)], CFG)
    assert d.action is Action.NONE and d.reasons["pump"] is Reason.HOLD
    on = pump(is_on=True, actual_w=530, average_w=530)
    d = decide(NOW, Measurements(200, 0, 0, 2000), [on], CFG)
    assert d.action is Action.NONE and d.desired["pump"] is True
