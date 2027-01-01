<p align="center">
  <img src="images/banner.png" alt="SolarSplit" width="100%">
</p>

# SolarSplit

<!-- ha-marketplace:exclude-start -->
[![Validate](https://github.com/horizonteroot/ha-solarsplit/actions/workflows/validate.yml/badge.svg)](https://github.com/horizonteroot/ha-solarsplit/actions/workflows/validate.yml)
[![Home Assistant Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-03a9f4.svg)](https://www.home-assistant.io/integrations/marketplace/)
<!-- ha-marketplace:exclude-end -->

SolarSplit is a Home Assistant integration that shares your PV surplus among loads ordered by priority (pool pump, water heater, air conditioners, radiators…). One control loop replaces the usual pairs of on/off automations: every cycle it works out how much power is available, decides which loads should run, and makes at most one change, with hysteresis and minimum on/off times.

> **Status: early development.** A new installation starts in **shadow mode**: the control loop decides and publishes what it would do, without touching any load, until you turn shadow mode off. Hourly net balance and services of its own are not implemented yet. See the [changelog](CHANGELOG.md).

## How it works

Each cycle computes the available budget from smoothed readings:

```
budget = export − import + power of the managed loads that are on − safety margin
```

Power already used by managed loads is added back, because it can be reassigned. The grid readings and each load's consumption are sampled together every cycle and averaged over the same smoothing window, so the budget is the whole surplus smoothed: when a load changes its draw the grid moves the other way, and the two cancel out instead of making the budget jump. Loads are then walked in priority order: each one enters if it fits in what is left of the budget. The engine compares the desired and the real states and makes a single change: switch-offs first (lowest priority first), then switch-ons (highest priority first), always respecting the settle time and each load's minimum on and off times.

A load only switches on after the surplus has covered it for its switch-on delay, and only switches off after the deficit has lasted its switch-off delay. The smoothed budget lags behind a surplus that has just gone, so at the moment a load is about to be switched on the surplus of that instant must cover it too: the latest grid reading, plus what the managed loads draw now, less the safety margin and what the loads ahead take or reserve, must reach the load's power (without the switch-on margin). If it does not, the load is not switched on in that cycle and keeps its place, its reserve and the wait it has done (reason `on_delay`): it goes on in the next cycle if the surplus is back, and waits again only if the smoothed budget stops covering it. Grid fill, the requests of a participant and every switch-off do not look at it. Loads regulated elsewhere are never switched but their power counts; [regulable loads](#regulable-loads), such as a water heater behind a diverter, get a power limit instead. If someone else switches a load, SolarSplit stops controlling it until it returns to the state SolarSplit set. A load that something else switches **off** (a safety cut, a person, an automation) is `blocked` with reason `switched_off`: SolarSplit does not switch it back on, whatever *Respect manual changes* says, until it is on again, its **Manage** switch is turned off and on, or its day changes (see [Switched off externally](#switched-off-externally)). This is not detected in shadow mode, where every switch-off comes from your automations. A load that regulates itself from the grid power it reads over MQTT, such as an EV charger that follows the surplus, is told a virtual grid instead, so it only sees the surplus that is its own: see [Grid-feed loads](#grid-feed-loads).

A load can have a **daily objective**: a minimum of hours guaranteed before a deadline, completed from the grid in the cheapest hours when the expected surplus is not enough, and a maximum used only with surplus (see [Objectives and grid fill](#objectives-and-grid-fill)). An **urgency entity** can put a load first for a while: for example the water heater while TankWise says its plan is at risk.

### Start-up

Right after Home Assistant starts, or the integration is reloaded, some of the entities SolarSplit reads may have no state yet: a helper that is restored a moment later, the sensors of another integration that is still loading. Deciding with them would show a load as `blocked` with `condition_unknown` or `global_unknown`, and could raise a repair issue, for something that is not real.

So SolarSplit waits. From its start until **every input entity has a state**, and for **60 seconds at the most**, the mode is `starting` and every load shows the state and the reason `starting`. Meanwhile nothing is decided or switched, no load is marked as blocked, no repair issue is created, nothing is published to a grid-feed load and nothing is added to the [metrics](docs/metrics.md); the loads stay as they are. With every entity known at the first cycle (the usual case after a reload) there is no window at all.

The input entities are the conditions (the global condition, the season entity and the export-limited entity) and, for every load whose **Manage** switch is on: its own entity, its usage condition, its availability and urgency entities, its sensor of hours, its minimum, maximum and deadline entities and, for a regulable load, its mode and limit entities. The meters (grid, PV, power sensors), the prices and the solar forecast are not waited for: without them nothing is decided anyway.

When the window ends the next cycle decides as usual. An hour planned from the grid that has already begun starts in that first cycle. If an entity still has no state after the 60 seconds, the window ends all the same, a warning in the log names it (*Still without a state 60 s after the start, used as they are: …*) and it is treated as it always was: the load that needs it is `blocked` with its `…_unknown` reason until it has one.

### Without solar production

Without solar production surplus management does not apply (mode `no_solar`). Production comes from the *Solar production entity* (a binary sensor; unknown or unavailable counts as no production, so nothing is switched off by mistake) or, without it, from the PV power sensor: production above the *Solar production threshold* (100 W), none below it less 50 W. Without either, the rule does not apply.

The mode does not change on one odd reading. Production must be seen without a break for the *Delay to detect solar production* (120 s) before SolarSplit leaves `no_solar`, and its absence (PV below the threshold, entity off or unknown) for the *Delay to detect no solar production* (300 s) before it enters it. A PV sensor that reads 24 W for one cycle between two readings of 190 W, or an entity that blinks to unavailable, changes nothing: neither the mode nor the loads' reasons. At dawn and at dusk the mode changes once, a few minutes after the PV crosses the threshold; meanwhile the rules of the mode still in force apply, which is harmless with so little sun. The first reading after a start is taken as it is. With both delays at 0 the mode follows every reading, as before 0.8.0.

- Loads SolarSplit did not switch on are left as they are (reason `no_solar`): on-demand loads with a request, loads switched on by hand or by other automations. Their power is not reassigned.
- Loads SolarSplit switched on by surplus are switched off when the surplus is gone, as during the day (delays and minimum on time), so nothing stays on all night because of a decision of the integration.
- Nothing is switched on by surplus. A load in grid fill follows its plan, and goes off when its planned hour ends or its minimum is met.
- A relay load a [participant](#cooperative-mode) asked to run stays on until the request ends or is cancelled, whatever the budget, and is then switched off for that reason (`request_end`), not for `no_budget`. If the load stops being managed meanwhile (**Manage** off, changed by hand), it is left as it is.
- Regulable loads get their maximum back, if SolarSplit lowered it, and nothing else is written: the water heater is TankWise's at night.
- A [grid-feed load](#grid-feed-loads) is told the real grid, with nothing reserved: a charge scheduled at night is the charger's own business, and its power is not reassigned.
- When production returns, management resumes with the normal delays. A load someone switched on at night and still on is a request (on-demand loads) or manual (with *Respect manual changes*).
- In shadow mode SolarSplit cannot know who switched a load on: it assumes it switched on the loads that went on with solar production, not those switched on at night.

### Maintenance window

Firmware updates make devices restart or go unavailable for a few minutes, and their readings are not trustworthy meanwhile. While the *Maintenance entity* is on (for example `script.update_esphome_devices`, which is on while it runs) and for the *Margin after maintenance* (10 min) after it goes off, SolarSplit does not learn from the readings: neither the base load nor the surplus of each hour, nor a load's power from its circuit (a jump whose window touches the maintenance window is discarded), nor the saturation of regulable loads.

**During a maintenance window no load is switched on or off, whatever opened it and in any mode** (normal, without solar production, with an urgency or with the export limited). With the entity it holds from the first cycle that sees it on, without waiting for a device to fail, whatever the cause of the change: surplus, lack of it, grid fill, a daily objective, the season, the global condition, a participant's run request or its end. The one exception is a participant's safety stop, which protects the device itself. The loads stay as they are, the last decision is `none` with reason `maintenance`, and a load that would have changed shows `waiting` with that reason. The switch-on and switch-off delays in progress are reset, so they must be met again, from scratch, once the window ends. The hours of the window are not a failure of anything: nothing is learned from them, and a minimum that is still missing stays pending and is planned again afterwards. A regulable load is never switched, so its limit is still worked out and written. A [grid-feed load](#grid-feed-loads) is told the real grid, with nothing reserved, during any maintenance window.

With or without an entity, a device of a load (any device of the load's entities) that goes unavailable and comes back within 15 minutes, or restarts (its uptime sensor goes back, or its boot time forward), opens the same window, with the same margin after it comes back or restarts, and it holds every switch just the same: on 21 December a pump was switched off inside the window its own device had opened by restarting. A device that is unavailable for longer than 15 minutes is an outage, not maintenance: the window ends and the loop goes on without that load. A missing or frozen grid reading is unknown after the stale data timeout, as always. The binary sensor **Maintenance in progress** shows the window (`source`: `entity`, `unavailable` or `restart`; `until`; `devices`; `blocking`: true, since nothing is switched during any window); *Last decision* and the plan carry a `maintenance` attribute.

The hours a load's entity is unavailable are never counted as hours on.

When the global condition goes off, SolarSplit switches off the loads it switched on itself and that respect the condition (respecting their minimum on time); loads switched by hand and loads that ignore the condition are left alone. Turning the master switch off, instead, leaves every load as it is.

### Unknown data

Unavailable or unknown entities are unknown data, never 0 W:

- If a grid reading is missing or frozen, the cycle decides nothing: the budget is `unknown`, the last decision is `none` with reason `grid_unknown`, and every delay mark starts again. With a signed grid sensor, a reading not reported for the *stale data timeout* is frozen, whatever it reads. With separate export and import sensors, a sensor is frozen when it reads a non-zero value that has not been reported for the timeout, or when both are quiet at once: a side resting at 0 W may stay quiet, because meters only write the side that changes.
- With a *Backup grid sensor* (one signed sensor of another meter, with its own sign), SolarSplit reads it while the main reading is missing or frozen, and goes back to the main sensors as soon as they report again. The grid is unknown only when both fail. Two meters never agree to the watt, so after every change of sensor the smoothing starts again and nothing is switched on or off for one *smoothing window* (reason `source_change`); the switch-on and switch-off delays start again too. The diagnostic sensor **Grid source** shows `primary`, `backup` or `none`, and how many times the reading moved to the backup sensor today.
- While both meters give valid readings SolarSplit also compares them: the diagnostic sensor **Grid meter difference** is the 30-minute mean of the main meter less the backup one, in W with import positive (the main meter may be one signed sensor or the export and import pair, and both meters follow the same rule for frozen data). A reading that is missing is not 0 W: with less than 20 minutes of valid readings in the window the sensor is `unknown`. When the mean is above the *Grid meter difference notice* (150 W by default; 0 turns it off), either way, a notice appears in **Repairs** with both sensors and the difference; it goes away when the mean falls below 70 % of the threshold. SolarSplit cannot tell which of the two meters is wrong, so it only reports: the meter in use does not change and no reading is corrected.
- An unknown export-limited entity pauses the loop (`mode_unknown`).
- An unknown global condition or usage condition leaves the loads that depend on it as they are (`global_unknown`, `condition_unknown`): no switch-off, and their power is not reassigned.
- A load regulated externally whose power sensor or regulation entity cannot be read is `unavailable` and left as it is.
- While the grid is unknown nothing is published to a [grid-feed load](#grid-feed-loads): a made-up value would be worse than none, and the device's own watchdog takes over. A grid-feed load whose power sensor cannot be read is `unavailable` and is told the real grid.

The loop's memory (what it switched, the time of each load's last change, the delay marks, the hours on today, the blocks and what it has learned) is saved, so a reload or a restart of Home Assistant does not turn its loads into manual ones. It is written at once when something that matters changes (a load switches on or off, a block, a request, an objective, **Manage**, the master switch, the day change), every 5 minutes while anything else changed, on unload and when Home Assistant stops; a restart without a clean stop loses 5 minutes of counters at the most. A load changed while Home Assistant was stopped is detected as manual. Delay marks older than two minutes are dropped on restart.

All SolarSplit entities get the label **Surplus management**, created if it does not exist. SolarSplit remembers the label by its ID, so you can rename it. An installation updated from 0.5.0 or earlier keeps the label it already had ("Gestión de excedentes"), and no new one is created.

### Shadow mode

Shadow mode is **on by default**. The loop runs every cycle and updates all its entities, but never calls a service on a load. Compare its decisions with your current automations for a while, then turn shadow mode off in the integration's settings. Turning a load's **Manage** switch off, or the master switch off, hands the load back to your automations at any time. Nothing is published to a [grid-feed load](#grid-feed-loads) either: keep whatever publishes its grid today until you leave shadow mode.

### Objectives and grid fill

A relay load (such as the pool pump) can have a minimum of hours per day, to be met before a deadline. The day of the objective starts at its *day start* (00:00 by default; 17:00 with a deadline of 09:00 counts from the evening to the next morning, to use the night's prices). Hours count from that start, by SolarSplit's own count or an hours sensor.

- **Expected surplus.** With *Solar forecast entries* (for example two Forecast.Solar entries, one per string), the forecast of the entries is summed, read through Home Assistant's energy platform (the same forecast the Energy dashboard shows). Every value is taken as the production of the hour that starts at its time: the value at 09:00 is what is produced from 09:00 to 10:00, and a first value at 08:05 (sunrise) belongs to the hour from 08:00. Forecast.Solar is the exception SolarSplit adapts to by itself: up to Home Assistant 2026.10 it gave the end of each hour (its value at 09:00 was what is produced from 08:00 to 09:00) and SolarSplit moves it one hour back there; from Home Assistant 2026.11 on it gives the start, like the others, and it is read as it comes. The expected surplus of an hour is the forecast less the house's **base load** at that hour: its consumption without any SolarSplit load, learned per hour as the median of the last 7 days from the PV power sensor and the grid readings (PV + import − export − the power of the loads). Before an hour has history, the fixed *Base load* (400 W) is used. An hour of a forecast day that the forecast does not list (the night) produces nothing. With *Correct the forecast hour by hour* (on by default) the forecast of each hour of the day is first multiplied by a factor learned from the real production: SolarSplit keeps, for 14 days, the Wh produced in each hour against the Wh the original forecast gave it, in the hours it could learn from (the export free, no maintenance, a valid reading of the PV power sensor, and at least 90 % of the hour measured). The time without solar production counts as measured too, as long as the forecast gives sun to that hour: producing little or nothing then is exactly the error to learn, and leaving it out dropped the hour of dawn every day. A missing reading is not 0 W and does not count, and an hour the forecast gives nothing to (the night) is not kept. The factor of an hour is the median of production ÷ forecast over its days, between 0 and 1.5, without the days with less than 50 Wh of forecast. It is used only once the hour has 4 valid days and only if it proves itself: each day is corrected with the factor of the other days, and the correction stays off unless that leaves a smaller total error than the original forecast. So an hour in the shade every morning (1842 Wh forecast, 243 Wh produced) ends near 0.13, and an afternoon that runs above the forecast one day and below it the next is left alone. The factors change only when an hour closes, so the plan is not made again within the hour. Only the plan and the surplus forecast use the corrected forecast: the possible production, the forecast factor and the estimated curtailment of [export control](#export-control) keep the original one. The diagnostics show, per hour, the valid days, the factor, whether it is applied and the error with and without it. Without forecast entries, or for a day the forecast does not cover, SolarSplit uses the surplus it has seen at that hour (the median of the hourly means of the last 7 days); without that either, no surplus. History is kept across restarts. An hour whose expected surplus covers the load is a sunny hour. The plan says which source it used (`surplus_source`: `forecast`, `learned` or `none`; also `source` on every planned hour). The forecast takes a few minutes to be available after Home Assistant starts: with forecast entries set, until it arrives (read every cycle meanwhile, and the plan made again as soon as it does), or for 15 minutes at most, the plan is published as `provisional` and no grid fill runs, so the plan does not switch on hours the sun will cover.
- **Cost of an hour.** Only for the published cost: the sell price for the part covered by the expected surplus (what that energy would have earned exported) and the buy price for the rest. It does not rank the sunny hours: using the sun always means less grid. Prices come from the attributes `price_00h`…`price_23h` of the buy and sell price sensors (the ESIOS PVPC and injection sensors); tomorrow's from `price_next_day_00h`… when published, otherwise the same hour of today is the estimate.
- **Plan.** Every hour, and whenever the prices or the solar forecast change, SolarSplit plans for each load whose minimum is missing: pending = minimum − done. Sunny hours come first, in time order, whatever their sell price: the load takes the surplus of any hour while its minimum is missing (see *Priority until the minimum*), so the first sunny hours are the ones it will really use. The hours that need the grid come next: those of the load's *preferred window* first (for example 10:00–17:00 for the pool pump, to make use of partial sun and the low midday prices), then by the cost of their grid part (the buy price for what the expected surplus does not cover). The plan only decides the hours of grid fill. In a chosen hour without enough expected surplus the load is switched on from the grid (reason `grid_fill`), with no switch-on delay but respecting its minimum off time; it stops as soon as the minimum is met. Without prices, sunny hours first and then the last hours before the deadline (reason `grid_fill_no_price`).
- **Contracted power.** Loads in grid fill never take the import over the contracted power less the grid fill margin: in the plan (if they do not fit together, the next cheapest hours are used) and live (a load is not switched on, or is switched off at once, with reason `grid_limit`). With the contracted power unknown (0), only one load fills from the grid in each hour.
- **Grid fill power is not surplus.** A load in grid fill is not counted in the budget, so the loads behind it cannot reassign its power.
- **Priority until the minimum.** While the minimum is missing before the deadline, the load uses this priority in any hour with surplus for it, planned or not; once the minimum is met, its normal one. With the pool pump at priority 1 until its minimum and 3 after it, and the water heater at 2: until the minimum the pump takes 530 W of the surplus and the heater the rest (the whole surplus when it does not reach the pump's), then the heater goes first until it is saturated and the pump uses what is left. The *State* sensor shows the `effective_priority`.
- **Maximum.** Once the hours reach the maximum, the load is not used until the next objective day (reason `target_reached`).
- In shadow mode the plan is published (hours, kWh and estimated cost) and nothing is switched.

The water heater is not planned by SolarSplit: TankWise plans it and heats from the grid by putting the diverter in Manual mode. A minimum is only for relay loads.

### Priority order

Every cycle the loads are walked in order, and each one takes its share of the budget before the next. A load's place in the walk is its **effective priority** (1 is first), which is the first of these that applies:

1. Its **urgency priority**, while its urgency entity is on (see [Urgency](#urgency)). It wins over everything else, even over another load that has not met its minimum.
2. Its **priority until the minimum**, while its minimum is missing and its deadline has not passed (see [Objectives and grid fill](#objectives-and-grid-fill)), if one is set.
3. Its normal **priority**.

When two loads have the same effective priority, the tie is broken in this order:

1. An on-demand load with *Before urgent loads while requested* whose request is active: somebody switched it on and wants it now.
2. **The urgent load.** A load that is urgent goes ahead of one that merely has the same number.
3. The lower normal priority.

For example, with a pool pump (priority 3, priority until the minimum 1), a water heater (priority 2, urgency priority 1) and an EV charger (priority 4):

| Situation | Order |
| --- | --- |
| The pump has not met its minimum | pump (1), heater (2), charger (4) |
| The pump's minimum is met | heater (2), pump (3), charger (4) |
| The heater is urgent and the pump has not met its minimum | heater (1, urgent: wins the tie), pump (1), charger (4) |
| The heater is urgent and the pump's minimum is met | heater (1), pump (3), charger (4) |

The State sensor of every load shows its `effective_priority`.

### Urgency

A load can have an **urgency entity** (a binary sensor) and an urgency priority. While the entity is on, the load uses the urgency priority instead of its normal one or the one until the minimum, even if another load has not met its minimum yet; on a tie, the urgent load goes first. With `binary_sensor.tankwise_plan_at_risk` on the water heater, the sun goes to hot water first when TankWise will not make it. An unknown urgency entity is not urgency.

### Reserved surplus

The *Reserved surplus* sensor tells TankWise how much of the solar forecast the water heater will not get, because loads ahead of it in the priority walk will take it. The water heater is the first regulable load in the priority walk (the reference load). A load whose minimum is missing is ahead of it while its priority until the minimum is before the heater's priority, or the heater's urgency priority while it is urgent. Only the hours its plan covers with the expected surplus count; grid fill takes no surplus. Without a regulable load, every plan counts.

- State: W reserved in the current hour.
- `hours`: `{"2026-12-03T12:00:00+01:00": 530.0, ...}`. Keys are local hour starts in ISO 8601 with their UTC offset; values are the mean W reserved over what is left of that hour. Today's and tomorrow's hours, as far as the plans go. An hour that is not listed reserves 0 W.
- `loads`: `{"2026-12-03T12:00:00+01:00": ["Pool"], ...}`, the loads that reserve in each hour.
- `reference_load`: name of the reference load (the water heater); `null` without one.
- `reference_urgent`: `true` while the reference load is urgent: nothing is ahead of it, so nothing is reserved.
- `hours_if_not_urgent`: like `hours`, as if the reference load were not urgent (the same as `hours` when it is not). TankWise plans with it: it raises the urgency when the sun left by the reserve is not enough, and the urgency must not make the reason for it disappear.

The sensor is recalculated every cycle from the current plans: when a plan changes, when a minimum is met and when the urgency changes. With the pool pump at priority 1 until its 3 h minimum and sun forecast from 10:00, `hours` lists 530 W at 10:00, 11:00 and 12:00, and 0 W once the minimum is met or while the water heater is urgent.

### Cooperative mode

SolarSplit works on its own. Another integration that manages one of its loads can coordinate with it through the **SolarSplit coordination protocol** ([docs/coordination-protocol.md](docs/coordination-protocol.md)): SolarSplit is the coordinator, and each of those integrations is a participant that only talks to SolarSplit. Today **TankWise** (the water heater) and **PoolWise** (the filtration pump) are participants; any other integration can be one by following the checklist of that document.

- Cooperative mode is **off by default** (*Configure → Cooperative mode*; one option covers every participant). When a participant is found on one of the loads, a repair notice says it can be enabled; SolarSplit never enables it by itself. It must be enabled in both integrations.
- A participant is found by itself: its config entry is loaded, and it manages the device of a load (it shares an entity with the load, or entities of the same device).
- They talk through `energy_coordination` events on the Home Assistant bus: a hello with the protocol version, and a heartbeat every 60 s. There is **one session per participant**: without a heartbeat for 5 minutes that session is `degraded` and SolarSplit goes on alone for that load; when the participant comes back (a reload, a restart) they greet each other again and the session is restored without any action. What happens to one session changes nothing in the others.
- No version of the protocol in common: each one works on its own and a repair issue asks to update them.
- The **Coordination** diagnostic sensor shows the state and, in `data_received`, when each message last arrived. With several participants it shows the session that most needs attention (`degraded`, then `proposed`, then `cooperative`, then `independent`), and its `participants` attribute lists every session.
- Outside a cooperative session (the participant not installed, cooperative mode off on a side, or `degraded`) none of this is used: every load works from its entities, as described in the rest of this document.

#### With TankWise (the water heater, profile `regulable`)

TankWise manages the same water heater when it shares an entity of the regulator with a regulable load (such as its mode select), or entities of the same regulator device.

- The two exchange data messages: SolarSplit sends the solar state, the power margin, the sun allocated to the water heater and the expected and reserved surplus per hour (TankWise plans with this reserve instead of reading the *Reserved surplus* sensor); TankWise sends the heater's need, its capacity now, its urgency, the value of the sun per hour and its planned grid heating.
- SolarSplit then takes the water heater's urgency from TankWise, and when TankWise says the tank takes no heat (thermostat open, tank full) the loads behind the heater get the surplus at once, without waiting the saturation time; when it says the tank takes heat again, the heater gets its place back even if a [grid-feed load](#grid-feed-loads) behind it is using the whole surplus (TankWise 0.20.1 or later; with an older one, only a full tank is known). SolarSplit still writes the heater's limit, as in independent mode.
- Hot water at risk (TankWise's `critical` urgency) always goes first in the priority walk, whatever the priorities of the other loads.
- **Grid allowance** (TankWise 0.30.0 or later). A grid heating TankWise plans in hours with sun runs with the diverter in automatic and takes from the grid only what the sun does not give. TankWise tells SolarSplit how many watts of import it allows and until when (`grid_allowance`, renewed every minute). While it is in force:
  - that import is not a lack of surplus: the relay loads behind the heater are not switched off because of it (what is authorized is the smallest of the watts accepted, the import measured and what the heater draws). No load is switched on with it;
  - the power the heater leaves free is not handed out to other loads, and a [grid-feed load](#grid-feed-loads) is told the grid without the authorized import;
  - the heater's limit is raised to what SolarSplit assigns it plus the allowance, never over its maximum, and goes back to normal when the allowance ends;
  - the house's power limit (contracted power less the grid margin) is respected: with room for less than asked the allowance is accepted for that much, and with room for less than 50 W it is rejected. TankWise then uses what was accepted, or heats in manual mode at full power as it does alone.
  - It ends when TankWise releases it (the heating is over), at its `until`, or when the session is lost or leaves cooperative. It is rejected in shadow mode, with the master switch off, and with the heater's **Manage** off or its entities unavailable.
- **Solar opt-out** (TankWise 0.30.0 or later). When TankWise wants no sun in the tank (the home is empty and its option *Heat with the sun with the home empty* is off) it says so (`solar_opt_out`). While it is active the heater is saturated at once, nothing is reserved for it, its limit goes to its minimum, and the surplus goes to the next loads or to the grid; its reason is `opt_out` (*The water heater's manager wants no sun for now*). It rules over the heater's own conditions: with the global condition off the heater is still closed (see below). It never holds a heating from the grid back: TankWise withdraws it before a boost or any other grid heating, and SolarSplit does not apply it while the diverter is in manual mode or a grid allowance is in force. It ends when TankWise withdraws it, or when the session is lost or leaves cooperative; the limit is then managed as usual.
- **The heater and the global condition.** The global condition is a condition of each load, not of the session: with it off, a heater that respects it is not limited any more (SolarSplit gives its maximum back, counts none of its power as assigned surplus and reserves nothing for it), so the diverter takes whatever surplus it finds on its own. That is what happened with the house empty before the opt-out existed, and it still does with an older TankWise or with *Heat with the sun with the home empty* on. With the opt-out active, the limit is closed instead.

#### With PoolWise, or any participant of a relay load (profile `switched`)

The participant manages a relay load when it announces the entity SolarSplit switches (the switch of the pump), or an entity of the same device. In a cooperative session **SolarSplit is the only one that switches the relay**: the participant asks, and never touches the relay nor the **Manage** switch of the load.

- **The day's need** (`load_need`) replaces the entities of the load's [daily objective](#daily-objective): guaranteed hours, maximum hours, deadline and hours done; the participant's urgency replaces the urgency entity. The *Day start* stays the one of the load. Keep the entities configured: they are used again whenever the session is not cooperative.
- **Energy policy.** With the policy `cheapest` (the default) the hours missing are bought in the cheapest hours before the deadline, as always. With `grid_allowed`, while the participant's urgency is `critical` and guaranteed hours are missing, the load also runs from the grid now (reason `grid_fill_urgent`), within the contracted power.
- **Run requests.** The participant can ask for the load to run now for a time (a boost, a dose, a reading, a shock, frost protection). SolarSplit switches it on whatever the surplus, the price, the daily maximum, the season and the conditions of the load (reason `run_request`), counts the time in its hours on, and switches it off when the request ends or is cancelled, unless the plan or the surplus wants it on. Without solar production nothing but the end of the request stops it: the budget, which is negative all night, is never a reason, and the switch-off comes right when the request ends, with the reason `request_end`. The minimum on and off times of the load still apply. It is neither a manual change nor an external switch-off: the load is never left `blocked`.
- **Holds.** The participant can ask that the load is not switched off for a while (a dose and its mixing time). A hold never switches the load on, and it lasts at most the *Longest hold* of the load (60 min by default): a longer one is trimmed.
- **Stop notice.** *Stop notice* minutes (5 by default) before a stop SolarSplit can foresee (the end of a planned period, of a request, or the daily maximum), and as soon as a switch-off delay starts when the surplus goes, the participant is told, unless a hold covers that time.
- **Safety stop.** The participant can ask SolarSplit to stop the load at once (a pump running dry): no minimum on time and no delay are waited for, and nothing switches the load on again (no surplus, no grid hours, no request, no hold) until the participant releases the stop or you press **Acknowledge safety stop** on the load's device. A repair notice says so meanwhile. It is kept across restarts.
- **When SolarSplit does not switch the load** (shadow mode, the master switch off, **Manage** off, the load unavailable, manual or blocked by an external switch-off) it says so, rejects the requests with that reason, and the participant works as it does alone until SolarSplit has the load again.
- The load's *State* sensor has the attributes `safety_stop` (the reason of the stop in force), `run_until` and `hold_until`.

#### When they meet: the arbitration

1. A **safety stop** goes over everything. Then **frost runs** (a run request with the reason `frost`): they run whenever the load is managed, whatever the price and the surplus, and only give way to the contracted power.
2. **Hot water at risk** goes first. While it lasts, the other participants' holds are broken and their run requests (other than frost) are rejected or ended, with the reason `water_heater_priority`: their loads go back to their place in the walk, behind the heater.
3. Any other `critical` urgency gives its load its *Urgency priority*.
4. The normal priorities. When a participant's relay load and another participant's regulable load have the **same** priority, *Cooperative order* says which goes first: the relay load by default (the pump before the heater), or the regulable one.

Every run started for a request, and every load a hold keeps on, respects the contracted power less the grid margin: over it the request is rejected, or the load is switched off, with the reason `grid_limit`.

### Metrics

SolarSplit measures how well each day went, without changing any decision:

- **Solar used**, **Avoidable spill** and **Grid with sun** (kWh today): the solar energy the managed loads took, the energy exported that one of them could have taken (it waited for a delay, a minimum off time or the load before it), and the grid they drew while the sun was out. The export a load `blocked` by an external switch-off could have taken is avoidable too (its part is also kept in `spill_while_blocked`): a day lost to a block is a bad day. Export with every load full, manual, not managed, not eligible or out of season is not avoidable. *Avoidable spill* and *Grid with sun* also say why, in their `causes` attribute: the kWh of each cause (a switch-on delay, a minimum on time, grid fill, a load that regulates itself lagging behind the surplus…), which add up to the total.
- **Solar use** (%): solar used ÷ (solar used + avoidable spill).
- **Objectives met** (%): minimum hours done, requests of on-demand loads kept, and time out of urgency, as the mean of the loads that have an objective today. A blocked load counts with what it has done; a load that is not managed, in manual mode or out of season does not. A grid-feed load with an urgency entity (an EV charger) only counts for the time it is available for surplus: with no car plugged in all day it has no objective (`not_available`).
- **Day score** (%): both together, 60/40 by default. Both are `unknown` until the day's first solar production, and a day without any is not kept in the 7-day averages.
- **Savings today**, with a buy price sensor.

Each one keeps its 7-day average, and the day is also kept as a 5-minute line (production, export, import, the power of every load) that the [Lovelace card](#lovelace-card) reads with the `solarsplit/day` websocket command. The formulas, what counts as avoidable and why, the command and a real day worked out are in [docs/metrics.md](docs/metrics.md).

### Export control

When the sell price falls to nothing at midday, the usual answer is zero injection: the inverter stops exporting, the meter reads 0 W, and a surplus manager no longer sees the sun there is. SolarSplit can deal with it in two ways, chosen in **Configure → Export control**:

- **Follow**: something else limits the export (an entity is on meanwhile). SolarSplit never touches the inverter; it estimates what is being held back (the solar forecast, corrected with what the panels really give, less the PV power) and offers it to the loads, checking after each switch-on that the grid does not import, and waiting longer every time it does.
- **Manage**: SolarSplit limits the export itself, with a switch, two scripts, an export limit in W or a production limit in % (regulated in a closed loop). It limits only while the sell price is below a threshold **and** what is exported is real leftover that no managed load can take: loads are filled first. While limited it offers the loads the power it estimates the inverter is holding back (*Use curtailed power as budget*, on by default), so a load that is waiting takes that sun before it is curtailed, and it releases the export for a short window now and then, measures the real surplus and shares it.

With the mode **off** (the default) nothing changes: an export-limited entity, if set, only pauses the loop, as before. A limit SolarSplit set is always released when the integration is unloaded, Home Assistant stops (before the stop, while automations and scripts still run), the grid or the price is unknown, there is no solar production or the actuator fails. With an optional **confirmation entity** that reads the real state of the inverter's limiter, a release is followed until the inverter shows it and ordered again while it does not; without one, a repair issue reports an inverter that looks limited. No inverter brand is in the code: [docs/export-control.md](docs/export-control.md) explains the modes, the actuators, the safety rules and the metrics, with recipes for Fronius (tested), SolarEdge, GoodWe, Sigenergy, Solax, Huawei and OpenDTU/Hoymiles.

Planned: hourly net balance mode and `force_on` / `force_off` / `recalculate` services.

## Entities

The **SolarSplit** device:

| Entity | Description |
| --- | --- |
| Surplus management (switch) | Master switch. Off: the loop leaves every load as it is. |
| Available budget (sensor, W) | Budget of the last cycle. Attributes `grid_import` and `grid_export`: the smoothed grid reading it comes from, in W (none while it is missing or frozen). |
| Assigned power (sensor, W) | Power of the managed loads that are on, in whole watts. A load that is off adds nothing, whatever its meter reads at rest, and a change of less than 5 W is not published (going back to 0 W always is). |
| Reserved surplus (sensor, W) | Surplus the loads ahead of the water heater count on in the current hour, from their plans. Attributes `hours`, `loads`, `reference_load`, `reference_urgent` and `hours_if_not_urgent`. See [Reserved surplus](#reserved-surplus). |
| Mode (sensor) | `normal`, `zero_injection` (the inverter's export is limited), `paused`, `no_solar` (no solar production) or `starting` (see [Start-up](#start-up)). |
| Export (select) | [Export control](#export-control) in manage mode: `auto`, `limited` or `free`. |
| Export limited (binary sensor) | With export control: on while the inverter's export is limited. Attributes `reason`, `phase` (`free`, `limited`, `measuring`, `releasing`), `would_limit` (shadow mode), `limit_percent`, `confirmation`, `release_pending_since`, `release_attempts` and `limit_suspected`. |
| Export limit reason (sensor) | With export control: `price`, `manual`, `follow`, `releasing` or `none`. |
| Estimated curtailment (sensor, W) | With export control: what the inverter is holding back now. Attributes `possible`, `forecast_factor`, `offered` and `retry_at`. |
| Curtailed energy today (sensor, kWh) | With export control: solar energy the inverter held back today (estimated), with `average_7d`. |
| Last decision (sensor) | `none`, `turn_on` or `turn_off`; attributes `load`, `reason`, `budget`, `shadow` (true if it was only simulated) and `maintenance`. The state goes back to `none` in the next cycle; `last_action`, `last_load`, `last_reason`, `last_time` and `last_shadow` keep the last switch-on or switch-off. |
| Maintenance in progress (binary sensor) | On during a [maintenance window](#maintenance-window); attributes `source`, `until`, `devices` and `blocking` (always true: no load is switched meanwhile). |
| Grid source (diagnostic sensor) | Where the grid reading comes from: `primary` (the main sensors), `backup` (the backup grid sensor) or `none` (grid unknown); attribute `backup_switches_today`. |
| Grid meter difference (diagnostic sensor, W) | Only with a backup grid sensor: the 30-minute mean of the main meter less the backup one, import positive; `unknown` without 20 minutes of valid readings of both. See [Unknown data](#unknown-data). |
| Solar used today (sensor, kWh) | Solar energy the managed loads took today; attributes `production` and `loads` (per load: `solar_kwh` and its `objective`). See [Metrics](#metrics). |
| Avoidable spill today (sensor, kWh) | Energy exported today that a managed load could have taken, blocked loads included; attributes `spill_total`, `spill_while_blocked` (the part of it due to a blocked load) and `causes` (kWh by cause: `on_delay`, `min_off_time`, `settling`, `waiting_higher`, `no_budget`, `source_change`, `regulation`, `blocked`, `other`). |
| Grid with sun today (sensor, kWh) | Grid energy the managed loads took today while there was solar production; attribute `causes` (kWh by cause: `grid_fill`, `request`, `grid_allowance`, `min_on_time`, `off_delay`, `regulation`, `other`). |
| Solar use (sensor, %) | Solar used ÷ (solar used + avoidable spill); `unknown` on a day without surplus. Attribute `average_7d`. |
| Objectives met (sensor, %) | Mean of the loads with an objective today; `unknown` when none has one and before the day's first solar production (hours already done count from before). Attributes `average_7d` and `loads`. |
| Day score (sensor, %) | Weighted mean of *Solar use* and *Objectives met*; `unknown` until the day's first solar production. Attributes `average_7d`, `use_weight`, `objectives_weight` and `history` (the last 7 days). |
| Savings today (sensor, currency) | Only with a buy price sensor: what the solar energy used saved, at the buy price less the sell price of each moment. |
| Coordination (diagnostic sensor) | `independent`, `proposed`, `cooperative` or `degraded`; attributes `agreed_version`, `last_heartbeat`, `last_message`, `peer`, `peer_cooperative`, `cooperative_enabled`, `data_received`, and the water heater's requests in force: `grid_allowance` (`id`, `asked_w`, `watts`, `until`) and `solar_opt_out` (`reason`, `until`). See [Cooperative mode with TankWise](#cooperative-mode). |

One device per load:

| Entity | Description |
| --- | --- |
| Manage (switch) | Include or exclude the load without deleting it. |
| State (sensor) | `on`, `off` (also when there is not enough surplus), `waiting` (a change is wanted and a delay or minimum time holds it), `blocked` (off and not allowed to start even with surplus: switched off by something else, usage or global condition off or unknown, maximum reached, out of season, no request), `manual`, `unmanaged`, `unavailable` or `starting` (SolarSplit has just started and decides nothing yet: see [Start-up](#start-up)); attributes `power`, `effective_priority`, for a relay load `blocked_since` and `blocked_until` (see [Switched off externally](#switched-off-externally)) and, for a regulable load, `limit` and `saturated`. A [grid-feed load](#grid-feed-loads) is `on` while it draws power, and has the attributes `grid`, `reserve_ahead`, `reserve_loads`, `virtual_grid`, `publishing`, `min_start_power`, `available` and `saturated`. |
| Reason (sensor) | Why, for example `no_budget`, `on_delay`, `min_on_time` or `not_eligible`. |
| Priority (number) | Applied on the fly, without reloading; also stored in the load's settings. |
| Time on today (sensor, h) | Hours the load has been on today, counted by SolarSplit from the load's state (whoever switched it). Resets at local midnight and survives restarts. |
| Request active (binary sensor) | On-demand loads only: on while a request is active. |
| Learned power (sensor, W) | Loads with a circuit sensor only: mean of the valid measurements of its circuit's jumps; attributes `measurements`, `last_measurement` and `in_use`. |
| Pending hours (sensor, h) | Loads with a minimum only: hours missing to the minimum in the objective's day; attributes `done`, `minimum`, `maximum` and `day_start`. |
| Deadline (sensor, timestamp) | Loads with a minimum only: when the minimum must be met. |
| Estimated cost (sensor, currency) | Loads with a minimum only: cost of the plan (surplus hours at the sell price, grid hours at the effective price); attribute `plan` with every planned hour (`start`, `hours`, `kwh`, `grid`, `buy`, `sell`, `price`, `cost`, `estimated`, `source`), plus `grid_hours`, `grid_kwh`, `short_hours` (hours that fit nowhere before the deadline), `priced`, `surplus_source` (`forecast`, `learned` or `none`) and `provisional` (made without the forecast after a start: no grid fill yet). |

Diagnostics (on the integration's menu) include the settings, every load and the last cycle.

How the loop, the priorities, the plan and the reserved surplus work: [docs/design.md](docs/design.md). The contract with the integrations that coordinate with SolarSplit (TankWise, PoolWise): [docs/coordination-protocol.md](docs/coordination-protocol.md). What the metrics measure: [docs/metrics.md](docs/metrics.md).

## Lovelace card

![SolarSplit card, river preset: the curve of the day's surplus filled with what every load took, a ring per load, the split now and three figures](images/card/card-river.png)

`custom:solarsplit-card` shows how well the surplus is being used: the day score, what every load takes now, the objectives of the day and the day's surplus as a curve. It comes with the integration, which serves it and adds it to the dashboard resources by itself: pick **SolarSplit** in the card picker, or write

```yaml
type: custom:solarsplit-card
```

A card is a list of sections (header, hero, surplus now, loads, figures, timeline, footer), each in one of several styles. Three presets put them together, and everything is set from the visual editor: drag the sections to reorder them, hide them, and pick the style of each.

| Rings (default) | Cockpit | River |
| --- | --- | --- |
| ![Rings preset: three rings around the day score, the split now as a bar, a row per load with its objective, three figures and a sentence](images/card/card-rings.png) | ![Cockpit preset: a gauge of the day score, four tiles, the loads by priority, the strip of the day and the last decision](images/card/card-cockpit.png) | ![River preset: the curve of the day's surplus, a ring per load, the split now as a flow and three figures](images/card/card-river.png) |

| Home Assistant theme, light | Phone |
| --- | --- |
| ![River preset with the light theme of Home Assistant](images/card/card-river-light.png) | ![Cockpit preset on a phone 360 px wide, with the tiles in one column](images/card/card-cockpit-mobile.png) |

- Dark glass look or the colours of the Home Assistant theme; English and Spanish; today or the 7-day mean.
- The curve and the strip of the day have a tooltip (time, production, grid and every load), also with the keyboard. Tapping a load opens its state sensor; tapping the hero opens the day score.
- With [export control](#export-control): an **Export limited** chip with the reason, the limited stretches shaded in the curve and the strip with the estimated curtailment, and a `curtailed` figure.
- Unknown is never drawn as 0, a section with nothing to show is left out, and the card works on old wall tablets (Chromium 80 or later).

Every option, section, style and rule, the editor and a full YAML example are in [docs/card.md](docs/card.md).

## Installation

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=horizonteroot&repository=ha-solarsplit&category=integration)

Or by hand:

1. Open **Settings → Marketplace** and search for **SolarSplit**.
2. If it is not in the list, choose **Add from link** and paste `https://github.com/horizonteroot/ha-solarsplit`. Home Assistant asks you to connect a GitHub account to add a repository this way.
3. Open **SolarSplit** and click **Install**. The first installation needs no restart.

On Home Assistant 2025.6 to 2026.10 there is no Marketplace: search for **SolarSplit** in [HACS](https://hacs.xyz), download it and restart Home Assistant. If it is not in the list, add `https://github.com/horizonteroot/ha-solarsplit` as a custom repository of type *Integration* first.

Then set it up:
<!-- ha-marketplace:exclude-end -->

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=solarsplit)

The button opens **Settings → Devices & services → Add integration → SolarSplit**. [Try it in shadow mode](#try-it-in-shadow-mode) goes through the form field by field.

The Marketplace installs the latest release. Every new release appears in **Settings → Updates**, and an update needs a restart of Home Assistant (a repair offers it). The loop's memory survives restarts.

## Try it in shadow mode

Install SolarSplit first: see [Installation](#installation). In shadow mode SolarSplit never calls a service on a load, so your current automations keep doing the real work while you compare.

The UI follows Home Assistant's language; Spanish labels are given in brackets.

### 1. Create the integration

1. **Settings → Devices & services → Add integration**, search for **SolarSplit**.
2. Fill in:
   - **Grid export sensor**: power exported to the grid, in W (for example `sensor.grid_export_power`).
   - **Grid import sensor**: power imported from the grid, in W, from the same meter.
   - Or, instead of those two, a **Signed grid power sensor** with its **Sign** (export negative or positive). Use one mode or the other, not both.
   - **Global condition**: `input_boolean.house_occupied`.
   - **PV power sensor**: optional. [Export control](#export-control) is set later, in **Configure**; it is off by default.
   - Keep the loop defaults (5 s cycle, 100 W safety margin, 30 s smoothing and settle time, 100 W switch-on margin, 150 W import tolerance, 20 s stale data timeout).
   - **Shadow mode**: **leave it ticked**.
3. Submit. A **SolarSplit** service device appears with the master switch and the loop sensors.

### 2. Add each load

On **Settings → Devices & services → SolarSplit**, click **Add load** once per device. An entity can belong to one load only, so a group of devices switched together needs one entity (a group or a template switch) or one load each.

| Field | What to enter |
| --- | --- |
| **Name** | As you want to see it, e.g. *Pool pump*. |
| **Load type** | *Relay* for everything SolarSplit switches; *Regulable* for the water heater behind the diverter (see below). |
| **Entity** | The `switch`, `input_boolean` or `climate` entity that turns it on and off. |
| **Nominal power** | What it really draws when on, in W. |
| **Power sensor** | Its power meter, if it has one: used instead of the nominal power. |
| **Priority** | 1 is served first. |
| **Do not skip** | Tick on loads that may only start when every eligible load before them is on (today's rule for the air conditioners). |
| **Switch-on / switch-off delay** | The delays your automations use today (`for:` of their triggers). |
| **Minimum on / off time** | Protection for compressors and pumps; keep at least 5 min for air conditioners and the pool pump. |
| **Respect the global condition** | Untick for loads that must keep running with the house empty, such as the pool pump. |
| **Usage condition entity / state** | E.g. `input_boolean.cooling_allowed` / `on` for the air conditioners. |
| **Respect manual changes** | Leave ticked. |
| **Climate mode when on** | Only for `climate` entities (usually `cool`). |
| **Regulated externally when** | Usually empty. For a relay load that something else regulates at times, the entity that is on meanwhile; a water heater behind a diverter is better added as a regulable load (see below). |
| **Daily objective** | For the pool pump: a *Minimum hours entity* with today's hours, a deadline (for example 20:00), a preferred window 10:00–17:00 and a *Priority until the minimum*. The hours per season live in `input_number.pool_hours_winter` and `input_number.pool_hours_summer`, chosen by `input_select.pool_season`: give SolarSplit one entity, such as a template sensor helper that picks the right one. Set the buy and sell price sensors and the contracted power in the integration's settings. |

#### A water heater behind a diverter

A diverter (for example a PWM diverter running ESPHome) regulates the heater itself, aiming at a grid target (for example `number.diverter_grid_target` at −50 W: it keeps about 50 W of export). SolarSplit does not switch it; it writes the diverter's maximum power only when a load ahead of it that also regulates itself (a variable load such as an EV charger, or another regulable load) must keep its share. A relay load ahead, such as a pool pump, does not limit it: the pump switches on with the surplus the heater draws, and the diverter gives way within seconds. Add it as a regulable load:

| Field | Value |
| --- | --- |
| **Name** | Water heater |
| **Load type** | Regulable |
| **Entity** | `switch.water_heater` (the relay in front of the diverter). SolarSplit never switches it; while it is off the heater is `blocked`. |
| **Nominal power** | 1600 W |
| **Power sensor** | `sensor.water_heater_power`: the relay's real measurement, not the diverter's estimate (`sensor.diverter_estimated_power`). |
| **Priority** | After the loads that must get the surplus first (for example 2, after the pool pump). With priority 1 it stays at its maximum and takes the surplus first. |
| **Respect the global condition** | Ticked: with the house empty SolarSplit stops limiting it and gives it its maximum back; the diverter keeps regulating on its own. To keep the sun out of the tank of an empty house, use TankWise's *Heat with the sun with the home empty* in [cooperative mode](#cooperative-mode): SolarSplit then closes the limit. |
| ***Regulable load* section** | |
| Limit entity | `number.diverter_max_power`. Better, if the diverter has one, a limit that is not saved to flash and expires by itself (for example `number.diverter_external_limit`, dropped a few minutes after the last write or when Home Assistant disconnects): SolarSplit writes it often, and the diverter's own maximum power stays as you set it. |
| Mode entity | `select.diverter_mode` |
| Automatic mode value | `Auto` (any other option, such as `Manual` or `Off`, makes the load `external`: its power is grid power) |
| Minimum / maximum limit | 0 / 1600 W (the heater's element) |
| Smallest change written / minimum time before lowering the limit again | 100 W / 30 s |
| Output entity | `sensor.diverter_setpoint` (the diverter's duty, %) |
| ***Manual control, season and urgency* section** | |
| Urgency entity / priority | `binary_sensor.tankwise_plan_at_risk` / 1: the sun goes to hot water first while TankWise will not make it |

Leave `switch.diverter_manual_mode` and the grid target to the diverter, and grid heating to TankWise: SolarSplit only reads the mode select and the duty, and writes the maximum power.

> **Safety.** The heater's protection (the relay cutting `switch.water_heater`) is independent of SolarSplit and must stay that way: SolarSplit never implements it, never switches `switch.water_heater`, and while it is off the heater is `blocked`. SolarSplit can only lower the diverter's maximum power, and it gives it back when it stops managing the heater.

#### An EV charger that follows the surplus (OpenEVSE)

An OpenEVSE charger in its *Grid excess* mode (Eco) regulates itself: it reads the grid power in W from an MQTT topic (positive: import, negative: export), works out the current available, starts at its minimum current, goes up to its maximum, and smooths the changes. Fed with the real grid it competes with every other load for the same surplus, and whichever reacts first takes it. SolarSplit publishes a [virtual grid](#grid-feed-loads) to that topic instead:

| Field | Value |
| --- | --- |
| **Name** | Charger |
| **Load type** | Regulable via grid feed |
| **Entity** / **Nominal power** | Empty: there is nothing to switch. |
| **Power sensor** | `sensor.charger_power`: what the charger really draws (a meter on its circuit, or the charger's own power sensor). Required. |
| **Priority** | After the loads that go first, for example 4, behind the water heater and the pool pump. |
| ***Load regulable via grid feed* section** | |
| MQTT topic of the virtual grid | The topic set as *Grid (+I/-E)* in the charger's *Self production* settings, for example `ha/openevse/grid_status`. |
| Retain | Off |
| Publication interval | 5 s |
| Minimum / maximum current | 6 A / 16 A (the charger's own limits) |
| Voltage | 230 V, or a *Voltage sensor* |
| Availability entity / state | A binary sensor that is on while the car is plugged in and the charger is in Eco mode, for example a template over the charger's entities / `on` |

In the charger, leave Eco mode as it is: its minimum current, its smoothing and its minimum charge time keep working. Check that its **watchdog** is on (the fallback it uses when the grid topic goes quiet): SolarSplit stops publishing when the grid reading is unknown and when the integration is unloaded, and the charger must then act by itself.

> **Only one publisher.** Disable any automation that publishes the grid power to the same topic before you leave shadow mode: two publishers would feed the charger the real grid and the virtual one in turns.

Every load gets its own device with **Manage**, **State**, **Reason** and **Priority**. To change a load later, use its **⋮ → Reconfigure** on the integration page; the integration reloads without losing its memory. Priority can also be changed from its entity, at once.

### 3. Watch it for a week or two

- **Last decision**: its history shows every `turn_on` / `turn_off` SolarSplit would have done, with `load` and `reason` attributes. Compare it with what your automations did.
- **State** and **Reason** of each load: `starting` means SolarSplit has just started and is waiting for its entities (a minute at the most); `waiting` means it wants a change and the reason says what holds it (`on_delay`, `min_on_time`, `settling`…); `off` with `no_budget`, `waiting_higher` or `grid_limit` means it would start with more surplus; `blocked` means it would not start even with surplus, and the reason says why (`switched_off`, `not_eligible`, `target_reached`…); `global_shutdown` means it would be switched off because the global condition is off.
- **Available budget** next to your export sensor in a history graph: it should follow the surplus without jumping with every cloud.
- **Diagnostics** (integration page → **⋮ → Download diagnostics**) when something looks wrong: settings, memory of every load and the last cycle.

Tune delays, margins and priorities until the decisions match what you expect. Global settings are under the integration's **Configure** button.

### 4. Hand over a load (later)

Turn **Manage** off on every other load, disable the automations of the load you hand over, and untick **Shadow mode** in **Configure**. The master switch, or a load's **Manage** switch, gives control back to your automations at any time.

## Settings

All settings live in the UI; there is no YAML. They can be changed later from the integration's **Configure** button.

| Setting | Default | Description |
| --- | --- | --- |
| Signed grid power sensor | none | One sensor with the grid power (W), export and import with opposite signs. Use either this one or both the export and import sensors. |
| Sign of the grid sensor | export negative | Whether the signed sensor shows export as negative or positive. |
| Grid export sensor | none | Power exported to the grid (W). With the import sensor, instead of a signed sensor. |
| Grid import sensor | none | Power imported from the grid (W). With the export sensor, instead of a signed sensor. |
| Backup grid sensor | none | One signed sensor of another meter (W), read while the main grid reading is unavailable, unknown or frozen. See [Unknown data](#unknown-data). |
| Sign of the backup grid sensor | export negative | Whether the backup sensor shows export as negative or positive; it can differ from the main sensor's. |
| Grid meter difference notice | 150 W | Only with a backup grid sensor: a notice in Repairs when the 30-minute mean difference between the two meters is above this, either way; it goes away below 70 % of it. 0: no notice. See [Unknown data](#unknown-data). |
| PV power sensor | none | PV production (W). Needed to estimate what the inverter holds back while its export is limited ([export control](#export-control)), to learn the house's base load and, without a solar production entity, to detect production. |
| Solar production entity | none | Binary sensor on while there is solar production (for example `binary_sensor.solar_production`). Unknown: no production. See [Without solar production](#without-solar-production). |
| Solar production threshold | 100 W | Without that entity: production above this PV power, none below it less 50 W. |
| Delay to detect solar production | 120 s | Production must be seen for this long, without a break, before SolarSplit leaves `no_solar`. 0: at once. |
| Delay to detect no solar production | 300 s | No production must be seen for this long, without a break, before SolarSplit enters `no_solar`. 0: at once. |
| Global condition | none | When off, the loop switches off the loads it switched on that respect it, and leaves the rest as they are. |
| Season entity | none | `input_select` or `select` with the current season. Loads can be limited to some of its options (see *Manual control and season*). |
| Buy price sensor | none | Price of the energy bought (€/kWh) with the attributes `price_00h`…`price_23h`, such as `sensor.pvpc`. Empty: no prices, grid fill uses the last hours before the deadline. |
| Sell price sensor | none | Price of the energy exported, with the same attributes, such as `sensor.esios_injection_price`. Empty: an hour with surplus costs nothing. |
| Contracted power | 0 W | Grid power you may draw (for example 9200 W). 0: unknown, one load at a time in grid fill. |
| Grid fill margin | 1000 W | Kept below the contracted power for the rest of the house while loads fill from the grid. |
| Solar forecast entries | none | Forecast.Solar entries (or other integrations that give the Energy dashboard a solar forecast), summed: for example one per string. Shown only when there is one. Empty: the learned surplus. |
| Base load | 400 W | House consumption without SolarSplit's loads, used with the forecast at an hour not learned yet. Learning it needs the PV power sensor. |
| Correct the forecast hour by hour | on | The plan uses the forecast corrected for each hour of the day with the real production of the last 14 days, where that has proved better than the original forecast (at least 4 valid days). Off: the original forecast; the hours are still learned. Learning needs the PV power sensor. See [Objectives and grid fill](#objectives-and-grid-fill). |
| Cycle interval | 5 s | How often the control loop runs. |
| Safety margin | 100 W | Power never handed out to loads. |
| Smoothing window | 30 s | Moving average applied to the grid readings and to the loads' consumption, sampled together. |
| Settle time | 30 s | Wait after a change before the next one. |
| Switch-on margin | 100 W | Extra power a load needs, above its own, to be switched on. |
| Import tolerance | 150 W | Grid import tolerated before a load is switched off. |
| Maintenance entity | none | Script, input boolean, binary sensor or switch on while devices are updated: no load is switched while it is on or during its margin, and nothing is learned. See [Maintenance window](#maintenance-window). |
| Margin after maintenance | 10 min | How long the maintenance window lasts after the entity goes off, a device comes back or restarts. |
| Stale data timeout | 20 s | A non-zero grid reading not reported for longer, or both grid sensors quiet at once, counts as unknown. 0 disables the check. |
| Shadow mode | on | Decide and publish decisions without switching any load. |
| Cooperative mode | off | Coordinate with the integrations that manage one of the loads (TankWise on the water heater, PoolWise on the filtration pump). One option covers all of them, and each one has its own too. See [Cooperative mode](#cooperative-mode). |
| Cooperative order | Switched load first | Only in cooperative mode: which load goes first when a participant's relay load (the pump) and another participant's regulable load (the heater) have the same priority. Hot water at risk always goes first. |
| Day score: weight of the solar use | 60 | Weight of *Solar use* in the *Day score* sensor. Only the proportion between the two weights matters. See [Metrics](#metrics). |
| Day score: weight of the objectives met | 40 | Weight of *Objectives met* in the *Day score* sensor. When one of the two percentages is unknown, the other is the whole score. |

**Configure** has a second step, **Export control**: the mode (`off` by default, `follow` or `manage`), the export-limited entity, the actuator, when to limit and the optional confirmation entity. Its settings and defaults are in [docs/export-control.md](docs/export-control.md#settings).

## Loads

Each load is a subentry: on the integration's page, use **Add load**, and edit or delete it from its menu. An entity, or the MQTT topic of a grid-feed load, can belong to one load only.

| Setting | Default | Description |
| --- | --- | --- |
| Name | — | Shown on the load's device. |
| Load type | relay | **Relay**: switched on and off. **Regulable**: regulates itself (a diverter); SolarSplit only writes its power limit. See [Regulable loads](#regulable-loads). **Regulable via grid feed**: regulates itself from the grid power it reads from an MQTT topic (an EV charger); SolarSplit publishes that grid. See [Grid-feed loads](#grid-feed-loads). |
| Entity | — | `switch`, `input_boolean` or `climate` entity that turns the load on and off. For a regulable load, the switch in front of it: never switched by SolarSplit; while it is off the load is blocked. Not used for a grid-feed load. |
| Nominal power | — | Power drawn when on (W). Not used for a grid-feed load. |
| Power sensor | none | Measured power; used instead of the nominal power when set. Required for a regulable load and for a grid-feed load. Belongs to this load only. |
| Circuit sensor | none | Power of the circuit the load is on, shared with other loads (for example an IoTaWatt channel with all the air conditioners). The load's power is learned from it (see *Learned power*). |
| Priority | 10 | 1 is served first. |
| Do not skip | off | Only switch on when every eligible load before it is on. |
| Switch-on delay | 60 s | The surplus must cover the load this long before it is switched on. |
| Switch-off delay | 30 s | The deficit must last this long before the load is switched off. |
| Minimum on / off time | 5 / 5 min | Protects compressors and pumps. |
| Respect the global condition | on | When the global condition is off, switch this load off if SolarSplit switched it on (after its minimum on time); otherwise leave it as it is. |
| Usage condition entity / state | none / `on` | The load is only used while that entity has that state. |
| Respect manual changes | on | If someone else switches the load, stop controlling it until it returns to the state SolarSplit set. Ignored for on-demand loads. |
| Climate mode when on | cool | For `climate` entities. |
| Regulated externally when | none | Relay loads only. While this entity is on, the load is never switched but its power counts. |

The **Manual control, season and urgency** section of the form (collapsed unless one of them is set):

| Setting | Default | Description |
| --- | --- | --- |
| Only on demand | off | The load is only used while someone asks for it (see below). Replaces *Respect manual changes*. Relay loads only. |
| Before urgent loads while requested | off | On-demand loads only. While its request lasts, it goes ahead of an urgent load with the same priority (without it, the urgent load wins the tie). |
| Manage again automatically | off | When **Manage** is switched off, it switches back on by itself when the load goes off, or at the time below, whichever comes first. |
| Manage again at | 00:00 | Local time at which Manage switches back on. |
| Clear external-off block at day change | on | Relay loads only. A load blocked because something else switched it off (`switched_off`) is managed normally again when its next day starts (the *Day start* of its daily objective, midnight by default). Off: the block stays until the load is on again or **Manage** is switched off and on. See [Switched off externally](#switched-off-externally). |
| Seasons | all year | Options of the season entity in which the load is used. Shown only when a season entity is set; empty: all year. |
| Urgency entity | none | Binary sensor, input boolean or switch. While on, the load uses the urgency priority (see [Urgency](#urgency)). |
| Urgency priority | 1 | Priority while the urgency entity is on. |
| Longest hold | 60 min | Relay loads, only in cooperative mode. The longest time the integration that looks after the load can ask SolarSplit not to switch it off; a longer hold is trimmed to it. 0 refuses every hold. |
| Stop notice | 5 min | Relay loads, only in cooperative mode. How long before a stop it can foresee SolarSplit tells that integration. |

- **On demand.** Switching the load on from anywhere but SolarSplit (a person, an automation, a remote) starts a **request**; switching it off from anywhere but SolarSplit ends it. While the request lasts, the load is managed with its priority: SolarSplit switches it off when the surplus runs out (after its delays and minimum on time) and back on when the surplus returns; that switch-off does not end the request. Without a request it is never switched on, even first in line with surplus (reason `waiting_request`), and its power is the house's. A climate gets back, when switched on again, the HVAC mode, target temperature and fan mode that were set when it was asked for, not the load's *Climate mode when on*. The request is kept across restarts; the binary sensor **Request active** shows it. In shadow mode requests are followed the same way and the decisions are only published.
- **Manage off.** While Manage is off the load's power is not reassigned: it counts as the house's consumption.
- **Season.** Out of season the load is not used (reason `out_of_season`) and, if SolarSplit switched it on, it is switched off at once (no switch-off delay; its minimum on time is respected); a load someone else switched on is left as it is. A regulable load gets its minimum limit. The season and the usage condition must both hold. While the season entity cannot be read, the load is left as it is (`season_unknown`).

### Switched off externally

A relay load that SolarSplit manages and something else switches off (a safety cut, a person, an automation) is `blocked` with reason `switched_off`, and SolarSplit does not switch it back on: whoever stopped it had a reason. While the block lasts the load gets no surplus and no grid hours for its daily minimum.

- **What counts.** Only a switch-off while **Manage** is on. A switch-off while Manage was off is not SolarSplit's business, even when it only sees it after Manage is back on: an automation that takes the load for a while (Manage off, load on) and gives it back when it is done (load off and Manage on in the same instant, in either order) does not block it. Including a load again, by hand or with *Manage again automatically*, adopts the state it has: a load that is on is not taken as switched on by hand, and a switch-off within 10 seconds of Manage coming back is still part of the handover.
- **When it ends.** When the load is on again, when **Manage** is switched off and on, and when the load's next day starts: the *Day start* of its daily objective, midnight by default. From then on the load is managed normally, its daily minimum and grid fill included. Within the same day the block always holds. With *Clear external-off block at day change* off, it does not end with the day.
- **How you are told.** A repair issue (**Settings → System → Repairs**) names the load, since when it is blocked, when the block ends and how to unblock it by hand. It goes away by itself when the block ends, whatever ends it. The **State** sensor of the load has the attributes `blocked_since` and `blocked_until` (empty while it is not blocked; `blocked_until` also when the block is kept across days).
- After a restart the block, its end and the repair issue are restored; if the load's day changed meanwhile, the block ends at the start.
- A [regulable load](#regulable-loads) is different: it is blocked exactly while its own switch is off, with no repair issue.

### Learned power

A circuit meter measures several appliances at once (all the air conditioners on one channel, the radiators by floor), so it cannot be a load's power sensor. With a **circuit sensor**, SolarSplit learns the load's power from the circuit:

- Every time the load switches (by SolarSplit or anyone else), it compares the circuit's mean power in the 20 s before the change with its mean from 20 to 60 s after it, skipping a compressor's start.
- The measurement is discarded if another load of the same circuit switched in that window, or if the jump is below 50 W or above twice the nominal power.
- The last 10 valid measurements are kept (across restarts). From 3 on, their mean replaces the nominal power, to decide the switch-on and to count the load's power while it is on. A load's own power sensor always wins.
- A `climate` load's power varies with its compressor: while it is on, it counts at least its share of the circuit (the circuit's power divided among the loads of the circuit that are on), so the surplus is not overestimated.

The **Daily objective** section of the form (collapsed unless a minimum or maximum is set):

| Setting | Default | Description |
| --- | --- | --- |
| Minimum hours | 0 | Hours guaranteed before the deadline, from the grid if the surplus is not enough. 0: no minimum. Relay loads only. |
| Minimum hours entity | none | `input_number`, `number` or `sensor` with the minimum, so another integration can publish it. Takes precedence over the fixed value. |
| Maximum hours | 0 | Hours per day used only with surplus. 0: no maximum. |
| Maximum hours entity | none | Same, from an entity. Takes precedence over the fixed value. |
| Day start | 00:00 | Local time at which the objective's day starts and its hours count from zero. |
| Deadline | end of the day | Local time by which the minimum must be met. |
| Deadline entity | none | `input_datetime`, `time` or timestamp `sensor` with the deadline. Takes precedence over the fixed value. |
| Priority until the minimum | 0 | Priority while the minimum is missing before the deadline. 0: the normal one. |
| Preferred window from / to | none | Grid fill uses these hours first. Both or neither. |
| Hours done sensor | none | Hours on in the objective's day (`h`, `min` or `s`). Empty: SolarSplit's own count since the day start. |

Once the hours reach the maximum, the load is not eligible until the next objective day (reason `target_reached`): SolarSplit switches it off after its minimum on time, and it stays `blocked` even if the maximum is raised later that day. A regulable load gets its minimum limit instead. Turning **Manage** off and on clears it. While the hours or the maximum cannot be read, the load is left as it is (`condition_unknown`). While the minimum or the deadline cannot be read, nothing is planned.

The **Regulable load** section of the form (collapsed unless the type is Regulable):

| Setting | Default | Description |
| --- | --- | --- |
| Limit entity | — | `number` or `input_number` with the device's maximum power. |
| Mode entity | — | `select`, `input_select`, `switch` or `input_boolean` with the device's mode. |
| Automatic mode value | `Auto` | State of the mode entity that means automatic. |
| Minimum / maximum limit | 0 / 2000 W | SolarSplit never writes outside this range, and writes the maximum back when it stops limiting the load. |
| Smallest change written | 100 W | A new limit is written only if it moves by at least this much, or reaches the minimum or maximum. |
| Minimum time before lowering the limit again | 30 s | So the device is not flooded with writes. A rise is written at once while surplus is exported now (the latest grid reading, not the smoothed one), since the limit is then what holds the load back; only a saturated load (a thermostat cut) waits. |
| Output entity | none | `sensor` or `number` with the device's output in % (the diverter's duty). At 99 % or more for a minute the load is saturated. |

The **Load regulable via grid feed** section of the form (collapsed unless the type is Regulable via grid feed):

| Setting | Default | Description |
| --- | --- | --- |
| MQTT topic of the virtual grid | — | Topic the device reads the grid power from, in W: positive is import, negative is export. Needs Home Assistant's MQTT integration. |
| Retain | off | Publish with the retain flag. Off is the safe choice: a retained value is still delivered after SolarSplit stops publishing, and the device's watchdog does not notice. |
| Publication interval | 5 s | Time between two publications. Never faster than the cycle interval. Keep it well below the timeout of the device's watchdog. |
| Minimum current | 6 A | Current below which the device does not start. Used, at the voltage, when the minimum power is 0. |
| Minimum power to start | 0 W | Power below which the device does not start. 0: the minimum current at the voltage (6 A at 230 V: 1380 W). |
| Maximum current | 16 A | Most the device takes. Used, at the voltage, when the maximum power is 0. |
| Maximum power | 0 W | Most the device takes. 0: the maximum current at the voltage. For a three-phase device give the minimum and the maximum as powers. |
| Voltage | 230 V | Turns the currents into power. |
| Voltage sensor | none | Measured voltage, used instead of the fixed one while it is known. |
| Availability entity | none | `binary_sensor`, `sensor` or `input_boolean` that says the device can take surplus (the car is plugged in and the charger is in its eco mode). While it does not have the state below, or is unknown, nothing is reserved for the load, its power is not surplus and the real grid is published. |
| Available state | `on` | State of the availability entity that means available. |

The usage condition, the global condition, the seasons, **Manage**, and the urgency entity and priority work as in any other load. A daily objective does not apply: SolarSplit cannot switch the load.

### Regulable loads

A regulable load regulates its own power, like a diverter that sends the surplus to a water heater. SolarSplit never switches it; it reads its power and writes its power limit.

- **Automatic mode** (the mode entity has the automatic value): the load's measured power is surplus. It counts in the budget like any managed load, and the load takes its turn in the priority walk:
  - If no self-regulating load ahead of it (variable, or regulable) draws power, its limit is its **maximum** (reason `full_power`). Relay loads ahead do not count: their switch-on already counts what the regulable load draws as surplus, and the device gives way when they start, so a limit would only hold it back meanwhile.
  - Otherwise its limit is what the loads ahead leave, within the minimum and maximum (reason `limited`). The limit is rounded down to the entity's step.
  - With its usage condition off, its limit is the minimum (`not_eligible`).
  - Until it is **saturated** it keeps, for the priority walk, what it could take up to its limit: a relay load behind it does not start with surplus the regulable load could still absorb. It is saturated when it cannot take more for a minute: its output entity is at 99 % or more, or surplus is still exported (more than 150 W) while it draws well below its limit (a thermostat cut). Then the loads behind it get what it does not use. The State sensor shows `saturated`.
- **Any other mode** (Manual, Off…): its power is grid power. It is not reassigned and the load is shown as `external`.
- **Its switch off** (a safety cut, for example): `blocked` with reason `switched_off` for as long as it is off, with no repair issue and nothing to clear.
- **Giving it back:** when SolarSplit stops limiting a load it lowered (master switch off, Manage off, other mode, global condition off, integration unloaded or disabled), it writes the maximum back at once.
- If its power, limit or mode cannot be read, it is `unavailable` and nothing is written.

The State sensor of a regulable load has a `limit` attribute with the limit it should have. In shadow mode nothing is written; the attribute shows what would be. Limit writes do not count as the cycle's one switching action.

### Grid-feed loads

Some devices regulate themselves from a grid power reading they are given, instead of taking a power limit: an EV charger that follows the surplus (OpenEVSE in its *Grid excess* mode) reads the grid power from an MQTT topic every few seconds and sets its current to bring it to zero. Given the real grid, such a device competes with the other loads for the same surplus, and the first to react takes it, whatever its priority.

For a load of the type **Regulable via grid feed** SolarSplit publishes a **virtual grid** to that topic every cycle:

```
virtual grid = real grid + reserve ahead
```

in W, positive for import and negative for export. The real grid is the latest reading, not the smoothed one (the device smooths by itself). The **reserve ahead** is what the loads ahead of it in the [priority order](#priority-order) still claim and do not draw yet, from the same priority walk that decides everything else:

- a **regulable load** ahead that is not saturated: what it could still take up to its limit (what is left of the budget when its turn comes, at most its limit, less what it draws);
- a **relay load** ahead that is off and is going to be switched on (the surplus covers it and it is waiting for its switch-on delay, its minimum off time or the settle time): its power, so the device does not use the surplus the load needs to start;
- a relay load ahead that is already on, a saturated regulable load, and any load that is not going to run (not eligible, maximum reached, not managed, manual, no surplus for it): nothing. What a load draws is already in the real grid.

For example, with a water heater (regulable, limit 1600 W, priority 1) drawing 1000 W, a charger (priority 3) drawing 2500 W because it reacted first, and the grid at 0 W:

| | W |
| --- | --- |
| Budget: grid 0 + heater 1000 + charger 2500 − safety margin 100 | 3400 |
| The heater claims, up to its limit | 1600 |
| It draws | 1000 |
| **Reserve ahead** | **600** |
| **Virtual grid** published: real grid 0 + 600 | **+600** (importing 600 W) |

The charger lowers its charge by 600 W, the diverter takes them at once, and the split settles at 1600 W for the heater and 1900 W for the charger with the reserve back at 0. Had the pool pump (530 W, priority 2) been waiting to start, its 530 W would be reserved too until it is on.

The device applies its own minimum, maximum, smoothing and minimum charge time. SolarSplit never switches it and writes nothing else to it.

**The loads behind it.** The load takes its turn in the walk like a regulable load:

- While it draws nothing and what is left for it is under its **minimum power to start**, nothing is kept for it (reason `no_budget`) and the loads behind it use the surplus.
- Otherwise it keeps what it draws plus what it could still take up to its maximum, so a load behind it does not start with surplus the device can use, and a regulable load behind it is limited to the rest.
- It is **saturated** when its virtual grid has offered it more for 3 minutes (more than 150 W exported while it draws, or its minimum while it does not) and it has not taken it: a full battery, a car that limits itself, no car. It then keeps only what it draws, and the loads behind it get the rest. It stays saturated at the power it settled at, so those loads are not switched back and forth; when it falls below that power with nothing left on offer (the surplus dropped and it gave way first, since it reads the grid), it goes ahead of them again. The mark is dropped when the surplus is under its minimum while it draws nothing. Without an availability entity SolarSplit only finds out this way that there is no car, holding the loads behind it back for those 3 minutes each time: use an availability entity.

**When the real grid is published, with nothing reserved:** the load is not available (availability entity, usage or global condition, season), **Manage** is off, there is no solar production (`no_solar`), the loop is paused (master switch off, the export limited by something else), or a [maintenance window](#maintenance-window) is in force. The device then behaves as it would alone, and what it draws is not handed out to other loads.

**When nothing is published:** the grid reading is unknown or frozen (the device's own watchdog must take over: SolarSplit never publishes a made-up value), in shadow mode, after the integration is unloaded or disabled, and while Home Assistant's MQTT integration is not set up. In that last case the load is `unavailable` and a repair issue says so.

A regulable load ahead whose thermostat has cut is saturated, so nothing is reserved for it. How SolarSplit knows depends on whether [TankWise](#cooperative-mode) is there:

- **With TankWise in cooperative mode** (TankWise 0.20.1 or later), TankWise says whether the tank takes heat. While it does not (thermostat open, tank at its cut-off temperature) the heater is saturated at once and the grid-feed load is offered the whole surplus. As soon as it does again, the heater claims up to its limit even while it draws 0 W: in the next cycle the virtual grid shows that reserve as import, the grid-feed load goes down and the diverter finds the surplus. TankWise does not see the thermostat itself: after a cut-off it says the tank takes heat again when the element draws power or the tank is 5 °C below its cut-off temperature. If it says so and the heater still leaves the surplus (exported for a minute), the heater counts as saturated for 10 minutes at most, and is then offered the surplus again. The learned power of the element, when it is below the heater's limit, is the most that is reserved for it.
- **Without TankWise** (or with cooperative mode off, an older TankWise, or a session in `degraded`), the cut is seen in the surplus: more than 150 W exported for a minute while the heater draws well below its limit. While the heater draws nothing (50 W or less), what the grid-feed load behind it draws still counts as surplus it left, so it stays saturated when that load takes the surplus. **Limitation:** when the thermostat closes again the diverter finds no export to take, so the heater does not get its place back until it draws more than 50 W (the grid-feed load gives way, stops or the surplus grows beyond what it takes) or its urgency entity goes on.

The State sensor has the attributes `grid` (the real grid), `reserve_ahead`, `reserve_loads` (the loads that reserve and how much), `virtual_grid`, `publishing`, `min_start_power`, `available` and `saturated`. In shadow mode they show what would be published.

## License

[MIT](LICENSE)
