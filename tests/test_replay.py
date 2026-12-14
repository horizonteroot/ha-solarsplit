"""Replay of a real cloudy spell: a diverter behind a pool pump, with clouds coming and going.

`data/cloudy_day.json` has one row per 5 s cycle, 56 minutes around midday, read from
the grid meter and the heater's own meter: the surplus the pump and the heater could
share (grid export plus what both drew), and how far the heater's meter reading at the
cycle was from its 5 s mean (its sigma-delta output makes it jumpy).

The plant is simple. The diverter keeps the grid at -50 W within a second, under the
limit SolarSplit writes, up to the heater's 1440 W. The pump (relay, 530 W, no meter)
is ahead of the heater: its minimum hours put it first in planned hours. The grid and
the loads are sampled and averaged together every cycle, as the coordinator does.

With 0.4.0 the limit held the heater back up to 45 s at a time while surplus was
exported, in eleven episodes the diverter's own logs flagged; 0.4.1 wrote rises at
once; since 0.5.0 a relay ahead does not limit it at all.
"""

import json
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from custom_components.solarsplit.engine import (
    Action,
    EngineConfig,
    LoadKind,
    LoadState,
    Measurements,
    Regulator,
    decide,
)
from custom_components.solarsplit.metrics import CycleSample, Metrics, load_samples

ROWS = json.loads((Path(__file__).parent / "data" / "cloudy_day.json").read_text())
CYCLE = 5
WINDOW = 30  # smoothing window
HEATER_W = 1440  # the heater at 100 %
START = 12 * 60 + 30  # the spell starts at about 12:30 local time (minutes after midnight)
CFG = EngineConfig(safety_margin=100, on_margin=100, import_tolerance=150, settle_time=30)

# The episodes (minutes:seconds from the first cycle), and the longest time the limit
# held the heater back in the minute after each one (more than 150 W exported) with
# 0.4.0. Measured with this same replay.
EPISODES = {
    "02:53": 20, "08:53": 30, "31:54": 40, "46:09": 30, "47:09": 20, "47:44": 45,
    "48:19": 25, "48:54": 30, "49:34": 25, "51:49": 40, "52:24": 20,
}
LOST_0_4_0_WH = 51  # surplus exported because of the limit, all through the replay
LOST_0_4_1_WH = 25


def cycle_of(offset: str) -> int:
    m, s = map(int, offset.split(":"))
    return (m * 60 + s) // CYCLE


@dataclass
class Replay:
    held: list[bool] = field(default_factory=list)  # per cycle: the limit held the heater back
    lost_wh: float = 0.0
    writes: list[tuple[int, float]] = field(default_factory=list)
    switches: list[tuple[int, bool]] = field(default_factory=list)
    pump_reasons: list[str] = field(default_factory=list)
    missed_rises: int = 0  # cycles a rise was due (surplus exported now, not saturated) and not written
    import_wh: float = 0.0  # energy imported beyond the import tolerance
    metrics: Metrics = field(default_factory=Metrics)  # the spell as the metrics measure it

    @property
    def pump_changes(self) -> int:
        """How many times the pump's reason changed."""
        return sum(a != b for a, b in zip(self.pump_reasons, self.pump_reasons[1:], strict=False))


