# Metrics

SolarSplit's mission is that the house uses as little grid as possible, respecting the
priorities and the objectives of every load. The metrics say how well a day went: how
much solar energy the managed loads took, how much was exported that they could have
taken, how much grid they drew while the sun was out, and whether each load got what it
needed.

The metrics only observe. They read what every cycle measured and decided and add it
up; nothing here goes back into a decision. If measuring fails, the error is logged and
the control loop carries on exactly as before.

## When a cycle is measured

Energy is added in every cycle with **solar production** (any mode but `no_solar`),
**outside a maintenance window** and with a **known grid reading**. Each cycle counts
for the time since the previous one (120 s at the most, after a gap). The readings are
the latest ones, not the smoothed ones the engine decides with.

A cycle belongs to the local day it runs in. The totals start again at local midnight.

Nothing is measured during the **start-up window** (mode `starting`: the first seconds
after a start, while an input entity still has no state, a minute at the most): no
energy, no objective, no slot of the line. The time of the window is not charged to the
first cycle after it.

## What is measured

"Managed loads" are the loads whose power is SolarSplit's in that cycle: the relay loads
it switched on, a regulable load in its automatic mode, a grid-feed load available for
surplus, and a relay load in grid fill. A load that is manual, not managed, unavailable,
outside its automatic mode (`external`) or left alone for another reason is not one of
them: SolarSplit did not put its power there.

| Total | Per cycle | Meaning |
| --- | --- | --- |
| `solar_used` | max(0, power of the managed loads − grid import) | Solar energy the managed loads took. |
| `grid_with_sun` | min(grid import, power of the managed loads) | Grid energy the managed loads took while the sun was out. The mission wants 0. |
| `spill_avoidable` | export, up to the room of the managed loads (below) | Energy exported that a managed load could have taken, blocked loads included. |
| `spill_while_blocked` | export left, up to the room of the blocked loads | The part of `spill_avoidable` that a load blocked by an external switch-off could have taken. |
| `spill_total` | export | Everything exported with solar production. |
| `production` | PV power | Energy of the PV sensor, if there is one. |
| `curtailed` | estimated curtailment, while the export is limited | Solar energy the inverter held back (estimated). See [export-control.md](export-control.md). |
| `savings` | `solar_used` × (buy price − sell price) | What that solar energy saved, at the prices of each moment. |

**Curtailed energy is treated like exported energy.** While the inverter's export is
limited, what it holds back is sun nobody used, just as an export would be. The part of
it a managed load could have taken (the same rule as below) is added to
`spill_avoidable`, and so it lowers *Solar use*; the rest is not avoidable. It is not
added to `spill_total`, which stays what the meter exported. The estimate is unknown,
never 0, without what it needs: then nothing is added.

**The import is charged to the managed loads first.** With 1000 W of managed loads and
300 W of import, 700 W count as solar and 300 W as grid, even if the 300 W were really
the oven's. It is the conservative choice: `solar_used` is never more than it was, and
`grid_with_sun` is never less. Grid fill (a relay load the plan runs from the grid to
meet its minimum) is counted the same way, so the grid it takes on purpose shows up in
`grid_with_sun`.

Each load's share of `solar_used` is in proportion to what it draws in the cycle.

### The causes

`grid_with_sun` and `spill_avoidable` are totals: on 29 December they were 0.36 and
0.43 kWh, and the totals did not say why. Each one is also kept by cause. The causes of
a cycle add up to what that cycle adds to the total, and the totals themselves are
worked out exactly as before. The cause is the reason the load shows in that cycle.

**Grid with sun.** The import charged to the managed loads is shared among them in
proportion to what each one draws, as the solar energy is, and each load's share goes to:

| Cause | The load's reason |
| --- | --- |
| `grid_fill` | `grid_fill`, `grid_fill_no_price`, `grid_fill_urgent`: the plan, or an urgent minimum, bought it. |
| `request` | `run_request`, `hold`: a participant asked for the load to run or to stay on. |
| `grid_allowance` | The part of a regulable load's share that its grid allowance covers (TankWise taking grid on purpose), whatever its reason. |
| `min_on_time` | `min_on_time`: the surplus went and the minimum on time kept the load on. |
| `off_delay` | `off_delay`, `settling`: the switch-off was waiting for its delay or for the settle time. |
| `regulation` | The rest of what the loads that regulate themselves took (regulable, variable and grid-feed loads): they lag behind the surplus. |
| `other` | Anything else, such as a relay load inside the import tolerance. |

