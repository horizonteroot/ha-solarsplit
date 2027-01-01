# SolarSplit design

SolarSplit makes the house's loads run on the solar surplus, with as little grid as
possible, in the order of their priorities. It only acts with solar production: without
it (mode `no_solar`) it switches nothing on by surplus and leaves alone what it did not
switch on.

## Modules

| Module | Role |
| --- | --- |
| `engine.py` | One control cycle as a pure function: measurements and load states in, one decision out (at most one switch, plus the limits of regulable loads). No Home Assistant imports. |
| `planner.py` | The hours a relay load with a minimum runs in before its deadline, and the surplus the plans reserve per hour. No Home Assistant imports. |
| `forecast_correction.py` | The hour-by-hour correction of the solar forecast, learned from the real production: one factor per hour of the day, used only where it has proved better than the original forecast. No Home Assistant imports. |
| `meter_compare.py` | The difference between the main grid meter and the backup one: its 30-minute mean and the notice it raises. It only observes. No Home Assistant imports. |
| `solar.py` | Solar production with a time hysteresis, cycle by cycle. No Home Assistant imports. |
| `maintenance.py` | The maintenance window: the maintenance entity and its margin, and devices of loads unavailable or restarted. Both kinds of window stop the learning and hold every switch. No Home Assistant imports. |
| `coordinator.py` | Reads Home Assistant, builds the engine's inputs, keeps the memory that survives restarts, runs the plan and executes the decision. It never decides. |
| `coordination.py` | The coordination with the participants ([the protocol](coordination-protocol.md)): one session per participant entry (detection, hello, heartbeat, bye, the mode states) and the data messages. It only talks through events on the bus. |
| `export_control.py` | [Export control](export-control.md): when the inverter's export is limited (`manage_step`, with the closed loop of a limit in %), the probing of loads while something else limits it (`probe_step`), the estimate of the curtailment, the confirmation of a release (`release_step`) and the suspicion of a limit nobody released (`suspect_step`). No Home Assistant imports; it knows no inverter, only "limit" and "release". |
| `metrics.py` | How well the surplus is used ([metrics](metrics.md)): energy per cycle, avoidable spill, objectives met, the day's 5-minute line. It only observes: nothing goes back into a decision, and a failure is logged and never stops a cycle. No Home Assistant imports. |
| `websocket.py` | The websocket commands of the card (`docs/card.md`): `solarsplit/day`, the day's line and the entities it reads, and `solarsplit/entries`. |
| `frontend.py` | Serves the bundle of the card and adds it to the dashboard resources. Its sources are in `frontend/`. |
| `sensor.py`, `switch.py`, `number.py`, `binary_sensor.py`, `select.py` | Entities that show the last cycle. |

## When nothing is switched

The engine takes a `hold` reason from the coordinator. With it the cycle is worked out as
usual (budget, reasons, the limits of regulable loads) but no load is switched on or off,
and the switch-on and switch-off marks are dropped, so every delay starts again once the
hold ends. Two things hold a cycle:

- **Maintenance** (`maintenance`): a maintenance window is in force, whatever opened it:
  the maintenance entity is on, or went off less than its margin ago, or a device of a
  load is unavailable (for 15 minutes at most) or came back or restarted less than the
  margin ago. With the entity it holds from the first cycle that sees it on. It was added
  after a pump was switched on in the middle of a firmware update: until 0.8.0 the window
  only stopped the learning. Until 0.13.0 a window opened by a device alone did not hold,
  so that a device with poor coverage would not stop the loop; a pump switched off inside
  the window its own device had opened by restarting showed that a decision taken with
  the readings of that moment is worse than no decision. It holds in every mode and for every cause, the
  requests of a participant and their end included; only a safety stop is carried out.
- **A change of grid sensor** (`source_change`): the grid reading moved from the main
  sensors to the backup one, or back, less than one smoothing window ago. The samples of
  the smoothing are dropped at the change, so the two meters are never averaged together.

The grid is unknown only when neither the main sensors nor the backup one give a fresh
reading. The main sensors rule whenever they are fresh.

