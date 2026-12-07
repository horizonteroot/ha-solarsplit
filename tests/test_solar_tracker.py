"""Time hysteresis of the solar production, without Home Assistant.

`data/pv_dawn_dusk.json` holds the PV power a 5 s loop read on a real cloudy dawn
(90 minutes) and the dusk before it (80 minutes), in W. In the dawn, at `blip`, one
reading of 24 W comes between two of about 190 W: with the threshold at 100 W that
cycle was taken as the end of the solar production.
"""

import json
from pathlib import Path

from custom_components.solarsplit.const import (
    DEFAULT_SOLAR_OFF_DELAY,
    DEFAULT_SOLAR_ON_DELAY,
    DEFAULT_SOLAR_THRESHOLD,
    SOLAR_HYSTERESIS,
)
from custom_components.solarsplit.solar import SolarTracker

DATA = json.loads((Path(__file__).parent / "data" / "pv_dawn_dusk.json").read_text())
CYCLE = DATA["cycle"]


def _replay(series: list[float], on_delay: float, off_delay: float) -> list[tuple[int, bool]]:
    """(cycle, production) at the first cycle and at every change, as the coordinator reads the PV sensor."""
    tracker = SolarTracker(on_delay=on_delay, off_delay=off_delay)
    above, changes, previous = True, [], None
    for i, pv in enumerate(series):
        if pv > DEFAULT_SOLAR_THRESHOLD:
            above = True
        elif pv < DEFAULT_SOLAR_THRESHOLD - SOLAR_HYSTERESIS:
            above = False
        solar = tracker.update(i * CYCLE, above)
        if solar != previous:
            changes.append((i, solar))
            previous = solar
    return changes


def test_first_reading_is_taken_as_it_is() -> None:
    tracker = SolarTracker(on_delay=120, off_delay=300)
    assert tracker.update(0, None) is False  # unknown: no production, and nothing adopted yet
    assert tracker.update(5, True) is True  # the first usable reading, without waiting
    night = SolarTracker(on_delay=120, off_delay=300)
    assert night.update(0, False) is False


def test_one_odd_cycle_changes_nothing() -> None:
    tracker = SolarTracker(on_delay=120, off_delay=300)
    tracker.update(0, True)
    assert tracker.update(5, False) is True  # one reading below the threshold
    assert tracker.update(10, True) is True
    assert tracker.update(15, None) is True  # the sensor blinks
    assert tracker.update(20, True) is True
    # The count starts again every time: 295 s without production are not enough...
    for t in range(25, 325, 5):
        assert tracker.update(t, False) is True
    assert tracker.update(325, False) is False  # ...300 s are
    assert tracker.update(330, True) is False  # and one bright reading at night changes nothing either
    assert tracker.update(335, False) is False


def test_production_starts_after_the_on_delay() -> None:
    tracker = SolarTracker(on_delay=120, off_delay=300)
    tracker.update(0, False)
    assert tracker.update(5, True) is False
    assert tracker.update(120, True) is False
    assert tracker.update(125, True) is True


def test_no_delays_is_the_behaviour_of_before() -> None:
    tracker = SolarTracker(on_delay=0, off_delay=0)
    assert [tracker.update(t, reading) for t, reading in enumerate([True, False, None, True])] == [
        True, False, False, True,
    ]


def test_real_blip_changed_the_mode_without_the_delays() -> None:
    changes = _replay(DATA["dawn"], 0, 0)
    assert (DATA["blip"], False) in changes and (DATA["blip"] + 1, True) in changes


def test_real_cloudy_dawn_changes_once() -> None:
    dawn = DATA["dawn"]
    changes = _replay(dawn, DEFAULT_SOLAR_ON_DELAY, DEFAULT_SOLAR_OFF_DELAY)
    assert [solar for _, solar in changes] == [False, True]  # night, then production: once, blip included
    start = changes[1][0]
    first = next(i for i, pv in enumerate(dawn) if pv > DEFAULT_SOLAR_THRESHOLD)
    # The PV hovers around 100 W for a while; production counts within a few minutes of the first reading above it.
    assert DEFAULT_SOLAR_ON_DELAY <= (start - first) * CYCLE <= DEFAULT_SOLAR_ON_DELAY + 300
    assert all(pv > DEFAULT_SOLAR_THRESHOLD - SOLAR_HYSTERESIS for pv in dawn[start:DATA["blip"]])


def test_real_dusk_changes_once() -> None:
    dusk = DATA["dusk"]
    changes = _replay(dusk, DEFAULT_SOLAR_ON_DELAY, DEFAULT_SOLAR_OFF_DELAY)
    assert [solar for _, solar in changes] == [True, False]
    end = changes[1][0]
    low = DEFAULT_SOLAR_THRESHOLD - SOLAR_HYSTERESIS
    first = next(i for i, pv in enumerate(dusk) if pv < low)
    # The PV crosses 50 W several times on its way down: the mode changes once, at most 10 min later.
    assert DEFAULT_SOLAR_OFF_DELAY <= (end - first) * CYCLE <= DEFAULT_SOLAR_OFF_DELAY + 300
    assert max(dusk[end:]) < DEFAULT_SOLAR_THRESHOLD
