"""Grid-feed loads in the engine, without Home Assistant.

An EV charger regulates itself from the grid power it is told (6 to 16 A at 241 V). Ahead of
it there are a water heater behind a diverter (regulable, up to 1600 W) and a pool pump
(relay, 530 W); behind it, an air conditioner (relay, 900 W). The grid the charger is told is
the real one plus what the loads ahead of it still claim. Grid values are in W, positive
import and negative export, as published.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import pytest

from custom_components.solarsplit.engine import (
    Action,
    EngineConfig,
    GridFeed,
    LoadKind,
    LoadState,
    Measurements,
    Reason,
    Regulator,
    decide,
)

CFG = EngineConfig(safety_margin=100, on_margin=100, import_tolerance=150, settle_time=30)
NOW = 10_000.0
VOLTS = 241.0
MIN_W, MAX_W = 6 * VOLTS, 16 * VOLTS  # 1446 W and 3856 W
HEATER_W, PUMP_W = 1600.0, 530.0


def heater(draws: float, limit: float = HEATER_W, **kw) -> LoadState:
    return LoadState(**{
        "id": "heater", "priority": 1, "nominal_w": HEATER_W, "is_on": True, "actual_w": draws,
        "kind": LoadKind.REGULABLE,
        "regulator": Regulator(auto=True, current=limit, minimum=0, maximum=HEATER_W, output=100 * draws / HEATER_W),
        **kw,
    })


def pump(**kw) -> LoadState:
    return LoadState(**{"id": "pump", "priority": 2, "nominal_w": PUMP_W, "is_on": False, "on_delay": 60, **kw})


def charger(draws: float = 0.0, **kw) -> LoadState:
    return LoadState(**{
        "id": "charger", "priority": 3, "nominal_w": MAX_W, "is_on": draws > 50, "actual_w": draws,
        "kind": LoadKind.GRID_FEED, "feed": GridFeed(MIN_W, MAX_W), **kw,
    })


def ac(**kw) -> LoadState:
    return LoadState(**{"id": "ac", "priority": 4, "nominal_w": 900, "is_on": False, **kw})


def grid(net: float) -> Measurements:
    """Measurements from the grid power: positive import, negative export."""
    return Measurements(max(-net, 0.0), max(net, 0.0))


# ---------------------------------------------------------------------------
# The virtual grid: the real one plus what the loads ahead still claim
# ---------------------------------------------------------------------------


def test_regulable_load_ahead_that_is_not_saturated_reserves_what_it_could_take() -> None:
    # The charger won the race: it draws 2000 W and the heater only 1000 W of its 1600 W.
    d = decide(NOW, grid(0), [heater(1000), charger(2000)], CFG)
    feed = d.feeds["charger"]
    assert (feed.real, feed.reserve, feed.virtual) == (0, 600, 600)
    assert feed.sources == (("heater", 600),)
    # Told it imports 600 W, the charger gives them back and the diverter takes them.
    assert d.reasons["charger"] is Reason.GRID_FEED_RESERVED
    assert d.desired == {} and d.action is Action.NONE  # never switched


def test_regulable_load_ahead_that_can_take_everything_leaves_the_charger_nothing() -> None:
    # 800 W of surplus in all, less than the heater's limit: the whole of it is the heater's.
    d = decide(NOW, grid(-800), [heater(0), charger(0)], CFG)
    assert d.feeds["charger"].virtual == pytest.approx(-100)  # only the safety margin is left
    assert d.reasons["charger"] is Reason.NO_BUDGET


def test_saturated_regulable_load_ahead_reserves_nothing() -> None:
    # The heater is at its maximum: what is exported beyond it is the charger's.
    full_power = heater(HEATER_W, saturated_since=NOW - CFG.saturation_time)
    d = decide(NOW, grid(-1700), [full_power, charger()], CFG)
    assert d.feeds["charger"].reserve == 0 and d.feeds["charger"].virtual == -1700
    assert d.reasons["charger"] is Reason.GRID_FEED
    # Its thermostat has cut: it draws nothing with 3000 W exported, for the saturation time.
    cut = replace_output(heater(0, saturated_since=NOW - CFG.saturation_time), 0)
    d = decide(NOW, grid(-3000), [cut, charger()], CFG)
    assert d.saturated == ("heater",) and d.feeds["charger"].virtual == -3000


def replace_output(load: LoadState, output: float | None) -> LoadState:
    regulator = Regulator(**{**load.regulator.__dict__, "output": output})
    return LoadState(**{**load.__dict__, "regulator": regulator})


def test_heater_stays_saturated_when_the_charger_takes_the_surplus_it_left() -> None:
    # Thermostat cut, seen in the 3000 W exported. The charger then takes them: nothing is
    # exported any more, but that is still surplus the heater left, not a reason to reserve again.
    since = NOW - CFG.saturation_time
    cut = replace_output(heater(0, saturated_since=since), None)
    d = decide(NOW, grid(-50), [cut, charger(2950)], CFG)
    assert d.saturated == ("heater",) and d.feeds["charger"].reserve == 0
    # The thermostat closes again and the diverter takes what it finds: the heater is first
    # again, and the charger is told to give the rest back.
    back = replace_output(heater(120, saturated_since=since), None)
    d = decide(NOW, grid(0), [back, charger(2880)], CFG)
    assert d.saturated == () and d.feeds["charger"].reserve == HEATER_W - 120
    # A relay behind the heater does not count: only a load that follows the grid it is told.
    d = decide(NOW, grid(-50), [cut, ac(is_on=True, owned=True)], CFG)
    assert d.saturated == ()


def test_peer_says_the_tank_takes_no_heat_nothing_is_reserved() -> None:
    # No waiting and no export needed: the charger already draws everything.
    cut = replace_output(heater(0, accepts=False), None)
    d = decide(NOW, grid(-3000), [cut, charger()], CFG)
    assert d.saturated == ("heater",) and d.feeds["charger"].virtual == -3000
    d = decide(NOW, grid(-50), [cut, charger(2950)], CFG)
    assert d.saturated == ("heater",) and d.feeds["charger"].reserve == 0
    # No mark is kept: nothing of it is left when the tank takes heat again.
    assert d.saturated_since == {}


def test_peer_says_the_tank_takes_heat_the_reserve_is_back_at_0_w() -> None:
    # The thermostat closed again, with the charger drawing the whole surplus: nothing is
    # exported and the heater draws nothing, but its place is its own again at once.
    closed = replace_output(heater(0, accepts=True), None)
    d = decide(NOW, grid(-50), [closed, charger(2950)], CFG)
    assert d.saturated == () and d.feeds["charger"].reserve == HEATER_W
    assert d.feeds["charger"].virtual == HEATER_W - 50  # told to give 1550 W back
    # A mark from before (seen in the surplus, kept by what the charger drew) is long past
    # its time: it does not hold the heater back either.
    old = replace_output(heater(0, accepts=True, saturated_since=NOW - 3600), None)
    d = decide(NOW, grid(-50), [old, charger(2950)], CFG)
    assert d.saturated == () and d.feeds["charger"].reserve == HEATER_W


def test_peer_says_the_tank_takes_heat_but_it_leaves_the_surplus() -> None:
    # TankWise may be wrong (a thermostat it has not seen open). Offered 3000 W, the heater
    # takes none for the saturation time: saturated, as without a peer.
    cut = replace_output(heater(0, accepts=True), None)
    d = decide(NOW, grid(-3000), [cut, charger()], CFG)
    assert d.saturated == () and d.feeds["charger"].reserve == HEATER_W
    since = d.saturated_since["heater"]
    cut = replace_saturated(cut, since)
    d = decide(NOW + CFG.saturation_time, grid(-3000), [cut, charger()], CFG)
    assert d.saturated == ("heater",) and d.feeds["charger"].reserve == 0
    # The charger takes it; that lasts for a while...
    later = NOW + CFG.saturation_time + CFG.peer_retry - 5
    d = decide(later, grid(-50), [cut, charger(2950)], CFG)
    assert d.saturated == ("heater",) and d.saturated_since == {"heater": since}
    # ...and then the heater is offered the surplus again.
    d = decide(later + 5, grid(-50), [cut, charger(2950)], CFG)
    assert d.saturated == () and d.feeds["charger"].reserve == HEATER_W


def test_learned_power_of_the_element_is_the_most_it_claims() -> None:
    # Limit 1600 W, but the element draws 1300 W: nothing more is kept for it.
    d = decide(NOW, grid(-3000), [replace_output(heater(0, rated_w=1300.0), None), charger()], CFG)
    assert d.feeds["charger"].reserve == 1300
    drawing = replace_output(heater(1300, rated_w=1300.0), None)
    d = decide(NOW, grid(-1700), [drawing, charger()], CFG)
    assert d.feeds["charger"].reserve == 0 and "heater" not in d.saturated_since
    # Without it, the 300 W under its limit while exporting look like a thermostat cut.
    d = decide(NOW, grid(-1700), [replace_output(heater(1300), None), charger()], CFG)
    assert d.feeds["charger"].reserve == 300 and "heater" in d.saturated_since
    # A learned power above the limit changes nothing.
    d = decide(NOW, grid(-3000), [replace_output(heater(0, rated_w=2000.0), None), charger()], CFG)
    assert d.feeds["charger"].reserve == HEATER_W


def test_regulable_load_ahead_reserves_until_its_thermostat_cut_is_seen() -> None:
    cut = replace_output(heater(0), None)
    d = decide(NOW, grid(-3000), [cut, charger()], CFG)
    assert d.feeds["charger"].reserve == HEATER_W and d.feeds["charger"].virtual == -1400
    d = decide(NOW + 60, grid(-3000), [replace_saturated(cut, d.saturated_since["heater"]), charger()], CFG)
    assert d.feeds["charger"].reserve == 0


def replace_saturated(load: LoadState, since: float | None) -> LoadState:
    return LoadState(**{**load.__dict__, "saturated_since": since})


def test_relay_ahead_waiting_to_start_reserves_its_power() -> None:
    # The pump has not met its objective and the charger uses the surplus it needs to start.
    d = decide(NOW, grid(-100), [pump(), charger(2000)], CFG)
    assert d.desired["pump"] and d.reasons["pump"] is Reason.ON_DELAY
    feed = d.feeds["charger"]
    assert feed.sources == (("pump", PUMP_W),) and feed.virtual == 430
    # Once it is on its draw is in the real grid: nothing more to reserve.
    d = decide(NOW, grid(-100), [pump(is_on=True, owned=True), charger(1470)], CFG)
    assert d.feeds["charger"].reserve == 0 and d.feeds["charger"].virtual == -100


@pytest.mark.parametrize("off", [{"target_done": True}, {"eligible": False}, {"managed": False}, {"manual": True}])
def test_relay_ahead_that_will_not_start_reserves_nothing(off: dict) -> None:
    d = decide(NOW, grid(-100), [pump(**off), charger(2000)], CFG)
    assert d.feeds["charger"].reserve == 0


def test_relay_ahead_without_surplus_for_it_reserves_nothing() -> None:
    # 400 W in all: neither the pump nor the charger can start, and nothing is held back.
    d = decide(NOW, grid(-500), [pump(), charger()], CFG)
    assert d.reasons["pump"] is Reason.NO_BUDGET
    assert d.feeds["charger"].virtual == -500 and d.reasons["charger"] is Reason.NO_BUDGET


def test_heater_and_pump_ahead_both_reserve() -> None:
    d = decide(NOW, grid(0), [heater(600), pump(), charger(3000)], CFG)
    assert d.feeds["charger"].sources == (("heater", 1000), ("pump", PUMP_W))
    assert d.feeds["charger"].virtual == 1530


def test_the_grid_told_is_the_latest_reading_not_the_smoothed_one() -> None:
    meas = Measurements(export_w=0, import_w=0, export_now_w=0, import_now_w=700)
    d = decide(NOW, meas, [heater(1000), charger(2000)], CFG)
    assert d.feeds["charger"].real == 700 and d.feeds["charger"].virtual == 1300


# ---------------------------------------------------------------------------
# States in which nothing is reserved
# ---------------------------------------------------------------------------


def test_not_available_is_told_nothing_and_its_power_is_not_surplus() -> None:
    # Charging at full power from the grid, outside its eco mode: not ours to hand out.
    d = decide(NOW, grid(3800), [pump(), charger(3856, eligible=False), ac()], CFG)
    assert d.feeds == {} and d.reasons["charger"] is Reason.NOT_ELIGIBLE
    assert d.budget == -3900 and not d.desired["pump"]


def test_unknown_availability_is_left_alone() -> None:
    d = decide(NOW, grid(-3000), [charger(eligible=None), ac()], CFG)
    assert d.feeds == {} and d.reasons["charger"] is Reason.CONDITION_UNKNOWN
    assert d.desired["ac"]  # nothing is kept for the charger


def test_no_solar_production_reserves_nothing() -> None:
    # A charge scheduled at night is the charger's own business.
    d = decide(NOW, grid(3856), [heater(0, solar=False), charger(3856, solar=False)], CFG)
    assert d.feeds == {} and d.reasons["charger"] is Reason.NO_SOLAR
    assert d.budget == -3956  # its draw is grid power, not surplus


def test_paused_or_grid_unknown_gives_no_virtual_grid() -> None:
    loads = [heater(1000), charger(2000)]
    assert decide(NOW, grid(0), loads, CFG, active=False).feeds == {}
    unknown = decide(NOW, None, loads, CFG)
    assert unknown.feeds == {} and unknown.reason is Reason.GRID_UNKNOWN


def test_unmanaged_or_unavailable_gives_no_virtual_grid() -> None:
    for off, reason in (({"managed": False}, Reason.UNMANAGED), ({"available": False}, Reason.UNAVAILABLE)):
        d = decide(NOW, grid(0), [heater(1000), charger(2000, **off)], CFG)
        assert d.feeds == {} and d.reasons["charger"] is reason


def test_maintenance_hold_still_works_out_the_grid() -> None:
    # The coordinator publishes the real grid in a maintenance window; the engine does not decide that.
    d = decide(NOW, grid(-100), [pump(), charger(2000)], CFG, hold=Reason.MAINTENANCE)
    assert d.action is Action.NONE and d.reasons["pump"] is Reason.MAINTENANCE
    assert "charger" in d.feeds


# ---------------------------------------------------------------------------
# The loads behind it
# ---------------------------------------------------------------------------


def test_below_its_minimum_and_not_drawing_nothing_is_kept_for_it() -> None:
    d = decide(NOW, grid(-1300), [charger(), ac()], CFG)  # 1200 W left: under 6 A
    assert d.reasons["charger"] is Reason.NO_BUDGET
    assert d.desired["ac"] and d.reasons["ac"] is Reason.FITS


def test_above_its_minimum_the_surplus_is_kept_for_it_to_start() -> None:
    d = decide(NOW, grid(-1700), [charger(), ac()], CFG)  # 1600 W left: it can start
    assert d.reasons["charger"] is Reason.GRID_FEED
    assert not d.desired["ac"] and d.reasons["ac"] is Reason.NO_BUDGET


def test_drawing_it_keeps_what_it_could_still_take_up_to_its_maximum() -> None:
    d = decide(NOW, grid(-1100), [charger(2000), ac()], CFG)  # 3000 W in all, under its 3856 W
    assert not d.desired["ac"]
    # At its maximum, the rest is for the load behind it.
    d = decide(NOW, grid(-1200), [charger(MAX_W), ac()], CFG)
    assert d.desired["ac"]


def test_a_load_behind_that_is_on_goes_off_so_the_charger_can_grow() -> None:
    d = decide(NOW, grid(0), [charger(2000), ac(is_on=True, owned=True)], CFG)
    assert d.desired["ac"] is False and (d.action, d.load_id) == (Action.TURN_OFF, "ac")


def test_regulable_load_behind_is_limited_to_what_the_charger_leaves() -> None:
    behind = heater(1000, priority=5)
    d = decide(NOW, grid(0), [charger(2000), behind], CFG)
    assert d.feeds["charger"].reserve == 0
    assert d.limits["heater"] == 0 and d.reasons["heater"] is Reason.LIMITED


# ---------------------------------------------------------------------------
# Saturation: the charger does not take what it is offered
# ---------------------------------------------------------------------------


def run(loads: Callable[[float | None, float | None], list[LoadState]], net: float, seconds: float, start=NOW):
    """Run the engine every 5 s with a steady grid, carrying the charger's saturation marks."""
    since = level = None
    now = start
    while now <= start + seconds:
        d = decide(now, grid(net), loads(since, level), CFG)
        since, level = d.saturated_since.get("charger"), d.saturated_w.get("charger")
        now += 5
    return d, since, level


