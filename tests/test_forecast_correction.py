"""Hour-by-hour correction of the forecast, without Home Assistant."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.solarsplit.forecast_correction import (
    CORRECTION_DAYS,
    HourlyCorrection,
    hour_factor,
)

TZ = ZoneInfo("Europe/Madrid")


def _hour(correction: HourlyCorrection, moment: datetime, produced: float, forecast: float,
          seconds: int = 3600, step: int = 60) -> None:
    """Measure `seconds` of the local hour that starts at `moment`: its Wh produced and its forecast."""
    start = moment.timestamp()
    for _ in range(seconds // step):
        # `produced` Wh over a whole hour is that many W all along.
        correction.add(start, moment.date().isoformat(), moment.hour, produced, forecast, step)


def _days(correction: HourlyCorrection, hour: int, samples: list[tuple[float, float]]) -> None:
    """One whole hour on consecutive days, then the next hour starts and closes the last one."""
    first = datetime(2026, 12, 20, hour, tzinfo=TZ)
    for index, (produced, forecast) in enumerate(samples):
        _hour(correction, first + timedelta(days=index), produced, forecast)
    correction.close(0.0)


def test_three_days_do_not_correct_and_four_with_a_steady_bias_do() -> None:
    correction = HourlyCorrection()
    _days(correction, 11, [(3082, 2398)] * 3)
    info = correction.hours[11]
    assert (info.days, info.applied) == (3, False)
    assert info.factor == pytest.approx(3082 / 2398, abs=1e-3)  # worked out, not used yet
    assert correction.factors == (1.0,) * 24

    correction = HourlyCorrection()
    _days(correction, 11, [(3082, 2398)] * 4)
    info = correction.hours[11]
    assert (info.days, info.applied) == (4, True)
    assert info.error_corrected < info.error_raw
    assert correction.factors[11] == pytest.approx(3082 / 2398, abs=1e-3)
    assert [f for h, f in enumerate(correction.factors) if h != 11] == [1.0] * 23


def test_an_hour_in_the_shade_gets_a_factor_near_0_13() -> None:
    # Real: 1842 Wh forecast from 09:00, 243 Wh produced.
    correction = HourlyCorrection()
    _days(correction, 9, [(243, 1842)] * 4)
    assert correction.hours[9].applied
    assert correction.factors[9] == pytest.approx(0.13, abs=0.005)
    start = datetime(2027, 1, 5, 9, tzinfo=TZ).timestamp()
    assert correction.corrected({start: 1842.0, start + 3600: 2669.0}, TZ) == {
        start: pytest.approx(243, abs=1), start + 3600: 2669.0,
    }


def test_a_bias_that_changes_sign_from_day_to_day_is_not_corrected() -> None:
    # Real afternoons: short one day (1288 forecast, 1790 produced), long the next (2362 / 2155).
    correction = HourlyCorrection()
    _days(correction, 15, [(1790, 1288), (2155, 2362), (1790, 1288), (2155, 2362)])
    info = correction.hours[15]
    assert info.days == 4 and not info.applied
    assert info.error_corrected >= info.error_raw
    assert correction.factors[15] == 1.0


def test_the_factor_is_the_median_limited_between_0_and_1_5() -> None:
    assert hour_factor([(4000, 1000)] * 4).factor == 1.5
    assert hour_factor([(0, 1000)] * 4).factor == 0.0
    # One odd day does not move the median.
    assert hour_factor([(800, 1000), (800, 1000), (800, 1000), (800, 1000), (100, 1000)]).factor == 0.8


def test_days_with_less_than_50_wh_forecast_are_ignored() -> None:
    info = hour_factor([(5, 40)] * 6 + [(800, 1000)] * 3)
    assert info.days == 3 and not info.applied
    assert hour_factor([(5, 40)] * 6).factor is None


def test_an_hour_measured_in_part_does_not_count() -> None:
    correction = HourlyCorrection()
    moment = datetime(2026, 12, 20, 11, tzinfo=TZ)
    _hour(correction, moment, 3082, 2398, seconds=3180)  # 53 minutes: under 90 %
    assert correction.close(moment.timestamp()) is False  # still the same hour: left open
    assert correction.open is not None
    assert correction.close(moment.timestamp() + 3600) is False
    assert correction.days == {} and correction.open is None
    _hour(correction, moment, 3082, 2398, seconds=3300)  # 55 minutes: it counts
    correction.close(moment.timestamp() + 3600)
    produced, forecast = correction.days["2026-12-20"][11]
    assert produced == pytest.approx(3082 * 3300 / 3600, abs=1) and forecast == 2398


def test_the_factors_only_change_when_an_hour_closes() -> None:
    correction = HourlyCorrection()
    _days(correction, 11, [(3082, 2398)] * 3)
    before = correction.factors
    moment = datetime(2026, 12, 23, 11, tzinfo=TZ)
    _hour(correction, moment, 3082, 2398)  # the fourth day, still open
    assert correction.factors == before
    assert correction.close(moment.timestamp() + 3600) is True
    assert correction.factors != before


def test_only_the_last_14_days_are_kept() -> None:
    correction = HourlyCorrection()
    _days(correction, 11, [(3082, 2398)] * 20)
    assert len(correction.days) == CORRECTION_DAYS
    assert min(correction.days) == "2026-12-26"
    assert correction.hours[11].days == CORRECTION_DAYS


def test_saved_and_restored_with_the_open_hour() -> None:
    correction = HourlyCorrection()
    _days(correction, 9, [(243, 1842)] * 4)
    moment = datetime(2026, 12, 24, 9, tzinfo=TZ)
    _hour(correction, moment, 243, 1842, seconds=1800)
    restored = HourlyCorrection.restore(correction.as_dict())
    assert restored.days == correction.days and restored.open == correction.open
    assert restored.factors == correction.factors and restored.hours[9].applied
    # The hour goes on after the restart.
    for _ in range(30):
        restored.add(moment.timestamp(), "2026-12-24", 9, 243, 1842, 60)
    restored.close(moment.timestamp() + 3600)
    assert restored.hours[9].days == 5


def test_a_memory_without_history_starts_empty() -> None:
    for saved in (None, {}, {"days": None}, {"days": {"2026-12-20": "bad"}, "open": {"start": 1}}):
        restored = HourlyCorrection.restore(saved)
        assert restored.days == {} and restored.open is None
        assert restored.factors == (1.0,) * 24 and restored.diagnostics() == {}


def test_diagnostics_show_every_hour_with_data() -> None:
    correction = HourlyCorrection()
    _days(correction, 9, [(243, 1842)] * 4)
    assert correction.diagnostics() == {"09": {
        "days": 4, "factor": pytest.approx(0.1319, abs=1e-4), "applied": True,
        "error_wh": pytest.approx(4 * (1842 - 243), abs=1), "error_corrected_wh": pytest.approx(0, abs=1),
    }}


@pytest.mark.parametrize("day", [datetime(2026, 10, 25, tzinfo=TZ), datetime(2027, 3, 28, tzinfo=TZ)])
def test_the_days_the_clocks_change_break_nothing(day: datetime) -> None:
    # Cycle by cycle through the whole day, as the coordinator does: 23 or 25 hours of 3600 s.
    correction = HourlyCorrection()
    _days(correction, 2, [(100, 200)] * 4)
    start = day.timestamp()
    end = (day + timedelta(days=1)).astimezone(TZ).replace(hour=0).timestamp()
    hours = round((end - start) / 3600)
    assert hours in (23, 25)
    forecast = {}
    for index in range(hours):
        hour_start = start + index * 3600
        local = datetime.fromtimestamp(hour_start, TZ)
        forecast[hour_start] = 1000.0
        for _ in range(60):
            correction.close(hour_start)
            correction.add(hour_start, local.date().isoformat(), local.hour, 500, 1000, 60)
    correction.close(end)
    cells = correction.days[day.date().isoformat()]
    if hours == 25:
        assert cells[2] == [1000.0, 2000.0]  # 02:00 came twice: both add up, the ratio holds
    else:
        assert cells[2] is None  # 02:00 never came
    assert [cell for index, cell in enumerate(cells) if index != 2] == [[500.0, 1000.0]] * 23
    corrected = correction.corrected(forecast, TZ)
    assert set(corrected) == set(forecast)
    assert all(value in (1000.0, 500.0) for value in corrected.values())


def test_an_hour_without_production_counts_and_a_reading_below_zero_is_0_w() -> None:
    # 08:00 with 582 Wh forecast: the inverter at rest (-5 W), then 52 W. No reading is
    # missing, so the hour is measured whole and counts with the little it produced.
    correction = HourlyCorrection()
    moment = datetime(2026, 12, 29, 8, tzinfo=TZ)
    correction.add(moment.timestamp(), "2026-12-29", 8, -5, 582, 1800)
    correction.add(moment.timestamp(), "2026-12-29", 8, 52, 582, 1800)
    assert correction.close((moment + timedelta(hours=1)).timestamp())
    assert correction.days["2026-12-29"][8] == [26.0, 582.0]