**Avoidable spill.** Every watt the walk of the next section gives to a load carries the
cause of that load:

| Cause | The load's reason |
| --- | --- |
| `on_delay`, `min_off_time`, `settling`, `waiting_higher`, `no_budget`, `source_change` | That same reason. |
| `regulation` | A regulable or grid-feed load being regulated that had not taken it yet. |
| `blocked` | The load was blocked by an external switch-off. It is equal to `spill_while_blocked`. |
| `other` | Anything else. |

They are published as the `causes` attribute of *Avoidable spill today* and *Grid with
sun today* (kWh, only the causes above 0), and in the summary of the day as
`spill_avoidable_causes` and `grid_with_sun_causes`, so the history has them too. A day
saved by a version before 0.16.0 has no causes, and on the day of the update they only
cover what was measured after it.

**Savings.** With a buy and a sell price sensor: `solar_used` × (buy − sell), each cycle
at the price of the current hour (the `price_HHh` attribute, or the sensor's state
without it). With no sell price sensor: `solar_used` × buy. With no buy price sensor
there is no savings sensor at all. A price that cannot be read is unknown, never 0: that
cycle adds nothing, and until a price is read the sensor is `unknown`.

## Avoidable spill

Export is avoidable when a managed load had room to take it and what kept it from doing
so was SolarSplit itself.

**The room of a load:**

- A **regulable** load (a water heater behind a diverter) being regulated and not
  saturated: from what it draws up to its maximum limit (or its element's power, when
  TankWise says it). A saturated load (output at the top, or leaving the surplus: a
  thermostat cut, a full tank) has no room.
- A **grid-feed** load (an EV charger) being told its grid and not saturated: up to its
  maximum; while it draws nothing, only once the export reaches its minimum.
- A **relay** load that is off for one of the reasons below, or blocked by an external
  switch-off: its nominal power, once the
  export covers it with the margins the engine asks for (nominal power + switch-on
  margin + safety margin). A relay cannot take 300 W of a 530 W pump, so a smaller
  export is not avoidable.

Each cycle the loads are walked in priority order and each takes the export left, up to
its room. **Export up to the safety margin is never avoidable**: it is the margin doing
its job (and a diverter that holds the grid at a few watts of export would otherwise
count as waste all day).