def test_no_car_the_surplus_goes_to_the_load_behind_after_a_while() -> None:
    def loads(since, level):
        return [charger(saturated_since=since, saturated_w=level), ac()]

    d, *_ = run(loads, -3000, CFG.feed_saturation_time - 10)
    assert d.saturated == () and not d.desired["ac"]
    d, since, level = run(loads, -3000, CFG.feed_saturation_time)
    assert d.saturated == ("charger",) and d.desired["ac"]
    # The air conditioner takes the surplus: the charger stays saturated, the load is not switched back.
    on = [charger(saturated_since=since, saturated_w=level), ac(is_on=True, owned=True)]
    d = decide(NOW + 600, grid(-2100), on, CFG)
    assert d.saturated == ("charger",) and d.desired["ac"]
    d = decide(NOW + 600, grid(-700), on, CFG)  # even with little left on offer
    assert d.saturated == ("charger",) and d.desired["ac"]


def test_a_car_that_limits_itself_leaves_the_rest_to_the_load_behind() -> None:
    def loads(since, level):
        return [charger(2000, saturated_since=since, saturated_w=level), ac()]

    d, since, level = run(loads, -1500, CFG.feed_saturation_time)
    assert d.saturated == ("charger",) and level == 2000 and d.desired["ac"]
    # The air conditioner is on and nothing is exported: the charger sits at its own limit.
    on = [charger(2000, saturated_since=since, saturated_w=level), ac(is_on=True, owned=True)]
    d = decide(NOW + 600, grid(-200), on, CFG)
    assert d.saturated == ("charger",) and d.desired["ac"]
    # A cloud: the charger gave way first (it reads the grid). It is ahead, so the load
    # behind it goes off and the charger gets its share back.
    pushed = [charger(1500, saturated_since=since, saturated_w=level), ac(is_on=True, owned=True)]
    d = decide(NOW + 600, grid(0), pushed, CFG)
    assert d.saturated == () and d.desired["ac"] is False