def replay() -> Replay:
    out = Replay()
    samples: deque[tuple[float, float, float, float, float]] = deque()
    pump_on, pump_change, marks = False, 0.0, {"on_since": None, "off_since": None}
    limit, written, lowered, saturated_since, last_action = 1600.0, None, False, None, None
    for i, (surplus, noise) in enumerate(ROWS):
        now = float(i * CYCLE)
        pump_w = 530 if pump_on else 0
        free = min(max(surplus - pump_w - 50, 0), HEATER_W)  # what the diverter would take
        heater = min(free, limit)
        out.held.append(free - heater > 150)
        out.lost_wh += (free - heater) * CYCLE / 3600
        export = surplus - pump_w - heater
        out.import_wh += max(-export - CFG.import_tolerance, 0) * CYCLE / 3600
        reading = max(heater + noise, 0)
        samples.append((now, max(export, 0), max(-export, 0), pump_w, reading))
        while samples[0][0] <= now - WINDOW:
            samples.popleft()
        n = len(samples)
        meas = Measurements(
            sum(s[1] for s in samples) / n, sum(s[2] for s in samples) / n, max(export, 0), max(-export, 0)
        )
        pump_avg, heater_avg = sum(s[3] for s in samples) / n, sum(s[4] for s in samples) / n
        pump = LoadState(
            id="pump", priority=3, nominal_w=530, is_on=pump_on, owned=pump_on, last_change=pump_change,
            min_on=900, min_off=300, on_delay=300, off_delay=120,
            min_pending=True, min_priority=1, planned=True, average_w=pump_avg, **marks,
        )
        regulator = Regulator(
            auto=True, current=limit, minimum=0, maximum=1600, threshold=100, interval=30,
            written=written, lowered=lowered, output=100 * heater / HEATER_W,
        )
        heater_load = LoadState(
            id="heater", priority=2, nominal_w=1600, is_on=True, actual_w=reading, average_w=heater_avg,
            kind=LoadKind.REGULABLE, regulator=regulator, saturated_since=saturated_since,
        )
        d = decide(now, meas, [pump, heater_load], CFG, last_action)
        out.pump_reasons.append(d.reasons["pump"])
        out.metrics.record(CycleSample(
            time=now, day="2026-12-02", slot=(START + i * CYCLE // 60) // 5, elapsed=CYCLE, solar=True,
            maintenance=False, export_w=max(export, 0), import_w=max(-export, 0), safety_margin=CFG.safety_margin,
            loads=tuple(load_samples([pump, heater_load], d, CFG)),
        ))
        marks = {"on_since": d.on_since.get("pump"), "off_since": d.off_since.get("pump")}
        saturated_since = d.saturated_since.get("heater")
        target = d.limits.get("heater", 1600)
        # At its top (1440 W under a 1456 W limit) the heater is saturated: a higher limit is no use.
        due = target - limit >= 100 and export > CFG.saturation_export and "heater" not in d.saturated
        if due and "heater" not in d.writes:
            out.missed_rises += 1
        if "heater" in d.writes:
            limit, written = d.writes["heater"], now
            lowered = limit < 1600
            out.writes.append((i, limit))
        if d.action is not Action.NONE:
            pump_on, pump_change, last_action = d.action is Action.TURN_ON, now, now
            out.switches.append((i, pump_on))
    return out


def longest_hold(held: list[bool], first: int, last: int) -> int:
    best = run = 0
    for h in held[first:last]:
        run = run + CYCLE if h else 0
        best = max(best, run)
    return best


def test_relay_ahead_never_holds_the_heater_back() -> None:
    r = replay()
    assert r.writes == [] and r.lost_wh == 0 and not any(r.held)
    assert all(longest_hold(r.held, cycle_of(t) - 2, cycle_of(t) + 12) == 0 for t in EPISODES)
    assert r.missed_rises == 0


def test_pump_still_runs_on_surplus() -> None:
    # It went on 13:55 into the spell and off at 44:40, as it did that day, and once more in the
    # sunny end: the budget, smoothed as a whole, no longer jumps with the heater's meter.
    r = replay()
    assert [on for _, on in r.switches] == [True, False, True]
    assert abs(r.switches[0][0] - cycle_of("13:55")) <= 1 and abs(r.switches[1][0] - cycle_of("44:40")) <= 2
    # Clouds while it runs make the house import (134 Wh beyond the tolerance with 0.4.1);
    # its extra run in the sunny end adds a little.
    assert r.import_wh < 160


def test_metrics_of_the_spell() -> None:
    # 1.05 kWh of surplus in 56 minutes. The pump and the heater took 0.92 kWh of it and
    # 0.07 kWh from the grid when a cloud caught them on. 0.26 kWh were exported: 0.07 kWh
    # while the pump waited for its switch-on delay or its minimum off time with enough
    # surplus (avoidable), the rest with the heater at its top or in dips too small for the pump.
    r = replay()
    day = r.metrics.day
    surplus = sum(row[0] for row in ROWS) * CYCLE / 3_600_000
    assert surplus == pytest.approx(1.05, abs=0.005)
    assert day.solar_used == pytest.approx(0.92, abs=0.01)
    assert day.grid_with_sun == pytest.approx(0.067, abs=0.005)
    assert day.spill_total == pytest.approx(0.256, abs=0.005)
    assert day.spill_avoidable == pytest.approx(0.074, abs=0.005)
    assert day.spill_while_blocked == 0
    assert r.metrics.solar_use == pytest.approx(0.925, abs=0.005)
    assert day.loads["heater"].solar_kwh + day.loads["pump"].solar_kwh == pytest.approx(day.solar_used)
    # Measuring changes nothing: the same switches as without it.
    assert [on for _, on in r.switches] == [True, False, True]
    line = [slot for slot in r.metrics.line("2026-12-02") if slot is not None]
    assert len(line) == 12 and sum(slot["seconds"] for slot in line) == len(ROWS) * CYCLE
