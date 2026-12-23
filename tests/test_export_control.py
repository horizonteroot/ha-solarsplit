"""Export control without Home Assistant: when the export is limited, the release to measure, the loop
in %, the probing with its waits and the estimate of the curtailment."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.solarsplit.export_control import (
    BACKOFF_MAX,
    BACKOFF_START,
    CAUSE_GRID,
    CAUSE_NO_SOLAR,
    CAUSE_PAUSED,
    CAUSE_PRICE,
    CAUSE_STOP,
    CONFIRM_FREE,
    CONFIRM_LIMITED,
    CONFIRM_UNKNOWN,
    EDGE_GAP,
    PHASE_FREE,
    PHASE_LIMITED,
    PHASE_MEASURING,
    PHASES,
    RAMP,
    REASON_MANUAL,
    REASON_NONE,
    REASON_PRICE,
    RELEASE_CONFIRMED,
    RELEASE_RETRY,
    RELEASE_RETRY_MAX,
    RELEASE_UNKNOWN,
    RELEASE_WAIT,
    SELECT_FREE,
    SELECT_LIMITED,
    SUSPECT_GRACE,
    SUSPECT_TIME,
    ForecastFactor,
    ManageConfig,
    ManageInput,
    ManageOutput,
    ManageState,
    PendingRelease,
    ProbeConfig,
    ProbeState,
    SuspectState,
    confirmation,
    curtailment,
    forecast_power,
    manage_step,
    probe_reset,
    probe_step,
    regulate,
    release_step,
    release_wait,
    suspect_match,
    suspect_step,
)

CONFIG = ManageConfig()  # below 0.00, 5 min above 300 W, a 45 s window every 10 min, 20 s of unknown data


def step(st: ManageState, now: float, cfg: ManageConfig = CONFIG, **inputs: Any) -> ManageOutput:
    """One cycle at a negative sell price exporting 2000 W, unless told otherwise."""
    values = {"export_w": 2000.0, "import_w": 0.0, "price": -0.01, **inputs}
    return manage_step(cfg, st, ManageInput(now=now, **values))


def limited(cfg: ManageConfig = CONFIG, **inputs: Any) -> ManageState:
    """A state limited by the price since t=300."""
    st = ManageState()
    step(st, 0, cfg, **inputs)
    assert step(st, 300, cfg, **inputs).phase == PHASE_LIMITED
    return st


# ----------------------------------------------------------------------
# When it limits
# ----------------------------------------------------------------------


def test_limits_after_the_leftover_export_has_lasted() -> None:
    st = ManageState()
    assert step(st, 0).phase == PHASE_FREE
    assert step(st, 299).phase == PHASE_FREE
    out = step(st, 300)
    assert (out.phase, out.reason, out.limit, out.limited) == (PHASE_LIMITED, REASON_PRICE, True, True)
    assert st.measured_w == 2000  # what the limit holds back


def test_the_price_must_be_below_the_threshold() -> None:
    st = ManageState()
    for now in (0, 300, 600):
        assert step(st, now, price=0.0).phase == PHASE_FREE  # at the threshold is not below it
    cheap = ManageConfig(price_threshold=0.02)
    st = ManageState()
    step(st, 0, cheap, price=0.019)
    assert step(st, 300, cheap, price=0.019).phase == PHASE_LIMITED


def test_not_while_a_load_can_still_take_the_export() -> None:
    st = ManageState()
    step(st, 0)
    assert step(st, 200, takeable_w=750).phase == PHASE_FREE  # the count starts again
    assert step(st, 400).phase == PHASE_FREE
    assert step(st, 699).phase == PHASE_FREE
    assert step(st, 700).phase == PHASE_LIMITED


def test_not_below_the_leftover_power() -> None:
    st = ManageState()
    for now in (0, 300, 900):
        assert step(st, now, export_w=300.0).phase == PHASE_FREE
    # The house's own import takes it away from the export.
    assert step(st, 1500, export_w=400.0, import_w=200.0).phase == PHASE_FREE


@pytest.mark.parametrize("condition", [False, None])
def test_not_while_the_condition_entity_is_off_or_unknown(condition: bool | None) -> None:
    st = ManageState()
    step(st, 0, condition=condition)
    assert step(st, 600, condition=condition).phase == PHASE_FREE
    st = limited()
    out = step(st, 400, condition=condition)
    assert (out.phase, out.reason) == (PHASE_FREE, REASON_NONE)


def test_never_without_solar_production() -> None:
    st = ManageState()
    step(st, 0, solar=False)
    assert step(st, 600, solar=False).phase == PHASE_FREE
    st = limited()
    out = step(st, 400, solar=False)
    assert (out.phase, out.cause) == (PHASE_FREE, CAUSE_NO_SOLAR)
    assert step(st, 405, solar=False).cause is None  # said once
    # Not even when the user asked for the limit.
    st = ManageState()
    assert step(st, 0, select=SELECT_LIMITED, solar=False).phase == PHASE_FREE


def test_released_when_the_price_rises() -> None:
    st = limited()
    out = step(st, 400, price=0.03)
    assert (out.phase, out.limit, out.cause) == (PHASE_FREE, False, None)
    # Back below it, the leftover export must last again.
    assert step(st, 405).phase == PHASE_FREE
    assert step(st, 705).phase == PHASE_LIMITED


def test_the_master_switch_releases() -> None:
    st = limited()
    out = step(st, 400, enabled=False)
    assert (out.phase, out.cause) == (PHASE_FREE, CAUSE_PAUSED)


# ----------------------------------------------------------------------
# Manual control
# ----------------------------------------------------------------------


def test_the_user_limits_at_once_whatever_the_price() -> None:
    st = ManageState()
    out = step(st, 0, select=SELECT_LIMITED, price=None, export_w=0.0)
    assert (out.phase, out.reason) == (PHASE_LIMITED, REASON_MANUAL)
    assert step(st, 30, select=SELECT_LIMITED, price=0.2).phase == PHASE_LIMITED


def test_the_user_frees_whatever_the_price() -> None:
    st = limited()
    out = step(st, 400, select=SELECT_FREE)
    assert (out.phase, out.reason, out.cause) == (PHASE_FREE, REASON_NONE, None)
    assert step(st, 1000, select=SELECT_FREE).phase == PHASE_FREE


# ----------------------------------------------------------------------
# Safety release
# ----------------------------------------------------------------------


def test_released_when_the_price_stays_unknown() -> None:
    st = limited()
    assert step(st, 400, price=None).phase == PHASE_LIMITED  # a moment without it changes nothing
    assert step(st, 419, price=None).phase == PHASE_LIMITED
    out = step(st, 420, price=None)
    assert (out.phase, out.cause) == (PHASE_FREE, CAUSE_PRICE)


def test_released_when_the_grid_stays_unknown() -> None:
    st = limited()
    assert step(st, 400, export_w=None, import_w=None).phase == PHASE_LIMITED
    out = step(st, 420, export_w=None, import_w=None)
    assert (out.phase, out.cause) == (PHASE_FREE, CAUSE_GRID)
    # Also a limit the user asked for: nobody can watch it.
    st = ManageState()
    step(st, 0, select=SELECT_LIMITED)
    step(st, 10, select=SELECT_LIMITED, export_w=None, import_w=None)
    out = step(st, 30, select=SELECT_LIMITED, export_w=None, import_w=None)
    assert (out.phase, out.cause) == (PHASE_FREE, CAUSE_GRID)


def test_a_reading_that_comes_back_in_time_changes_nothing() -> None:
    st = limited()
    step(st, 400, price=None)
    assert step(st, 410).phase == PHASE_LIMITED
    assert step(st, 425, price=None).phase == PHASE_LIMITED  # the count started again


def test_nothing_is_limited_while_the_data_is_unknown() -> None:
    st = ManageState()
    for now in (0, 300, 600):
        assert step(st, now, price=None).phase == PHASE_FREE


# ----------------------------------------------------------------------
# Release to measure
# ----------------------------------------------------------------------


def test_a_window_opens_every_interval_and_the_limit_comes_back() -> None:
    st = limited()
    assert step(st, 899, export_w=0.0).phase == PHASE_LIMITED
    out = step(st, 900, export_w=0.0)  # 10 minutes after the limit started
    assert (out.phase, out.limit, out.limited, out.measuring) == (PHASE_MEASURING, False, False, True)
    assert step(st, 944, export_w=1800.0).phase == PHASE_MEASURING
    out = step(st, 945, export_w=1800.0)
    assert (out.phase, out.reason) == (PHASE_LIMITED, REASON_PRICE)
    assert st.measured_w == 1800
    assert step(st, 1544, export_w=0.0).phase == PHASE_LIMITED
    assert step(st, 1545, export_w=0.0).phase == PHASE_MEASURING


def test_a_load_that_starts_to_want_the_sun_opens_a_window_early() -> None:
    st = limited()
    assert step(st, 310, export_w=0.0, wanting=frozenset({"pump"})).phase == PHASE_LIMITED  # too soon
    out = step(st, 300 + EDGE_GAP, export_w=0.0, wanting=frozenset({"pump"}))
    assert out.phase == PHASE_MEASURING


def test_a_load_that_already_wanted_it_waits_for_the_interval() -> None:
    st = limited(wanting=frozenset({"heater"}))
    assert step(st, 300 + EDGE_GAP, export_w=0.0, wanting=frozenset({"heater"})).phase == PHASE_LIMITED
    assert step(st, 900, export_w=0.0, wanting=frozenset({"heater"})).phase == PHASE_MEASURING


def test_the_window_stays_open_while_a_load_can_take_the_export() -> None:
    st = limited()
    step(st, 900, export_w=0.0)
    assert step(st, 945, export_w=1800.0, takeable_w=750).phase == PHASE_MEASURING
    assert step(st, 1000, export_w=1800.0, takeable_w=750).phase == PHASE_MEASURING
    assert step(st, 1030, export_w=1050.0).phase == PHASE_LIMITED  # the pump took its part
    assert st.measured_w == 1050


def test_the_window_does_not_stay_open_for_ever() -> None:
    st = limited()
    step(st, 900, export_w=0.0)
    assert step(st, 900 + 45 + 299, takeable_w=750).phase == PHASE_MEASURING
    assert step(st, 900 + 45 + 300, takeable_w=750).phase == PHASE_LIMITED


def test_the_price_rising_in_a_window_ends_the_limit() -> None:
    st = limited()
    step(st, 900, export_w=0.0)
    assert step(st, 910, price=0.05).phase == PHASE_FREE


# ----------------------------------------------------------------------
# The loop in %
# ----------------------------------------------------------------------

PERCENT = ManageConfig(percent=True)


def test_regulate_moves_by_what_the_error_asks() -> None:
    # 5000 W at 100 %: 50 W per %. 1000 W over the target: 20 % down, capped at the step.
    assert regulate(PERCENT, 100, 1000, 0, 5000) == 90
    assert regulate(PERCENT, 60, 300, 0, 3000) == pytest.approx(54)
    assert regulate(PERCENT, 60, -300, 0, 3000) == pytest.approx(66)  # importing: up
    assert regulate(PERCENT, 60, 80, 0, 3000) == 60  # inside the dead band
    assert regulate(PERCENT, 95, -2000, 0, 3000) == 100  # never above the maximum
    assert regulate(PERCENT, 3, 2000, 0, 150) == 0  # nor below the minimum


def test_regulate_without_a_production_reading_takes_small_steps() -> None:
    assert regulate(PERCENT, 60, 1000, 0, None) == 58
    assert regulate(PERCENT, 60, -1000, 0, None) == 62
    assert regulate(PERCENT, 0, -1000, 0, 0) == 2  # from 0 % there is no W per % to go by


def test_regulate_keeps_within_its_limits() -> None:
    cfg = ManageConfig(percent=True, percent_min=10, percent_max=80)
    assert regulate(cfg, 12, 2000, 0, 600) == 10
    assert regulate(cfg, 78, -2000, 0, 3900) == 80
    assert regulate(cfg, 100, 0, 0, 5000) == 80


def test_the_loop_holds_the_export_at_the_target() -> None:
    st = ManageState()
    assert step(st, 0, PERCENT, pv_w=5000, percent_now=100).percent == 100  # free: at the top
    out = step(st, 300, PERCENT, pv_w=5000, percent_now=100)
    assert (out.phase, out.limited) == (PHASE_LIMITED, True)
    assert out.percent == 90  # 2000 W over the target: one step down
    assert step(st, 305, PERCENT, export_w=1500.0, pv_w=4500, percent_now=90).percent == 80
    assert step(st, 310, PERCENT, export_w=1000.0, pv_w=4000, percent_now=80).percent == 70
    assert step(st, 315, PERCENT, export_w=500.0, pv_w=3500, percent_now=70).percent == 60
    assert step(st, 320, PERCENT, export_w=0.0, pv_w=3000, percent_now=60).percent == 60
    # The house takes more: the limit follows it up.
    assert step(st, 325, PERCENT, export_w=0.0, import_w=400.0, pv_w=3000, percent_now=60).percent == pytest.approx(68)


def test_the_loop_releases_only_what_a_load_needs() -> None:
    st = limited(PERCENT, pv_w=5000, percent_now=100)
    st.percent = 60
    # Nothing wants the sun: there is nothing to release, whatever the interval.
    assert step(st, 2000, PERCENT, export_w=0.0, pv_w=3000).phase == PHASE_LIMITED
    out = step(st, 2130, PERCENT, export_w=0.0, pv_w=3000, wanting=frozenset({"pump"}), probe_w=950)
    assert (out.phase, out.limited, out.limit) == (PHASE_MEASURING, True, False)
    assert out.percent == 70  # towards 950 W of export, not all the way up
    out = step(st, 2135, PERCENT, export_w=500.0, pv_w=3500, wanting=frozenset({"pump"}), probe_w=950)
    assert out.percent == pytest.approx(79)
    out = step(st, 2140, PERCENT, export_w=950.0, pv_w=3950, wanting=frozenset({"pump"}), probe_w=950)
    assert out.percent == pytest.approx(79)
    # The window over and the pump on: back to no export.
    out = step(st, 2180, PERCENT, export_w=200.0, pv_w=3950)
    assert out.phase == PHASE_LIMITED and out.percent == pytest.approx(75)


def test_the_loop_goes_back_to_the_top_when_released() -> None:
    st = limited(PERCENT, pv_w=5000, percent_now=100)
    out = step(st, 400, PERCENT, price=0.05, pv_w=4500)
    assert (out.phase, out.percent, out.limited) == (PHASE_FREE, 100, False)


# ----------------------------------------------------------------------
# Probing
# ----------------------------------------------------------------------

PROBE = ProbeConfig(tolerance_w=150, settle_s=30)


def test_the_offer_grows_with_a_ramp_up_to_the_estimate() -> None:
    st = ProbeState()
    assert probe_step(PROBE, st, 0, 1000, 0, None) == 0  # nothing was offered before
    assert probe_step(PROBE, st, 5, 1000, 0, None) == 5 * RAMP
    assert probe_step(PROBE, st, 10, 1000, 0, None) == 10 * RAMP
    assert probe_step(PROBE, st, 60, 1000, 0, None) == 1000
    assert probe_step(PROBE, st, 65, 600, 0, None) == 600  # a load took part of it


def test_import_withdraws_the_offer_and_waits_longer_every_time() -> None:
    st = ProbeState()
    probe_step(PROBE, st, 0, 2000, 0, None)
    probe_step(PROBE, st, 60, 2000, 0, None)
    # The pump went on at 70 and the grid imports: not judged until it settles.
    assert probe_step(PROBE, st, 80, 1500, 600, 70) > 0
    assert probe_step(PROBE, st, 100, 1500, 600, 70) == 0
    assert st.backoff_until == 100 + BACKOFF_START and st.failures == 1
    assert probe_step(PROBE, st, 200, 1500, 0, 70) == 0  # waiting
    assert probe_step(PROBE, st, 100 + BACKOFF_START - 1, 1500, 600, 70) == 0  # import while waiting: not another failure
    assert st.failures == 1
    retry = 100 + BACKOFF_START
    assert probe_step(PROBE, st, retry, 1500, 0, 70) > 0
    assert probe_step(PROBE, st, retry + 30, 1500, 0, 70) == 1500
    assert probe_step(PROBE, st, retry + 40, 1500, 400, 70) == 0
    assert st.backoff_s == 2 * BACKOFF_START and st.failures == 2


def test_the_wait_has_a_top() -> None:
    st = ProbeState()
    now = 0.0
    for _ in range(8):
        probe_step(PROBE, st, now, 2000, 0, None)
        probe_step(PROBE, st, now + 60, 2000, 0, None)
        probe_step(PROBE, st, now + 65, 2000, 900, None)
        now = st.backoff_until
    assert st.backoff_s == BACKOFF_MAX


def test_a_load_that_stays_on_without_import_ends_the_waits() -> None:
    st = ProbeState()
    probe_step(PROBE, st, 0, 2000, 0, None)
    probe_step(PROBE, st, 60, 2000, 0, None)
    probe_step(PROBE, st, 65, 2000, 900, None)
    retry = st.backoff_until
    probe_step(PROBE, st, retry, 2000, 0, None)
    probe_step(PROBE, st, retry + 60, 2000, 0, None)
    # The pump goes on at retry + 70 and the grid holds once it has settled.
    probe_step(PROBE, st, retry + 80, 1250, 0, retry + 70)
    assert st.backoff_s == BACKOFF_START
    probe_step(PROBE, st, retry + 100, 1250, 50, retry + 70)
    assert st.backoff_s == 0


def test_no_estimate_ends_the_offer_and_the_end_of_the_limit_the_waits() -> None:
    st = ProbeState()
    probe_step(PROBE, st, 0, 2000, 0, None)
    probe_step(PROBE, st, 60, 2000, 0, None)
    assert probe_step(PROBE, st, 65, None, 0, None) == 0 and st.bonus_w == 0
    probe_step(PROBE, st, 70, 2000, 0, None)
    probe_step(PROBE, st, 100, 2000, 900, None)
    assert st.backoff_s == BACKOFF_START
    probe_reset(st)
    assert (st.backoff_s, st.backoff_until, st.failures) == (0, 0, 0)


# ----------------------------------------------------------------------
# The estimate
# ----------------------------------------------------------------------

HOUR = 3600.0


def test_forecast_power_joins_the_middle_of_the_hours() -> None:
    forecast = {10 * HOUR: 2000.0, 11 * HOUR: 3000.0, 12 * HOUR: 3000.0}
    assert forecast_power(forecast, 10.5 * HOUR) == 2000
    assert forecast_power(forecast, 11 * HOUR) == pytest.approx(2500)
    assert forecast_power(forecast, 11.25 * HOUR) == pytest.approx(2750)
    assert forecast_power(forecast, 12.9 * HOUR) == 3000  # no hour after it: its own mean
    assert forecast_power(forecast, 10.1 * HOUR) == 2000  # nor before it
    assert forecast_power(forecast, 14 * HOUR) is None
    assert forecast_power(None, 11 * HOUR) is None and forecast_power({}, 11 * HOUR) is None


def test_the_factor_is_learned_from_hours_without_a_limit() -> None:
    factor = ForecastFactor()
    assert factor.value == 1.0
    factor.add("2026-06-01", 800, 1000, 600)  # too little seen yet
    assert factor.value == 1.0
    factor.add("2026-06-01", 2400, 3000, 3600)
    assert factor.value == pytest.approx(0.8)
    factor.add("2026-06-02", 3000, 3000, 3600)
    assert factor.value == pytest.approx((800 / 6 + 2400 + 3000) / (1000 / 6 + 6000))
    factor.add("2026-06-02", 500, 0, 3600)  # no forecast: nothing to compare with
    assert len(factor.days) == 2


def test_the_factor_keeps_seven_days_and_a_sane_range() -> None:
    factor = ForecastFactor()
    for day in range(1, 10):
        factor.add(f"2026-06-{day:02d}", 9000, 1000, 3600)
    assert sorted(factor.days) == [f"2026-06-{day:02d}" for day in range(3, 10)]
    assert factor.value == 2.0
    low = ForecastFactor()
    low.add("2026-06-01", 10, 1000, 3600)
    assert low.value == 0.2


def test_curtailment_is_what_could_be_produced_less_what_is() -> None:
    assert curtailment(3000, 1200) == 1800
    assert curtailment(1000, 1200) == 0
    assert curtailment(None, 1200) is None and curtailment(3000, None) is None


# ----------------------------------------------------------------------
# Confirming a release
# ----------------------------------------------------------------------


@pytest.mark.parametrize(("free", "limited"), [("off", "on"), ("on", "off"), ("Disabled", "Enabled")])
def test_the_confirmation_entity_says_free_limited_or_unknown(free: str, limited: str) -> None:
    assert confirmation(free, free) == CONFIRM_FREE
    assert confirmation(f" {free.upper()} ", free) == CONFIRM_FREE  # the case and the spaces do not matter
    assert confirmation(limited, free) == CONFIRM_LIMITED
    assert confirmation("anything else", free) == CONFIRM_LIMITED
    for state in (None, "unavailable", "unknown", ""):
        assert confirmation(state, free) == CONFIRM_UNKNOWN
    assert confirmation(free, None) == CONFIRM_UNKNOWN  # nothing is assumed about what means free


def test_a_pending_release_is_confirmed_repeated_or_reported() -> None:
    pending = PendingRelease(since=1000.0)
    assert (pending.tried, pending.attempts) == (1000.0, 1)
    assert release_step(pending, 1001, CONFIRM_FREE, 600) == RELEASE_CONFIRMED
    assert release_step(pending, 1599, CONFIRM_LIMITED, 600) == RELEASE_WAIT
    assert release_step(pending, 1600, CONFIRM_LIMITED, 600) == RELEASE_RETRY
    assert release_step(pending, 1599, CONFIRM_UNKNOWN, 600) == RELEASE_WAIT
    assert release_step(pending, 1600, CONFIRM_UNKNOWN, 600) == RELEASE_UNKNOWN  # never repeated blind
    # After the second order it waits twice as long, counted from that order.
    pending.attempts, pending.tried = 2, 1600.0
    assert release_step(pending, 2799, CONFIRM_LIMITED, 600) == RELEASE_WAIT
    assert release_step(pending, 2800, CONFIRM_LIMITED, 600) == RELEASE_RETRY
    assert release_step(pending, 2800, CONFIRM_FREE, 600) == RELEASE_CONFIRMED


def test_the_wait_between_repeats_doubles_up_to_an_hour() -> None:
    assert [release_wait(600, attempts) for attempts in range(1, 7)] == [600, 1200, 2400, 3600, 3600, 3600]
    assert release_wait(60, 20) == RELEASE_RETRY_MAX
    assert release_wait(7200, 1) == release_wait(7200, 5) == 7200  # a longer confirmation time is kept


def test_a_pending_release_is_restored_from_the_memory() -> None:
    saved = {"since": 1000.0, "cause": CAUSE_STOP, "attempts": 3, "tried": 1900.0, "reported": True}
    assert PendingRelease.restore(saved) == PendingRelease(1000.0, CAUSE_STOP, 3, 1900.0, True)
    assert PendingRelease.restore({"since": 1000}) == PendingRelease(1000.0)
    for nothing in (None, "x", {}, {"cause": CAUSE_STOP}, {"since": None}, {"since": 1, "attempts": "many"}):
        assert PendingRelease.restore(nothing) is None


def test_releasing_is_a_phase() -> None:
    assert "releasing" in PHASES


# ----------------------------------------------------------------------
# Suspecting a limit
# ----------------------------------------------------------------------


def test_the_pattern_of_a_limit_nobody_released() -> None:
    assert suspect_match(30, 1000, 4000, False) is True
    assert suspect_match(-100, 1999, 4000, False) is True
    assert suspect_match(-101, 1000, 4000, False) is False  # the grid moves: importing on a cloudy day
    assert suspect_match(250, 1000, 4000, False) is False  # exporting: nothing limits
    assert suspect_match(0, 2000, 4000, False) is False  # half of what is possible is a normal day
    assert suspect_match(0, 300, 999, False) is False  # too little possible to tell
    assert suspect_match(0, 1000, 4000, True) is False  # a regulable load holds the grid at 0 W
    for unknown in ((None, 1000, 4000, False), (0, None, 4000, False), (0, 1000, None, False), (0, 1000, 4000, None)):
        assert suspect_match(*unknown) is None


def test_a_limit_is_suspected_after_half_an_hour_of_the_pattern() -> None:
    st = SuspectState()
    assert suspect_step(st, 0, True) is False and st.watching
    assert suspect_step(st, SUSPECT_TIME - 1, True) is False
    assert suspect_step(st, SUSPECT_TIME, True) is True
    # A short break keeps it; a long one, or a cycle that cannot be judged, ends it.
    assert suspect_step(st, SUSPECT_TIME + 10, False) is True
    assert suspect_step(st, SUSPECT_TIME + 10 + SUSPECT_GRACE - 1, False) is True
    assert suspect_step(st, SUSPECT_TIME + 20 + SUSPECT_GRACE, True) is True
    assert suspect_step(st, SUSPECT_TIME + 500, False) is True
    assert suspect_step(st, SUSPECT_TIME + 500 + SUSPECT_GRACE, False) is False and not st.watching
    assert suspect_step(st, 9000, True) is False
    assert suspect_step(st, 9000 + SUSPECT_TIME, None) is False and not st.watching


def test_a_dip_shorter_than_half_an_hour_is_not_suspected() -> None:
    st = SuspectState()
    for now in range(0, int(SUSPECT_TIME) - 60, 60):
        assert suspect_step(st, now, True) is False
    for now in range(int(SUSPECT_TIME) - 60, int(SUSPECT_TIME) + 600, 60):
        assert suspect_step(st, now, False) is False
    assert not st.watching