def test_saturated_without_a_car_it_can_still_start_and_keep_its_place() -> None:
    since = NOW - CFG.feed_saturation_time
    on = ac(is_on=True, owned=True)
    # A car is plugged in later and the charger starts with the surplus the air conditioner leaves.
    d = decide(NOW, grid(-50), [charger(1500, saturated_since=since, saturated_w=2.0), on], CFG)
    assert d.saturated == ("charger",) and d.saturated_w["charger"] == 1500 and d.desired["ac"]
    # The surplus drops and the charger stops: it is ahead, so the air conditioner goes off.
    d = decide(NOW, grid(0), [charger(0, saturated_since=since, saturated_w=1500.0), on], CFG)
    assert d.saturated == () and d.reasons["charger"] is Reason.NO_BUDGET
    d = decide(NOW, grid(-800), [charger(0, saturated_since=since, saturated_w=1500.0), on], CFG)
    assert d.saturated == () and d.desired["ac"] is False


def test_not_saturated_while_it_takes_what_it_is_offered() -> None:
    def loads(since, level):
        return [charger(3000, saturated_since=since, saturated_w=level), ac()]

    d, *_ = run(loads, -100, 600)
    assert d.saturated == () and not d.desired["ac"]


def test_saturation_ends_when_the_surplus_is_under_its_minimum() -> None:
    since = NOW - CFG.feed_saturation_time
    d = decide(NOW, grid(-3000), [charger(saturated_since=since, saturated_w=0.0)], CFG)
    assert d.saturated == ("charger",)
    d = decide(NOW, grid(-900), [charger(saturated_since=since, saturated_w=0.0)], CFG)
    assert d.saturated == () and d.saturated_since == {} and d.reasons["charger"] is Reason.NO_BUDGET


