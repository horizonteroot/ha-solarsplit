"""The difference between the two grid meters, without Home Assistant."""

import pytest

from custom_components.solarsplit.meter_compare import MeterDifference, signed


def _run(tracker: MeterDifference, start: float, minutes: float, main: float | None, backup: float | None) -> float:
    """Cycles every 5 s for that long; the time of the last one."""
    now = start
    for _ in range(int(minutes * 12)):
        now += 5
        tracker.add(now, main, backup, 5)
    return now


def test_signed_power_is_import_positive() -> None:
    assert signed((0.0, 310.0)) == 310
    assert signed((1396.0, 0.0)) == -1396
    assert signed(None) is None


def test_the_mean_is_main_less_backup_with_its_sign() -> None:
    tracker = MeterDifference()
    _run(tracker, 0, 30, 300, 460)  # the main meter reads 160 W less import
    assert tracker.value == pytest.approx(-160)
    tracker = MeterDifference()
    _run(tracker, 0, 30, -1000, -1175)  # exporting: the main meter reads 175 W less export
    assert tracker.value == pytest.approx(175)


def test_unknown_with_less_than_20_minutes_of_valid_readings() -> None:
    tracker = MeterDifference()
    now = _run(tracker, 0, 19.9, 300, 460)
    assert tracker.value is None
    _run(tracker, now, 0.2, 300, 460)
    assert tracker.value == pytest.approx(-160)


def test_a_missing_reading_is_not_0_w() -> None:
    tracker = MeterDifference()
    now = _run(tracker, 0, 20, 300, 400)
    now = _run(tracker, now, 5, None, 400)  # the main meter says nothing: left out, not -400
    now = _run(tracker, now, 5, 300, None)
    assert tracker.value == pytest.approx(-100)
    # The gaps count as time not measured: once the valid readings in the window are
    # under 20 minutes, the mean is unknown.
    _run(tracker, now, 5, None, None)
    assert tracker.value is None


def test_the_mean_only_covers_the_last_30_minutes() -> None:
    tracker = MeterDifference()
    now = _run(tracker, 0, 30, 0, 200)
    now = _run(tracker, now, 15, 0, 0)
    assert tracker.value == pytest.approx(-100, abs=2)
    _run(tracker, now, 15, 0, 0)
    assert tracker.value == pytest.approx(0, abs=2)


def test_the_notice_rises_above_the_threshold_and_goes_below_70_percent() -> None:
    tracker = MeterDifference()
    now = _run(tracker, 0, 30, 0, 149)
    assert tracker.notice(150) is False
    now = _run(tracker, now, 30, 0, 160)
    assert tracker.notice(150) is True
    now = _run(tracker, now, 30, 0, 120)  # under the threshold, over 105 W: it stays
    assert tracker.notice(150) is True
    now = _run(tracker, now, 30, 0, 104)
    assert tracker.notice(150) is False
    # Either way: the sign does not matter.
    _run(tracker, now, 30, 160, 0)
    assert tracker.value == pytest.approx(160) and tracker.notice(150) is True


def test_the_notice_stays_as_it_was_while_the_mean_is_unknown() -> None:
    tracker = MeterDifference()
    now = _run(tracker, 0, 30, 0, 200)
    assert tracker.notice(150) is True
    _run(tracker, now, 30, None, 200)
    assert tracker.value is None and tracker.notice(150) is True


def test_threshold_0_never_notices_and_withdraws_it() -> None:
    tracker = MeterDifference()
    _run(tracker, 0, 30, 0, 500)
    assert tracker.notice(0) is False
    assert tracker.notice(150) is True
    assert tracker.notice(0) is False
    tracker.notice(150)
    tracker.reset()
    assert tracker.value is None and tracker.noticed is False
