"""Split of the surplus between a relay load (pool pump, 530 W) and a regulable one (water heater
behind a diverter, up to 1600 W), in closed loop, without Home Assistant.

The diverter regulates itself: in its automatic mode it sends to the heater what would be
exported, up to its limit. The pump draws 530 W while on. Every cycle the engine sees the
grid as the house would show it after both loads.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import pytest

from custom_components.solarsplit.engine import (
    Action,
    EngineConfig,
    LoadKind,
    LoadState,
    Measurements,
    Reason,
    Regulator,
    decide,
)

CFG = EngineConfig(safety_margin=100, on_margin=100, import_tolerance=150, settle_time=30)
CYCLE = 10.0  # s
PUMP_W = 530.0
HEATER_W = 1600.0
MIN_ON, MIN_OFF, ON_DELAY, OFF_DELAY = 900.0, 300.0, 60.0, 120.0


@dataclass
class House:
    """The pump, the diverter and what the engine did, cycle by cycle."""

    pump_on: bool = False
    pump_change: float | None = None
    limit: float = HEATER_W
    written: float | None = None
    lowered: bool = False
    marks: dict[str, float | None] = field(default_factory=lambda: {"on_since": None, "off_since": None})
    saturated_since: float | None = None
    last_action: float | None = None
    heater_w: float = 0.0
    export_w: float = 0.0
    reasons: dict[str, Reason] = field(default_factory=dict)
    switches: list[tuple[float, bool]] = field(default_factory=list)


def run(
    house: House, surplus: Callable[[float], float], start: float, end: float, *,
    min_pending: bool = True, urgent: bool = False, heater_full: Callable[[float], bool] = lambda t: False,
) -> House:
    """Run the loop from `start` to `end` (s) with the surplus (PV less the house) at each time."""
    now = start
    while now < end:
        pump_w = PUMP_W if house.pump_on else 0.0
        room = max(surplus(now) - pump_w, 0.0)
        house.heater_w = 0.0 if heater_full(now) else min(room, house.limit, HEATER_W)
        house.export_w = surplus(now) - pump_w - house.heater_w
        meas = Measurements(max(house.export_w, 0.0), max(-house.export_w, 0.0))
        pump = LoadState(
            id="pump", priority=3, nominal_w=PUMP_W, is_on=house.pump_on, owned=house.pump_on,
            last_change=house.pump_change, min_on=MIN_ON, min_off=MIN_OFF, on_delay=ON_DELAY, off_delay=OFF_DELAY,
            min_pending=min_pending, min_priority=1, **house.marks,
        )
        heater = LoadState(
            id="heater", priority=2, nominal_w=HEATER_W, is_on=True, actual_w=house.heater_w,
            kind=LoadKind.REGULABLE, urgent=urgent, urgency_priority=1, saturated_since=house.saturated_since,
            regulator=Regulator(
                auto=True, current=house.limit, minimum=0, maximum=HEATER_W, written=house.written,
                lowered=house.lowered, output=100 * house.heater_w / HEATER_W,
            ),
        )
        d = decide(now, meas, [pump, heater], CFG, house.last_action)
        house.reasons = d.reasons
        house.marks = {"on_since": d.on_since.get("pump"), "off_since": d.off_since.get("pump")}
        house.saturated_since = d.saturated_since.get("heater")
        if "heater" in d.writes:
            house.limit, house.written = d.writes["heater"], now
            house.lowered = house.limit < HEATER_W
        if d.action is not Action.NONE:
            house.pump_on = d.action is Action.TURN_ON
            house.pump_change = house.last_action = now
            house.switches.append((now, house.pump_on))
        now += CYCLE
    return house


def steady(watts: float) -> Callable[[float], float]:
    return lambda t: watts


def test_surplus_for_both_pump_on_and_heater_at_its_maximum() -> None:
    house = run(House(), steady(2500), 0, 600)
    assert house.pump_on and house.limit == HEATER_W
    assert house.heater_w == HEATER_W  # 2500 - 530 leaves more than the heater takes
    assert house.reasons["heater"] is Reason.FULL_POWER


def test_surplus_for_the_pump_and_part_of_the_heater() -> None:
    # The pump goes on, and the diverter takes the rest: about 670 W. A relay ahead does not
    # limit it: the diverter gives way by itself when the pump starts.
    house = run(House(), steady(1200), 0, 600)
    assert house.pump_on and house.limit >= 670
    assert house.heater_w == pytest.approx(670, abs=50)
    assert house.export_w == pytest.approx(0, abs=1)


def test_surplus_short_of_the_pump_goes_to_the_heater() -> None:
    house = run(House(), steady(400), 0, 600)
    assert not house.pump_on and house.switches == []
    assert house.heater_w == pytest.approx(400) and house.reasons["pump"] is Reason.NO_BUDGET


def test_pump_goes_off_after_its_delay_and_minimum_on_time_when_the_surplus_drops() -> None:
    # 1200 W, the pump starts; at 10 min the surplus drops to 400 W.
    drop = 600.0
    house = run(House(), lambda t: 1200 if t < drop else 400, 0, 3000)
    (on_at, on), (off_at, off) = house.switches
    assert on and not off
    # Not before its switch-off delay, nor before its minimum on time
    assert off_at >= drop + OFF_DELAY and off_at - on_at >= MIN_ON
    assert off_at <= max(drop + OFF_DELAY, on_at + MIN_ON) + 3 * CYCLE
    assert house.heater_w == pytest.approx(400)


def test_a_passing_cloud_does_not_switch_the_pump() -> None:
    # 1200 W with a 60 s cloud at 400 W: shorter than the switch-off delay.
    house = run(House(), lambda t: 400 if 1200 <= t < 1260 else 1200, 0, 2400)
    assert [on for _, on in house.switches] == [True]


def test_minimum_met_the_heater_first_until_it_is_saturated() -> None:
    # The pump is back to its normal priority (3), behind the heater (2): the heater takes the
    # 1200 W. At 10 min its thermostat cuts: once saturated, the pump gets the surplus.
    cut = 600.0
    house = run(House(), steady(1200), 0, cut, min_pending=False)
    assert not house.pump_on and house.heater_w == pytest.approx(1200)
    house = run(house, steady(1200), cut, cut + 600, min_pending=False, heater_full=lambda t: True)
    assert house.pump_on and house.reasons["pump"] is Reason.FITS
    assert house.switches[0][0] >= cut + CFG.saturation_time + ON_DELAY


def test_urgent_heater_goes_first_with_the_minimum_missing() -> None:
    house = run(House(), steady(1200), 0, 900, urgent=True)
    assert not house.pump_on and house.heater_w == pytest.approx(1200)
    assert house.reasons["pump"] is Reason.NO_BUDGET
    # Urgency off: the pump, short of its minimum, is first again
    house = run(house, steady(1200), 900, 1800)
    assert house.pump_on and house.heater_w == pytest.approx(670, abs=50)