# ---------------------------------------------------------------------------
# Urgency
# ---------------------------------------------------------------------------


def test_urgent_charger_goes_ahead_of_the_heater() -> None:
    loads = [heater(1000), charger(2000, urgent=True, urgency_priority=1)]
    d = decide(NOW, grid(0), loads, CFG)
    # Same priority as the heater, and the urgent load wins the tie: nothing is reserved
    # ahead of it, and the heater is limited to what the charger leaves.
    assert d.feeds["charger"].reserve == 0 and d.reasons["charger"] is Reason.GRID_FEED
    assert d.limits["heater"] == 0
    calm = decide(NOW, grid(0), [heater(1000), charger(2000, urgency_priority=1)], CFG)
    assert calm.feeds["charger"].reserve == 600


def test_urgent_heater_goes_ahead_of_a_charger_with_a_better_priority() -> None:
    loads = [heater(1000, priority=5, urgent=True, urgency_priority=1), charger(2000, priority=2)]
    d = decide(NOW, grid(0), loads, CFG)
    assert d.feeds["charger"].reserve == 600


def test_pump_until_its_minimum_goes_ahead_of_the_charger() -> None:
    behind = pump(priority=9)
    assert decide(NOW, grid(-100), [behind, charger(2000)], CFG).feeds["charger"].reserve == 0
    ahead = pump(priority=9, min_pending=True, min_priority=1)
    assert decide(NOW, grid(-100), [ahead, charger(2000)], CFG).feeds["charger"].reserve == PUMP_W