**The two meters are compared, and nothing else.** The main meter drifts away from the
backup one at times, for no known reason: in 5-minute means of two real days the median
of main less backup was 11 W, but one whole hour stayed around -160 W, and in 30-minute
means the difference was over 100 W for 10 % of the time and over 150 W for 2 %, with a
maximum of 175 W. While both give valid readings (the same rule for frozen data for
both), every cycle takes the signed difference, main less backup with import positive,
and its 30-minute mean (`meter_compare.py`). A missing reading is never 0 W: with less
than 20 minutes of valid readings in the window the mean is unknown. The diagnostic
sensor *Grid meter difference* shows it, and a repair issue (a warning, not fixable) is
raised while its absolute value is above the *Grid meter difference notice* (150 W; 0
turns it off) and withdrawn below 70 % of it, when the notice is turned off, when the
backup sensor is removed and on unload. SolarSplit cannot know which meter is wrong, so
the meter in use is never changed and no reading is corrected for it: the engine decides
exactly the same with and without a difference.

## Solar production

The reading (the solar production entity, or the PV sensor against its threshold, with
50 W of hysteresis) goes through `SolarTracker`: production starts after 120 s of
readings that say so, without a break, and ends after 300 s of readings that say there
is none. Unknown counts as none. Leaving `no_solar` is the quicker of the two because a
wrong `no_solar` leaves loads unmanaged, while a few more minutes of `normal` at dusk
cost nothing: with no surplus the engine switches its own loads off anyway. The first
usable reading after a start is taken as it is.

## The budget

Every cycle the budget is the smoothed export less the smoothed import, plus what the
loads SolarSplit controls already draw (it can be handed out again), less the safety
margin. Loads are then walked in priority order; each takes what it needs from what is
left.

- A **relay** load (the pool pump) switches on when the budget left covers its power
  plus the switch-on margin, and off when it no longer covers its draw within the import
  tolerance. Switch-on and switch-off delays, and minimum on and off times, keep a passing
  cloud from switching it.
- **The surplus of this instant must cover a switch-on too.** The budget is smoothed (30 s
  by default), so it lags behind a surplus that has just gone. A real case: a 530 W pump
  had waited its 300 s with about 1800 W of surplus; the house took 2000 W more, five
  seconds later the grid imported 310 W, the smoothed budget still said 1296 W and the
  pump went on, to run its 900 s of minimum on time from the grid. At the moment a relay
  load is switched on by surplus the engine now also asks that

  ```
  latest net export + what the controlled loads draw now − safety margin
      − what the loads ahead take or reserve  ≥  the load's nominal power
  ```

  with, for each load ahead, the larger of what this walk gives it and what it draws now.
  The threshold has no switch-on margin: the smoothed budget already asks for it. It is
  a brake for the cycle only: the load keeps its `on_since` mark, its reserve and its
  place in the walk, with the reason `on_delay`. If the surplus is back in the next cycle
  it goes on without waiting again; if it is really gone the smoothed budget falls and
  the mark is dropped as always. The power of a regulable load behind it counts as
  surplus (the diverter gives way), and what an unsaturated one ahead reserves does not.
  Grid fill, a run request, a hold and every switch-off are not affected; without the
  latest readings the smoothed budget decides alone. While the export is limited the
  engine gets the same virtual readings for both, with the surplus offered on top.
- A **regulable** load (the water heater behind a diverter) regulates its own power: in
  its automatic mode the diverter sends to the heater what would be exported. SolarSplit
  only writes its power limit. A relay load ahead of it does not lower the limit: the
  budget already counts what the heater draws, so the relay switches on, and the diverter
  gives way within seconds.

### A relay load and a regulable load

With the pool pump (530 W) ahead of the water heater (up to 1600 W):

| Surplus | Pump | Heater |
| --- | --- | --- |
| Enough for both (2500 W) | On | At its limit, 1600 W |
| Enough for the pump only (1200 W) | On | The rest, about 670 W |
| Not enough for the pump (400 W) | Off | All of it, 400 W |

Going from the second case to the third with the pump on, the pump goes off after its
switch-off delay, and not before its minimum on time. Until a regulable load is
**saturated** (its output at the top, or surplus still exported while it draws well below
its limit, for a minute: a thermostat cut), it keeps for the walk what it could take up
to its limit, so a relay load behind it does not start. Once saturated, the loads behind
it get what it does not use.

### A load that follows the grid it is told

A **grid-feed** load (an EV charger that follows the surplus) regulates itself from a grid
power reading it gets over MQTT. Given the real grid it would race the diverter and the
relays for the same surplus, whatever its priority. SolarSplit cannot limit it, so it tells
it a different grid:

```
virtual grid = real grid (latest reading, positive import) + reserve ahead
```