**Counts as avoidable** (SolarSplit's own settings, timing and protections):

| Reason of the load | Why |
| --- | --- |
| `on_delay` | The surplus covered it, and it waited for its switch-on delay. |
| `min_off_time` | Its minimum off time held it. |
| `settling` | The settle time after another change held it. |
| `waiting_higher` | *Do not skip*: it waited for a load before it. |
| `no_budget` | The engine saw no budget, but the export really covered it (the smoothing, or what the loads ahead claimed). |
| `fits` | It was about to be switched on. In shadow mode it never is: the avoidable spill then shows what leaving shadow mode would recover. |
| `source_change` | The grid reading had just moved to another sensor. |
| `limited`, `full_power`, `grid_feed`, `grid_feed_reserved` | A regulable or grid-feed load that is not saturated and draws less than it could. |
| `switched_off` | The load is `blocked` by an external switch-off and SolarSplit will not switch it back on. See below. |

`off_delay` is in the list too, but a load waiting for it is on, so it has no room.

**Does not count** (the user's own choices, or nothing to decide):

| Situation | Why not |
| --- | --- |
| `manual`, `unmanaged` | The user decides for that load: manual mode, or its **Manage** switch off. |
| `unavailable`, unknown conditions | Unknown data is unknown: the load is left as it is. |
| `external` | A regulable load outside its automatic mode. |
| `target_reached` | It had nothing left to do today. |
| `not_eligible`, `global_condition`, `out_of_season` | Its usage condition, the global condition or the season say no. |
| `waiting_request` | An on-demand load nobody asked for. |
| A saturated regulable load | The heater's thermostat cut: it takes nothing. |
| `paused`, export limited without export control, `grid_unknown` | The loop is not deciding: the master switch is off, or there is nothing to measure. |
| A maintenance window | Nothing is measured at all. |

**Blocked loads.** A load blocked by an external switch-off (`blocked`, reason
`switched_off`: a relay load something else switched off, or a regulable load whose
switch is off) is SolarSplit's own failure to use the surplus, whatever caused the
block: the block is its own protection, and a day lost to it must show as a bad day.
The export the load could have taken, with the same room and thresholds as any other
load, is **avoidable**. The blocked loads are walked after the others, and their part
is also kept in `spill_while_blocked`, so it can be told apart: `spill_while_blocked`
is always a part of `spill_avoidable`, never an addition to it. A blocked load that
would not run anyway (maximum reached, usage condition off, out of season, no request)
has no room.

Only what the user chose on purpose stays out: a load with **Manage** off, a load in
manual mode, a load out of season, air conditioning nobody asked for, and everything
while the master switch is off.

## Objectives met

A percentage of the day: the mean of the loads that have an objective today.

| Load | Its percentage |
| --- | --- |
| **Minimum hours** (a pool pump) | Hours done ÷ minimum hours, 100 % at the most. Before the deadline it is the progress so far; once the deadline has passed it is the final result (`final`), and hours made later do not change it. It starts again with the objective's day: open and with that day's hours. An objective is only closed by its own day's deadline: while a deadline entity still shows the deadline of the day before (a date and time at or before the start of the objective's day), the objective has no value yet, and a closed objective whose deadline is moved later is open again. A minimum of 0 h, or one that cannot be read, is no objective. |
| **On demand** (air conditioning) | Time it was requested and on ÷ time it was requested, with sun. Without a request today it does not count. |
| **Urgency** (a water heater with TankWise) | 100 % less the share of the time with sun in which it was urgent. The source is the load's urgency entity or, in cooperative mode, TankWise's urgency. Without a source the load does not count. For a grid-feed load (an EV charger) only the time it is available for surplus is time with sun (below). |

A load has one objective: its minimum hours if it has them; else its requests, if it is
on demand; else its urgency.

### Minimum hours and the sensor of hours done

The hours done come from one place, in every cycle and whoever is running the load:

- **With a sensor of hours done** on the load (*Hours-on sensor*, for example the hours
  filtered today that the pool integration counts): its value, as it is. Hours the load
  runs while it is not managed (its **Manage** switch off during a boost, a person who
  switched it on) are in that sensor, so they count. The percentage is the sensor ÷ the
  minimum hours, 100 % at the most.
- **Without one**: SolarSplit's own count of the time the load is on in the objective's
  day, which also runs while the load is not managed or is manual.

The **minimum** is read in every cycle too. With a minimum entity, the percentage follows
it: if the entity asks for more hours during the day, the percentage goes down, and the
one that counts for the final result is the minimum in force when the deadline passes.
On 17 December a pump with a minimum of 2 h had done 1.93 h when a boost took it; the
pool integration then raised its minimum to 3.5 h, and with 3.38 h done at the 17:00
deadline the day closed at 96.6 %, not at 100 %: the hours of the boost counted, the
minimum had grown.

**Minimum hours that are met count, whoever made them.** A load that was never managed
with sun today is left out (below) while its minimum is not met; once the hours done
reach the minimum it counts, at 100 %, and its breakdown still says why it is excluded
(`counted: true` with `excluded: unmanaged`, for example). A pump that did all its hours
in a boost has met its objective.

Only the user's own choices take a load out, and only when they cover the whole day:
**a load counts if it was managed at some moment of the day with solar production**, with
what it has done. A pump that did its 4 hours with sun and is then handed to another
integration (its **Manage** switch off) when its deadline arrives still counts, at 100 %.
A load that was never managed with sun today is left out, unless it has minimum hours
and has met them: its percentage is still shown
in the breakdown, with `counted: false` and the reason in `excluded`. A load that counts
although it is excluded right now has `counted: true` and keeps the reason in `excluded`.

| `excluded` | The load does not count while… |
| --- | --- |
| `unmanaged` | its **Manage** switch is off. |
| `manual` | it is in manual mode (someone switched it against SolarSplit, on or off). |
| `out_of_season` | it is out of season. |
| `paused` | the master switch is off: no load counts. |
| `not_available` | it is a grid-feed load with an urgency objective that is not available for surplus (no car plugged in, the charger out of its surplus mode), or that is not known. |

**A car that is not plugged in is not an objective met.** A grid-feed load with an
urgency entity that is never urgent used to count at 100 % even with no car connected
all day, and raised the mean. Now the time in which the load is not available (or that
is not known) adds nothing to its objective. If it was not available at any moment with
sun it does not count (`counted: false`, `excluded: not_available`); if it was, for two
hours say, it counts with those two hours. The objectives of the other loads do not
change, and the days already in the history are not worked out again.

An on-demand load nobody asked for has no objective at all. **A blocked load counts**,
with what it has done: a pump blocked all day is 0 % of its hours, and it pulls the
mean down. Its breakdown has `blocked: true`.

If no load has an objective that counts today, the sensor is `unknown`, not 100 %.

**Before the first sun.** Until the day's first cycle with solar production there is
nothing to judge, so the sensor is `unknown` instead of a 0 % that means nothing. The
one exception is a load with minimum hours that has already done some (from the grid,
before dawn): it counts from then on, alone. From the first cycle with solar production
every load with an objective counts.

## The sensors

All of them belong to the SolarSplit device. The entity IDs depend on the language of
Home Assistant; the websocket command below returns them by key.

| Sensor (key) | Unit | Value | Attributes |
| --- | --- | --- | --- |
| Solar used today (`solar_used_today`) | kWh | `solar_used` | `production`, `loads` |
| Avoidable spill today (`avoidable_spill_today`) | kWh | `spill_avoidable` | `spill_total`, `spill_while_blocked`, `causes` |
| Grid with sun today (`grid_with_sun_today`) | kWh | `grid_with_sun` | `causes` |
| Solar use (`solar_use`) | % | `solar_used` ÷ (`solar_used` + `spill_avoidable`) | `average_7d` |
| Objectives met (`objectives_met`) | % | see above | `average_7d`, `loads` |
| Day score (`day_score`) | % | weighted mean of the two | `average_7d`, `use_weight`, `objectives_weight`, `history` |
| Savings today (`savings_today`) | currency | `savings` | |
| Curtailed energy today (`curtailed_today`) | kWh | `curtailed` | `average_7d` |

- The energy sensors and the savings are totals (`state_class: total`) with
  `last_reset` at local midnight. *Savings today* only exists with a buy price sensor,
  and *Curtailed energy today* with [export control](export-control.md) (a mode chosen,
  or an export-limited entity set).
- **Solar use** is `unknown` until something was used or avoidably exported: a day
  without surplus has no percentage.
- **Day score** is `unknown` until the day's first cycle with solar production. From
  then on it is (Solar use × its weight + Objectives met × its weight) ÷ (sum of the
  weights). The weights are the settings *Day score: weight of the solar use* (60) and
  *Day score: weight of the objectives met* (40); only their proportion matters. When
  one of the two percentages is unknown, the other is the whole score; when both are,
  the score is `unknown`.
- `average_7d` is the mean of that percentage over the days kept in the history (the
  last 7 days measured, today not included), skipping the days it was unknown. A day
  without a single cycle with solar production (Home Assistant stopped, the PV sensor
  down, a maintenance window all day) is not kept in the history and is in no average.
- `loads` is the breakdown by load name: `solar_kwh` and `objective` (`type`: `hours`,
  `urgency` or `request`; `value` in %; `counted`; `excluded`; `blocked`; `final`).
- `causes` is the total by cause, in kWh: only the causes above 0 (see
  [The causes](#the-causes)).
- `history` is one summary per day of the last 7 days, oldest first, with the same
  totals and percentages, and the causes of the days measured from 0.16.0 on.
- `loads` and `history` are not recorded in the database.

The totals of the day, the last 7 days and the line below are saved as each 5-minute
slot closes (if anything changed), at the day change, when the integration is unloaded
and when Home Assistant stops. A restart keeps them, and one without a clean stop (a
power cut) loses 5 minutes at the most. A day that ended while Home Assistant was
stopped is closed at the next start.

## The line of the day: `solarsplit/day`

For the [card](card.md) that comes with the integration, or any other. The day is kept in 5-minute slots, for today and the last day
before it, and served by a websocket command instead of a sensor attribute.

Request:

```json
{"type": "solarsplit/day", "entry_id": "<config entry ID>", "date": "2026-12-14"}
```

`entry_id` is optional (the first loaded entry) and so is `date`, a local date (today).
Response (shortened):

```json
{
  "entry_id": "<config entry ID>",
  "title": "SolarSplit",
  "date": "2026-12-14",
  "start": "2026-12-14T00:00:00+01:00",
  "slot_minutes": 5,
  "slots_per_day": 288,
  "loads": {"<load ID>": "Water heater"},
  "slots": [null, null, {"seconds": 300, "production": 2500, "export": 400, "import": 0,
             "loads": {"<load ID>": 1000}, "avoidable": true, "avoidable_spill": 400,
             "export_limited": false, "curtailed": 0}],
  "summary": {"date": "2026-12-14", "solar_used": 1.8, "spill_total": 6.4, "solar_use": 48.7},
  "entities": {"solar_used_today": "sensor.solarsplit_solar_used_today"},
  "managed_loads": [{"id": "<load ID>", "name": "Water heater",
                     "entities": {"load_state": "sensor.water_heater_state"}}]
}
```

- `slots` always has 288 entries: entry `n` covers the 5 minutes that start `n × 5`
  minutes after local midnight. An entry is `null` when nothing was measured in it (Home
  Assistant stopped, grid unknown, maintenance window, or not reached yet).
- Powers are in W, the mean over the `seconds` measured in the slot. `production` is
  `null` without a PV reading. `loads` has every load that drew power in the slot, managed or
  not; a load that is not listed drew nothing (or its power was unknown). `avoidable` says whether the slot had avoidable spill; `avoidable_spill` is its
  mean in W. `export_limited` says whether the inverter's export was limited for at
  least half of the slot, and `curtailed` is the mean W it held back (estimated).
- The line covers the whole day, night included; the energy totals only the time with
  solar production.
- `summary` is that day's totals (the same record as an entry of `history`, with
  `loads`); `null` for a day that is no longer kept. A date without a line gets an empty
  `slots` list.
- `entities` maps a key to its entity ID: the metric sensors (`solar_used_today`,
  `avoidable_spill_today`, `grid_with_sun_today`, `solar_use`, `objectives_met`,
  `day_score` and, with a price sensor, `savings_today`), the sensors of the loop
  (`budget`, `assigned_power`, `mode`, `last_decision`), the master switch (`active`)
  and, with [export control](export-control.md), `export_limited`, `export_reason`,
  `curtailment`, `curtailed_today` and the select `export`.
- `managed_loads` lists the loads SolarSplit switches or regulates, in the order they
  were added, each with the entity IDs of its own entities by key: `load_state`,
  `load_reason`, `on_today`, `managed`, `priority` and, when the load has them,
  `objective_pending`, `objective_deadline` and `request`. A dashboard finds every
  entity from the entry alone, whatever its name or language.
- Errors: `not_found` (no loaded SolarSplit entry with that ID) and `invalid_format`
  (the date).

`solarsplit/entries` (no parameters) lists the loaded entries, for the editor of a
card: `[{"entry_id": "<config entry ID>", "title": "SolarSplit"}]`.

## A real day

14 December, a sunny winter day: **17.0 kWh** of production, **6.4 kWh** exported. Two
things went wrong:

- The pool pump (530 W, a 2 h minimum) was `blocked` with reason `switched_off` all
  day, until the evening.
- The water heater was outside its automatic mode (`external`) until 11:00, took the
  surplus at about 1560 W from 11:00 to 12:10 and then its thermostat cut: the tank was
  full.

From the 5-minute means of that day, this is what the metrics give:

| Total | kWh | Where it comes from |
| --- | --- | --- |
| `production` | 17.0 | |
| `solar_used` | 1.8 | The heater's 70 minutes; no import meanwhile. |
| `grid_with_sun` | 0.0 | |
| `spill_total` | 6.4 | Exported from 10:00 to 16:00. |
| `spill_avoidable` | ≈ 1.9 | The pump's 530 W in every slot in which the export covered it. |
| `spill_while_blocked` | ≈ 1.9 | All of the avoidable spill was the blocked pump's. |

- **Solar use ≈ 49 %.** 1.8 ÷ (1.8 + 1.9): half of what the managed loads could have
  taken was exported instead, because the pump was blocked.
- **Avoidable spill ≈ 1.9 kWh, all of it while blocked.** Of the 6.4 kWh exported,
  1.9 kWh could have gone to the pump. The other 4.5 kWh were exported with the heater
  outside its automatic mode or full, and no other load to give them to.
- **Objectives met.** The pump counts with what it did: `hours`, 0 %, `counted: true`,
  `blocked: true`. With the pump as the only objective the sensor is 0 %; a heater with
  a source of urgency would be averaged with it.
- **Day score ≈ 29 %** with the default weights and the pump alone
  (0.6 × 49 % + 0.4 × 0 %): a bad day, as it was.

The first version of these metrics (0.10.0) left the blocked load out of both
percentages, and scored this same day at about 99 %. A block is SolarSplit's own
protection, so what it costs is counted as SolarSplit's.