# ---------------------------------------------------------------------------
# Closed loop: a diverter, a pump and a charger that follows the grid it is told
# ---------------------------------------------------------------------------

CYCLE = 5.0
START_W = 6.5 * VOLTS  # the charger starts at 6.5 A sustained
MIN_CHARGE = 600.0  # s, its minimum charge time


@dataclass
class House:
    """What every device draws, and what the engine remembers between cycles."""

    heater_w: float = 0.0
    pump_on: bool = False
    pump_change: float | None = None
    charger_w: float = 0.0
    charging_since: float | None = None
    seen: float = 0.0  # the charger's smoothed view of what it may draw
    marks: dict[str, float | None] = field(default_factory=lambda: {"on_since": None, "off_since": None})
    heater_since: float | None = None
    charger_since: float | None = None
    charger_level: float | None = None
    last_action: float | None = None
    export_w: float = 0.0
    told: float = 0.0
    imported_wh: float = 0.0
    charged_wh: float = 0.0


def simulate(
    house: House, surplus: float, end: float, *, heater_full: bool = False, start: float = 0.0,
    thermostat_open: bool = False, accepts: bool | None = None,
) -> House:
    """Run the house: the diverter follows the real grid at once, the charger the grid it is told.

    `heater_full`: the thermostat is open and a peer that only says "full" forces the mark.
    `thermostat_open`: the thermostat alone; `accepts`: what the peer says of the tank.
    """
    now = start
    while now < end:
        pump_w = PUMP_W if house.pump_on else 0.0
        room = max(surplus - pump_w - house.charger_w, 0.0)
        house.heater_w = 0.0 if heater_full or thermostat_open else min(room, HEATER_W)
        net = house.charger_w + pump_w + house.heater_w - surplus  # positive: import
        house.export_w = -net
        house.imported_wh += max(net, 0.0) * CYCLE / 3600
        house.charged_wh += house.charger_w * CYCLE / 3600
        loads = [
            LoadState(
                id="heater", priority=1, nominal_w=HEATER_W, is_on=True, actual_w=house.heater_w,
                kind=LoadKind.REGULABLE,
                # A full tank: TankWise says so, and the heater counts as saturated at once.
                saturated_since=now - CFG.saturation_time if heater_full else house.heater_since,
                regulator=Regulator(auto=True, current=HEATER_W, minimum=0, maximum=HEATER_W),
                accepts=accepts,
            ),
            LoadState(
                id="pump", priority=2, nominal_w=PUMP_W, is_on=house.pump_on, owned=house.pump_on,
                last_change=house.pump_change, min_on=300, min_off=300, on_delay=60, off_delay=30, **house.marks,
            ),
            charger(house.charger_w, saturated_since=house.charger_since, saturated_w=house.charger_level),
        ]
        d = decide(now, grid(net), loads, CFG, house.last_action)
        house.marks = {"on_since": d.on_since.get("pump"), "off_since": d.off_since.get("pump")}
        house.heater_since = d.saturated_since.get("heater")
        house.charger_since, house.charger_level = d.saturated_since.get("charger"), d.saturated_w.get("charger")
        if d.action is not Action.NONE:
            house.pump_on = d.action is Action.TURN_ON
            house.pump_change = house.last_action = now
        # The charger: what it may draw is what it draws less the import it is told, smoothed
        # (30 s up, 20 s down). It starts at 6.5 A, never goes under 6 A, and stops when
        # there is less than that once its minimum charge time is over.
        house.told = d.feeds["charger"].virtual if "charger" in d.feeds else net
        may = house.charger_w - house.told
        house.seen += (may - house.seen) * CYCLE / (30 if may > house.seen else 20)
        if house.charging_since is None:
            if house.seen >= START_W:
                house.charging_since, house.charger_w = now, MIN_W
        elif house.seen < MIN_W and now - house.charging_since >= MIN_CHARGE:
            house.charging_since, house.charger_w = None, 0.0
        else:
            house.charger_w = min(max(house.seen, MIN_W), MAX_W)
        now += CYCLE
    return house