The reserve is not a second set of rules: it falls out of the walk. Every load that takes
its turn claims part of the budget; what it claims beyond what it draws now is, by
definition, surplus it has not taken yet: a regulable load that is not saturated (up to
its limit), a relay that is off and going to be switched on (its power, during its
delays). The sum of those differences over the loads walked before the grid-feed load is
its reserve. A load that is on claims what it draws, so it adds nothing: its draw is in
the real grid already.

The load itself claims like a regulable load: what it draws plus what it could take up to
its maximum, unless it draws nothing and what is left is under its minimum to start (then
nothing), or it is saturated (then only what it draws). Saturation is seen in its own
virtual grid: more than 150 W offered while it draws, or its minimum while it does not,
for 3 minutes (longer than the device's own smoothing and start delay). Once saturated it
stays so at the power it settled at, so the loads behind it are not switched back and
forth with the surplus it leaves; it is released when it falls below that power with
nothing left on offer, which means the surplus dropped and it gave way first.

A heater ahead whose thermostat has cut is saturated because surplus is exported while it
draws nothing. The grid-feed load then takes that surplus, and it is exported no more: so,
while the heater draws nothing, what the grid-feed load behind it draws counts as surplus
the heater left. The heater is first again as soon as it draws.

That rule cannot tell a thermostat that closed again: the diverter finds no export, the
heater draws nothing and the grid-feed load keeps the surplus until the heater happens to
draw more than 50 W or becomes urgent. It is the limit of working alone. In a cooperative
session TankWise says whether the tank takes heat (`LoadState.accepts`, from
`accepts_heat` of `capacity_now`) and the rule is not used:

- `False`: saturated at once, with no export needed and no mark kept;
- `True`: not saturated; it claims up to its limit even at 0 W, so the reserve is in the
  grid-feed load's virtual grid in the next cycle and that load gives the surplus back.
  TankWise does not see the thermostat and may be wrong, so surplus really exported while
  the heater draws below its limit for the saturation time still saturates it, and what
  the grid-feed load then draws keeps it so for `peer_retry` (10 min) at most; after that
  the heater is offered the surplus again;
- `None` (no peer, an older TankWise, no temperature, a session that fell): the detection
  above.

`LoadState.rated_w` (TankWise's `heater_w`, the learned power of the element) is the most
the heater is taken to draw when it is below its limit: for what it claims and for
"drawing below its limit". The limit written to the device does not change.

The engine works the reserve out (`Decision.feeds`); the coordinator decides what goes to
the topic. The virtual grid, when the engine walked the load in normal mode outside a
maintenance window; the real grid, when it did not (not available, not managed, no solar
production, paused) or in a maintenance window, so the device behaves as it would alone;
and nothing at all when the grid is unknown, in shadow mode, or after an unload, so the
device's watchdog acts. A made-up value is never published. A load that is not available
for surplus is not controlled: what it draws is grid power, and is not handed out.

## Priorities

A load's place in the walk is, in this order:

1. its **urgency priority**, while its urgency entity is on (for the water heater,
   `binary_sensor.tankwise_plan_at_risk`): it then goes first even if another load has not
   met its minimum; on a tie, an on-demand load with *Before urgent loads* whose request is
   active (somebody switched it on) goes first, then the urgent load;
2. its **priority until the minimum**, while its minimum is missing before the deadline,
   in any hour with surplus for it, planned or not: using the sun now always means less
   grid later;
3. its normal priority.

With the pump at 1 until its minimum and 3 after it, and the heater at 2 (urgent: 1):
until the minimum the pump is ahead of the heater; after it, the heater goes first until
it is saturated and the pump uses what is left; while TankWise's plan is at risk, the
heater goes first all the time.

## Objectives and the plan

A relay load can have a minimum of hours before a deadline. The planner expects the
surplus of every hour from the solar forecast less the house's learned base load (or,
without a forecast, the surplus seen at that hour on the last days). An hour whose
expected surplus covers the load is **sunny**.

**The forecast is corrected hour by hour, where that has proved better.** A forecast is
wrong in a different way at each hour. Real data, forecast / produced in Wh by the local
hour they start at:

| Hour | 28 December | 29 December |
| --- | --- | --- |
| 08:00 | | 582 / 52 |
| 09:00 | | 1842 / 243 |
| 10:00 | 1917 / 2064 | 2669 / 2053 |
| 11:00 | 2398 / 3082 | 3148 / 3069 |
| 12:00 | | 3220 / 3326 |
| 13:00 | | 2928 / 3040 |
| 14:00 | 2039 / 2608 | 2362 / 2155 |
| 15:00 | 1288 / 1790 | 1588 / 1772 |
| 16:00 | 587 / 806 | 773 / 722 |

Early in the morning it is far too high (a shadow). In the afternoon it fell short on
the 28th and not on the 29th: the factors of the 28th applied to the 29th would have
made it worse. So a correction must prove itself before it is used.

- `HourlyCorrection` (`forecast_correction.py`) keeps, per local date and hour, the Wh
  produced and the Wh the **original** forecast gave that hour, for 14 days. It compares
  with the energy of the hour, never with the power `forecast_power` interpolates, and
  never with a forecast already corrected.
- It learns while the production read is the possible one: the export free (with the
  inverter's confirmation, if there is one, and no limit suspected), no maintenance
  window, and the PV sensor and the forecast available. An hour counts only if at least
  90 % of it was measured; otherwise it is dropped.
- Unlike the forecast factor, which learns with solar production only, it also learns in
  the cycles without it (`no_solar`), as long as the forecast gives sun to that hour.
  Producing little or nothing with sun forecast is the error to learn, not a gap in the
  measurement. On 29 December the production passed the 100 W threshold towards 09:00
  and the mode with sun started at 09:09:50: counting only from there, the hour from
  09:00 (1842 Wh forecast, 243 produced) was measured to 84 % at most and dropped, and
  the one from 08:00 (582 / 52) did not count at all, every day the sun rises at that
  hour. A missing reading is still not 0 W and does not count; a reading below zero (the
  inverter at rest) is 0 W. An hour the forecast does not list, or gives nothing to (the
  night), is not kept.
- The factor of an hour of the day is the median of produced ÷ forecast over its days,
  limited to 0–1.5. A day with less than 50 Wh of forecast in that hour is ignored.
- It is applied only with at least 4 valid days and only if it improves: the error of
  each day is worked out with the factor of the *other* days, and the correction is used
  only if the sum of those absolute errors is smaller than that of the original
  forecast. Otherwise the factor is 1.
- The factors change only when an hour closes, and they are part of what the plan is
  made from, so the plan is not made again in every cycle.
- The corrected forecast is applied in one place (`_planning_forecast`), which the plan
  and the surplus forecast share. `forecast_power`, the possible production, the
  forecast factor and the estimated curtailment keep the original forecast.
- The setting *Correct the forecast hour by hour* (on by default) only decides whether
  the plan uses it: off, the plan is the one of the original forecast, and the hours are
  still learned. The history is saved with the memory (the storage version does not
  change: a memory without it starts with no history) and shown in the diagnostics: per
  hour, the valid days, the factor, whether it is applied and the error with and
  without it.
- The hours are local hours of the day. On the day the clocks go back the hour that
  comes twice adds up into one cell, and its ratio still holds; on the day they go
  forward the missing hour has no cell.

- Sunny hours come first, in time order. Their sell price does not rank them: using the
  sun always means less grid, and the load takes the surplus of any hour while its
  minimum is missing, so the first sunny hours are the ones it will use.
- The hours that need the grid (**grid fill**) come next: those of the preferred window
  first, then by the cost of their grid part (the buy price for what the expected surplus
  does not cover); without prices, the last hours before the deadline. They must fit in
  the contracted power less the grid fill margin.
- The plan decides only the grid fill hours: in one of them the load is switched on
  without surplus, and its power is not counted in the budget.
- The published cost prices the surplus part of an hour at the sell price (what that sun
  would have earned exported) and the rest at the buy price.

The plan is made again every hour, when a price or the forecast changes, when an hourly
factor of the correction changes (only as an hour closes), and when the loads to plan,
their priority, power, minimum or deadline change.

## Reserved surplus

TankWise plans the water heater with the solar forecast. Part of that surplus goes to the
loads ahead of the heater, so SolarSplit publishes it as the **Reserved surplus** sensor
(W), recalculated every cycle from the current plans.

- The **reference load** is the first regulable load in the walk (the water heater).
  Without a regulable load, every plan counts.
- A load with a plan reserves while its place in the walk is before the reference load's
  (its priority until the minimum against the heater's priority, or its urgency priority
  while it is urgent).
- Only the hours its plan covers with the expected surplus count. A planned part of an
  hour is spread over what is left of it (the mean W).

State: the W reserved in the current hour. Attributes:

```yaml
hours:            # local hour start (ISO 8601 with offset): mean W reserved in that hour
  "2026-12-03T12:00:00+01:00": 530.0
  "2026-12-03T13:00:00+01:00": 530.0
loads:            # local hour start: names of the loads that reserve in it
  "2026-12-03T12:00:00+01:00": ["Pool"]
  "2026-12-03T13:00:00+01:00": ["Pool"]
reference_load: Water heater   # null without a regulable load
reference_urgent: false        # true: the heater is urgent, nothing is reserved
hours_if_not_urgent:           # like hours, as if the heater were not urgent
  "2026-12-03T12:00:00+01:00": 530.0
  "2026-12-03T13:00:00+01:00": 530.0
```

An hour that is not listed reserves 0 W. The hours cover today and tomorrow as far as the
plans go (up to each load's deadline). With the minimum met, or the heater urgent, `hours`
is empty.

A reader (TankWise) subtracts `hours_if_not_urgent[h]` from the surplus it expects at
hour `h`. While the heater is urgent nothing is really reserved (`hours` is empty), since
SolarSplit gives the heater the surplus first; but TankWise raises that urgency precisely
when the sun the reserve leaves is not enough, so it plans with the reserve as it would
be without the urgency, and keeps the urgency on while it counts on the whole surplus.
Reading `hours` instead would make the urgency switch itself off.

## Export control

The full description is in [export-control.md](export-control.md). The decisions behind it:

- **No inverter in the code.** The coordinator limits and releases through a switch, two
  scripts or a number; what each brand needs is a recipe in the documentation.
- **The engine is not changed.** While the export is limited the engine still receives
  measurements and returns one decision. In follow mode the coordinator gives it
  *virtual* measurements for the decision only: the real export plus the estimated
  curtailment on offer. Metrics, learning, grid-feed loads and the messages to TankWise
  use the real ones.
- **Loads first.** In manage mode the limit waits until what is exported is leftover no
  managed load can take (the same `spill_split` the metrics use), so limiting never
  competes with a load in its switch-on delay.
- **Measure, do not guess, when it is possible.** With an actuator the real surplus is
  measured by releasing the export for a short window. The estimate from the forecast
  is only used where nothing can be released (follow mode, a limit in %).
- **A wrong estimate costs one probe.** A probe that ends in import withdraws the whole
  offer and doubles the wait, so a bad forecast cannot make the loads cycle.
- **Fail free.** Every doubt (unknown grid or price, no solar production, an actuator
  that does not answer, unload, stop) releases the export. The order given is saved at
  once, so a restart without a clean stop knows the inverter may be limited.
- **An order is not a fact.** The actuator shows what SolarSplit ordered, not what the
  inverter did: a helper and its automation can run and reach nothing. A release is
  therefore given before Home Assistant stops (a shutdown job, while connections are
  open), and with a confirmation entity it stays pending, saved apart from the order,
  until the inverter shows it; it is repeated meanwhile, with a pulse where repeating
  the same value would change nothing. Without that entity the pattern of a limit
  nobody released is only reported. SolarSplit never writes to an actuator for a limit
  it did not set.
- **Nothing is learned from a production that may be held back.** The forecast factor
  only learns with the phase free, the confirmation entity (if any) saying free, and no
  limit suspected.
- **The mode sensor keeps `zero_injection`** for "the export is limited", whoever limits
  it, so dashboards and the coordination protocol see no new state.

## Coordination with the participants

The contract is [docs/coordination-protocol.md](coordination-protocol.md), kept byte for byte in
this repository (the canonical copy) and in every participant's. SolarSplit is the coordinator;
`coordination.py` keeps one `Session` per participant entry, whatever its domain.

- **Detection**: a message from any other domain whose entry is loaded, and the same device: the
  entities SolarSplit announces (the limit, mode and output entities of every regulable load, and
  the entity of every relay load) share an entity with the participant's, or belong to the same
  device. The device is looked for among the loads of the participant's profile.
- **Hello** in answer to a participant's hello, and on its own setup when a loaded entry exists of
  a domain it knows (`tankwise_heater`, `tankwise`, which TankWise used before its 0.34.0, and every
  domain it has had a session with: they are saved in the memory). The highest version both understand is used; none in common: independent and a repair
  issue, for that session only.
- **Heartbeat** every 60 s to every session, with the option and whether a maintenance window is
  open. Without a participant's heartbeat for 5 min its session is `degraded`; a heartbeat after
  that is answered with a new hello, and its reply restores the session. A **bye** on unload ends
  it at once (degraded if it was cooperative).
- **States**: `independent`, `proposed`, `cooperative` and `degraded` per session. The
  *Coordination* sensor shows the session that most needs attention and lists them all.

**Regulable profile (TankWise).** Every cycle the coordinator works out the heater's loads
(`heater_ids`: the regulable loads whose regulator entities, or their devices, the participant
announced; empty outside `cooperative`). For them, the participant's `urgency` replaces the urgency
entity (`critical`: urgent, with the load's urgency priority, and with the kind `hot_water` first in
the walk: `LoadState.hot_water`) and `capacity_now` gives the engine `accepts` and `rated_w` (see
grid-feed loads); without `accepts_heat`, `max_w` 0 marks the load saturated at once. At the end of
every cycle it sends `solar_state`, `power_margin`, `solar_allocation` and `surplus_forecast`, as
before. The ownership of the regulator is still only defined.

The participant on the water heater can ask two things (`_on_heater_request`, answered at once with
`request_result`, then a cycle is run). They live in the coordinator (`allowance`, `opt_out`), are
never saved, and end with their session, on a hello, at their `until` and when SolarSplit cannot
carry them out (shadow, paused, the load not managed or unavailable: `_heater_reject`,
`_update_heater_requests`).

- **Grid allowance** (`LoadState.allowance_w`, only for the first of the heater's loads). The
  import the participant's plan allows is not a lack of surplus. The budget is not touched: it is
  the true sun, whatever part of the heater's power comes from the grid. The engine works out the
  authorized import (`LoadState.allowed`: the smallest of the allowance, the import and what the
  heater draws) and adds it as slack only to the stay-on check of the relay loads behind the heater
  in the walk (all of them when the heater is outside the walk), never to switch one on. The
  heater's limit is what the walk gives it plus the allowance, capped at its maximum; it is not
  saturated while the allowance lasts; and a grid-feed load is told the grid less that import
  (`VirtualGrid.allowed`). The house's power limit is checked at every grant, not every cycle
  (`_allowance_room`: the limit less what the rest of the house imports): the allowance is trimmed
  to the room, or rejected under `ALLOWANCE_MIN` (50 W). `solar_allocation` and the heater's solar
  energy of the day leave the authorized import out.
- **Solar opt-out** (`LoadState.opt_out`, for every load of the heater, and only without an
  allowance in force). `LoadState.refusing` is true for a managed, available load whose regulator
  is in its automatic mode: the engine then gives it its minimum limit, the reason `OPT_OUT`,
  marks it saturated and claims nothing for it. The check goes right after the manual mode and
  before the global condition, the season and the eligibility, so the participant's wish rules over
  conditions that would leave the load unlimited; in a cycle that walks nothing (paused by the
  mode, grid unknown) the limit is still closed.

**Switched profile (PoolWise, or any participant of a relay load).** `switched` maps each relay
load to its cooperative session.

- `load_need` replaces the objective's entities in `_objective` (`Objective.external`), and its
  `policy` `grid_allowed` makes `_fill` mark an urgent pending minimum as grid fill now
  (`Reason.GRID_FILL_URGENT`).
- Requests arrive between cycles (`_on_request`): they are accepted or rejected at once, answered
  with `request_result`, and a cycle is run. Run requests and holds live in `LoadRequests`, never
  saved: after a hello the participant sends them again. A safety stop lives in the load's memory
  (`stopped`), saved, until it is released or acknowledged.
- The engine gets three flags per relay load: `stop`, `run` and `hold`. A load with one of them in
  force is `directed`: its power is not surplus (it is out of the budget, like grid fill) and the
  walk skips it. `_directed` decides it ahead of the budget, also when the cycle is not active or
  the grid is unknown (not with the master switch off: `direct=False`), and `_direct_action`
  switches it ahead of everything else: a safety stop waits for nothing, a run only for the
  minimum off time. Runs and holds give way to the grid limit.
- At the start of every cycle `_update_requests` ends what is over, lost its session, is not
  managed any more or loses the arbitration (hot water at risk ends holds and every run but
  `frost`).
- At the end of every cycle `_publish_switched` sends `load_state` (who has the load), `load_plan`
  (the planned periods and the expected stop) and, once per stop, `stop_notice`.
- Among loads with the same priority, `LoadState.rank` puts the switched participant's load before
  or after the regulable participant's one (*Cooperative order*).

The engine and the planner do not know where an urgency or a request came from. Outside
`cooperative` a session hands out no data and takes no request, so every decision is the
independent one.
