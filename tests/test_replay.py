"""Replay of a real cloudy day: a diverter behind a pool pump, with clouds coming and going.

`data/cloudy_day.json` has one row per 5 s cycle from 12:20:09 to 13:16, read from
the grid meter and the heater's own meter: the surplus the pump and the heater
could share (grid export plus what both drew), and how far the heater's meter
reading at the cycle was from its 5 s mean (its sigma-delta output makes it jumpy).

The plant is simple. The diverter keeps the grid at -50 W within a second, under
the limit SolarSplit writes, up to the heater's 1440 W. The pump (relay, 530 W, no
meter) is ahead of the heater: its minimum hours put it first in planned hours.
That day the limit held the heater back for up to 45 s while surplus was exported,
in eleven episodes the diverter's own logs flagged.
"""

import json
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from custom_components.solarsplit.engine import (
    Action,
    EngineConfig,
    LoadKind,
    LoadState,
    Measurements,
    Regulator,
    decide,
)

ROWS = json.loads((Path(__file__).parent / "data" / "cloudy_day.json").read_text())
START = 12 * 3600 + 20 * 60 + 9  # 12:20:09, the first cycle
CYCLE = 5
WINDOW = 30  # smoothing window
HEATER_W = 1440  # the heater at 100 %
CFG = EngineConfig(safety_margin=100, on_margin=100, import_tolerance=150, settle_time=30)

# The episodes, and the longest time the limit held the heater back in the minute
# after each one (more than 150 W exported), with limit rises waiting the interval
# as before. Measured with this same replay.
EPISODES = {
    "12:23:02": 20, "12:29:02": 30, "12:52:03": 40, "13:06:18": 30, "13:07:18": 20, "13:07:53": 45,
    "13:08:28": 25, "13:09:03": 30, "13:09:43": 25, "13:11:58": 40, "13:12:33": 20,
}
LOST_BEFORE_WH = 51  # surplus exported because of the limit, all through the replay


def cycle_of(clock: str) -> int:
    h, m, s = map(int, clock.split(":"))
    return (h * 3600 + m * 60 + s - START) // CYCLE


@dataclass
class Replay:
    held: list[bool] = field(default_factory=list)  # per cycle: the limit held the heater back
    lost_wh: float = 0.0
    writes: list[tuple[int, float]] = field(default_factory=list)
    switches: list[tuple[int, bool]] = field(default_factory=list)
    missed_rises: int = 0  # cycles a rise was due (surplus exported now, not saturated) and not written


def replay() -> Replay:
    out = Replay()
    samples: deque[tuple[float, float, float]] = deque()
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
        samples.append((now, max(export, 0), max(-export, 0)))
        while samples[0][0] <= now - WINDOW:
            samples.popleft()
        n = len(samples)
        meas = Measurements(
            sum(s[1] for s in samples) / n, sum(s[2] for s in samples) / n, max(export, 0), max(-export, 0)
        )
        pump = LoadState(
            id="pump", priority=3, nominal_w=530, is_on=pump_on, owned=pump_on, last_change=pump_change,
            min_on=900, min_off=300, on_delay=300, off_delay=120,
            min_pending=True, min_priority=1, planned=True, **marks,
        )
        regulator = Regulator(
            auto=True, current=limit, minimum=0, maximum=1600, threshold=100, interval=30,
            written=written, lowered=lowered, output=100 * heater / HEATER_W,
        )
        heater_load = LoadState(
            id="heater", priority=2, nominal_w=1600, is_on=True, actual_w=max(heater + noise, 0),
            kind=LoadKind.REGULABLE, regulator=regulator, saturated_since=saturated_since,
        )
        d = decide(now, meas, [pump, heater_load], CFG, last_action)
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


def test_replay_follows_the_real_day() -> None:
    # The pump went on at 12:34:04 and off at 13:04:44 that day
    r = replay()
    assert [(i, on) for i, on in r.switches] == [(cycle_of("12:34:04"), True), (cycle_of("13:04:49"), False)]


def test_limit_rises_are_written_while_surplus_is_exported() -> None:
    r = replay()
    assert r.missed_rises == 0
    assert r.lost_wh < LOST_BEFORE_WH * 0.6


def test_episodes_hold_the_heater_back_no_longer_than_before() -> None:
    r = replay()
    now = {clock: longest_hold(r.held, cycle_of(clock) - 2, cycle_of(clock) + 12) for clock in EPISODES}
    assert all(now[clock] <= before for clock, before in EPISODES.items()), now
    assert sum(now.values()) < sum(EPISODES.values()) * 0.7
    # 12:52: the sun came back after the limit fell to 150 W; the heater waited 40 s before
    assert now["12:52:03"] <= 20