def test_closed_loop_every_load_gets_its_share_in_priority_order() -> None:
    house = simulate(House(), 5000, 1800)
    assert house.pump_on and house.heater_w == HEATER_W
    assert house.charger_w == pytest.approx(5000 - HEATER_W - PUMP_W, abs=60)
    assert abs(house.export_w) < 60


def test_closed_loop_the_charger_gives_back_what_it_took_first() -> None:
    # The charger got there first and draws the whole 3000 W, with the heater at 0 W.
    first = House(charger_w=3000, charging_since=-MIN_CHARGE, seen=3000)
    house = simulate(first, 3000, 1800)
    # The heater and the pump take 2130 W; the 870 W left are under 6 A, so the charger stops.
    assert house.heater_w == HEATER_W and house.pump_on
    assert house.charger_w == 0 and house.export_w == pytest.approx(870)


def test_closed_loop_without_enough_for_the_charger_it_never_starts() -> None:
    house = simulate(House(), 3000, 1800)
    assert house.heater_w == HEATER_W and house.pump_on and house.charger_w == 0
    assert house.imported_wh == 0


def test_closed_loop_a_full_tank_gives_the_charger_the_surplus() -> None:
    house = simulate(House(), 3000, 1800, heater_full=True)
    assert house.heater_w == 0 and house.pump_on
    assert house.charger_w == pytest.approx(3000 - PUMP_W, abs=60)


def test_closed_loop_the_pump_starts_with_the_surplus_the_charger_was_using() -> None:
    # The tank is full and the charger draws the whole 2600 W. The pump, ahead of it, needs 530 W.
    first = House(charger_w=2600, charging_since=0.0, seen=2600)
    house = simulate(first, 2600, 900, heater_full=True)
    assert house.pump_on and house.charger_w == pytest.approx(2600 - PUMP_W, abs=60)
    # The charger gave way before the pump started: next to nothing came from the grid.
    assert house.imported_wh < 5


def test_closed_loop_thermostat_open_the_peer_says_so_and_the_charger_takes_the_surplus() -> None:
    house = simulate(House(), 3000, 1800, thermostat_open=True, accepts=False)
    assert house.heater_w == 0 and house.pump_on
    assert house.charger_w == pytest.approx(3000 - PUMP_W, abs=60)
    assert house.heater_since is None


def test_closed_loop_thermostat_closes_again_and_the_heater_gets_the_surplus_back() -> None:
    house = simulate(House(), 4000, 1800, thermostat_open=True, accepts=False)
    took = house.charger_w
    assert house.heater_w == 0 and took == pytest.approx(4000 - PUMP_W, abs=60)
    # The thermostat closes and TankWise says the tank takes heat. In the next cycle the
    # charger is told a grid that imports what the heater could take, though nothing is
    # imported and the heater still draws nothing...
    simulate(house, 4000, 1805, start=1800, accepts=True)
    assert house.heater_w < 1 and house.told == pytest.approx(HEATER_W, abs=60)
    assert house.charger_w < took - 300  # and it is already going down
    # ...so it goes down, the diverter finds the surplus and the heater is back in its place.
    simulate(house, 4000, 1920, start=1805, accepts=True)
    assert house.heater_w == pytest.approx(HEATER_W, abs=20)
    simulate(house, 4000, 3600, start=1920, accepts=True)
    assert house.heater_w == pytest.approx(HEATER_W, abs=5) and house.pump_on
    assert house.charger_w == pytest.approx(4000 - HEATER_W - PUMP_W, abs=60)
    assert house.charger_w < took - 1500 and house.imported_wh < 5


def test_closed_loop_peer_down_the_surplus_seen_decides() -> None:
    # No peer (or a session that fell): the cut is seen in the export, after the saturation
    # time, and what the charger then draws keeps the heater saturated.
    house = simulate(House(), 3000, 1800, thermostat_open=True)
    assert house.heater_w == 0 and house.pump_on
    assert house.charger_w == pytest.approx(3000 - PUMP_W, abs=60)
    assert house.heater_since is not None
    # The limit of working alone: the thermostat closes again, but the diverter finds no
    # export to take and nobody says the tank takes heat, so the charger keeps the surplus.
    simulate(house, 3000, 3600, start=1800)
    assert house.heater_w < 1 and house.charger_w == pytest.approx(3000 - PUMP_W, abs=60)
    # With the peer back, the heater gets its place again.
    simulate(house, 3000, 5400, start=3600, accepts=True)
    assert house.heater_w == HEATER_W


def test_closed_loop_a_wrong_peer_does_not_starve_the_charger() -> None:
    # TankWise says the tank takes heat, but the thermostat is open: the heater is offered
    # the surplus for a minute every now and then, and the charger has it the rest of the time.
    house = simulate(House(), 3000, 7200, thermostat_open=True, accepts=True)
    assert house.heater_w == 0
    assert house.charged_wh > 0.7 * (3000 - PUMP_W) * 2
