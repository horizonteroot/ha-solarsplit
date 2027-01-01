# Changelog

## 0.16.5 (2027-01-01)

Nothing changes in how SolarSplit shares the surplus. This release gets SolarSplit ready for TankWise 0.34.0, which changes its domain.

### Changed

- **SolarSplit knows TankWise by its two domains.** TankWise 0.34.0 changes its domain from `tankwise` to `tankwise_heater`, because another integration of the catalog already uses `tankwise`; its name and its entities (`*.tankwise_*`) stay the same. SolarSplit tells TankWise by its domain, so with the new one it would have taken it for an unknown participant: no greeting when SolarSplit starts, the domain shown instead of the name in the repair issues, and the defaults of the water heater lost (the `regulable` profile of a hello without `profile`, and hot water as what an urgency without `kind` puts at risk). Now both domains are the same participant, so SolarSplit works the same with a TankWise before 0.34.0 and with a later one.
- **Moving from one domain to the other needs nothing in SolarSplit.** When the old TankWise entry is removed its session ends, with its repair issue if it had one, and when the new entry is set up the session opens again by itself, cooperative if it was: no restart and no option to touch.
- **The coordination protocol names the new domain.** `docs/coordination-protocol.md` says TankWise is `tankwise_heater`, that its versions before 0.34.0 use `tankwise` and that SolarSplit accepts both. No message changes and the protocol version is still 1.

### When updating

**Install this version before TankWise 0.34.0.** An older SolarSplit does not know the new domain. Nothing to configure: the options, the entities and the memory are kept, and the urgency entity of the water heater (`binary_sensor.tankwise_plan_at_risk`) keeps its name.

## 0.16.4 (2027-01-01)

Documentation only: nothing changes in how SolarSplit behaves.

### Changed

- **SolarSplit is in the HACS and Marketplace catalog.** On Home Assistant 2025.6 to 2026.10 it is now found by searching for it in HACS, with no need to add a custom repository. The README explains it that way, and says what to do if it is not in the list yet.

### When updating

Nothing to configure and nothing changes in the behaviour.

## 0.16.3 (2027-01-01)

Texts only: nothing changes in how SolarSplit behaves.

### Fixed

- **The help of the two maintenance options said something that has not been true since 0.13.0.** The help of *Maintenance entity* said that a device of a load that goes unavailable or restarts opens the window "for learning only: decisions go on", and the help of *Margin after maintenance* that no load is switched during the margin "with the maintenance entity". Since 0.13.0 every maintenance window holds every switch, whatever opened it, and the devices of the loads are watched with or without a maintenance entity. Both texts now say so, in the setup and in the options, in English and in Spanish. The README, the design document and two docstrings said "without an entity" or "learning only" in the same way and are corrected too.

### When updating

Nothing to configure and nothing changes in the behaviour: only the help texts of the two options are different.

## 0.16.2 (2027-01-01)

Nothing changes in how SolarSplit behaves. This release is about where it is installed from and which Home Assistant versions it is tested with.

### Added

- **A category for the Home Assistant Marketplace.** The manifest now says SolarSplit belongs to *Solar & batteries* (`energy.solar_batteries`), so it shows up when the Marketplace is filtered by category.

### Changed

- **Installation from the Home Assistant Marketplace.** Since Home Assistant 2026.11 custom integrations are installed from **Settings → Marketplace**. The README explains it that way, with a button that opens the repository in your Marketplace and another one that starts the setup. On Home Assistant 2025.6 to 2026.10, SolarSplit is still installed with HACS as a custom repository.
- **Tested with the oldest, the current and the next Home Assistant.** The tests now run with Home Assistant 2025.6.0 (the minimum SolarSplit asks for), with the latest release and with the beta of the next one, on every change and once a week. Until now they ran with one version only, and not a current one.

### When updating

- Nothing to configure, and nothing changes in the behaviour.
- SolarSplit works with Home Assistant 2027.1 (tested with its beta, 2027.1.0b0).

## 0.16.1 (2027-01-01)

### Fixed

- **The hourly correction never learned the hour of dawn.** It learned only in the cycles with solar production, and an hour counts only if at least 90 % of it was measured. On a real day (2026-12-29) the forecast gave 1842 Wh from 09:00 and 243 Wh were produced (a shadow); the production passed the 100 W threshold towards 09:00 and SolarSplit left the mode without sun at 09:09:50, so that hour was measured to 84 % at most and dropped. The hour from 08:00 (582 Wh forecast, 52 Wh produced) did not count at all. It would have happened every day the sun rises at that hour, and it is the hour the forecast is most wrong about. The hourly correction now learns in the cycles without solar production too, as long as the forecast gives sun to that hour: producing little or nothing then is the error to learn, not a gap in the measurement.
  - Everything else it asks for is the same: a valid reading of the PV power sensor, the export free (with the inverter's confirmation, if there is one, and no limit suspected), no maintenance window, and at least 90 % of the hour measured. A missing reading is still not 0 W and does not count; a reading below zero (the inverter at rest) is 0 W.
  - An hour the forecast does not list, or gives nothing to (the night), is not kept.
  - The forecast factor of export control does not change: it still learns with solar production only. The 4 valid days, the proof that the correction improves and the way the factor is worked out do not change either.

### When updating

- Nothing to configure.
- The history already learned is kept.
- The hour of dawn starts to count from the update. Like any other hour, it needs at least 4 valid days and must prove that it improves on the original forecast before the plan uses it.

## 0.16.0 (2026-12-29)

Four independent improvements. Only the first one changes when a load is switched on, and the second one the forecast the plan counts on. The other two only observe and report: nothing of them goes into a decision. The coordination protocol does not change.

### Added

- **The forecast is corrected hour by hour with the real production.** A forecast is wrong in a different way at each hour: on a real day it gave 1842 Wh from 09:00 and 243 Wh were produced (a shadow), while the afternoon fell short of the production one day (1288 Wh forecast, 1790 Wh produced from 15:00) and not the next. SolarSplit now keeps, for 14 days, the Wh produced in each hour against the Wh the original forecast gave it. It learns in the hours the forecast factor learns in (sun, the export free, no maintenance window, the PV sensor and the forecast available), and an hour counts only if at least 90 % of it was measured. The factor of an hour is the median of production ÷ forecast over its days, between 0 and 1.5, without the days with less than 50 Wh of forecast. It is used only once the hour has 4 valid days and only if it would have improved them: each day is corrected with the factor of the other days, and the correction is applied only if the total error is smaller than with the original forecast. The factors change only when an hour closes, so the plan is not made again within the hour.
  - New setting **Correct the forecast hour by hour**, on by default. Off, the plan uses the original forecast; the hours are still learned.
  - Only the plan of sunny and grid hours and the surplus forecast use the corrected forecast. The possible production, the forecast factor and the estimated curtailment keep the original one.
  - The diagnostics show, per hour, the valid days, the factor, whether it is applied and the error with and without it. The history is saved with the memory and survives restarts.
- **A notice when the two grid meters do not agree.** With a backup grid sensor, and while both meters give valid readings, SolarSplit compares them every cycle. In 5-minute means of two real days the median difference was 11 W, but one whole hour stayed around −160 W.
  - New diagnostic sensor **Grid meter difference** (W): the 30-minute mean of the main meter less the backup one, import positive. It works with a main meter of one signed sensor or of two (export and import), and both meters follow the same rule for frozen data. A missing reading is not 0 W: without 20 minutes of valid readings in the window the sensor is `unknown`. It only exists with a backup sensor.
  - New setting **Grid meter difference notice**, 150 W by default; 0 turns it off.
  - A notice in **Repairs** (a warning) while the mean is above the threshold, either way. It goes away below 70 % of it, when the notice is turned off, when the backup sensor is removed and when the integration is unloaded. It names both sensors and the difference. SolarSplit cannot tell which of the two is wrong: it does not change of meter nor correct the reading.
- **The causes of the grid with sun and of the avoidable spill.** Both totals are also kept by cause, in a new `causes` attribute (kWh, only the causes above 0) of the sensors **Grid with sun today** and **Avoidable spill today**, and in the summary of the day and the history. The causes add up to the total, and the totals are worked out as before.
  - Grid with sun: `grid_fill`, `request` (a run request or a hold), `grid_allowance` (the part of the water heater that its grid allowance covers), `min_on_time`, `off_delay` (the switch-off delay or the settle time), `regulation` (a load that regulates itself lagging behind the surplus) and `other`.
  - Avoidable spill: `on_delay`, `min_off_time`, `settling`, `waiting_higher`, `no_budget`, `source_change`, `regulation`, `blocked` (equal to `spill_while_blocked`) and `other`.

### Changed

- **A charger with no car is not an objective met.** A grid-feed load with an urgency entity that was never urgent counted at 100 % even with no car plugged in all day, and raised *Objectives met*. Now the time in which the load is not available for surplus (no car, the charger out of its surplus mode), or in which that is not known, does not add to its objective. If it was not available at any moment with sun, it does not count (`counted: false`) and its `excluded` is the new code `not_available`; if it was, it counts with that time. The objectives of the other loads do not change, and the days in the history are not worked out again.

### Fixed

- **A load was switched on when the surplus had just gone.** The switch-on was decided with the smoothed budget (30 s) alone. On a real day a 530 W pump had waited its 300 s with about 1800 W of surplus; at 13:28:12 the house took 2000 W more, at 13:28:17 the grid was already importing 310 W, but the smoothed budget was still 1296 W and the pump was switched on. Ten seconds later the budget was 555 W, under the 630 W the pump asks for, and its minimum on time (900 s) kept it on until 13:43 with the house importing nearly all that time. At the moment a relay load is switched on by surplus, the surplus of that instant must now cover its power too: the latest grid reading, plus what the managed loads draw now, less the safety margin and what the loads ahead take or reserve. The threshold is the load's power, without the switch-on margin; the smoothed budget still asks for the margin. It is only a brake for that cycle: the load keeps the wait it has done, its reserve and its place in the walk, with the reason `on_delay`, and goes on in the next cycle if the surplus is back. Grid fill, the requests of a participant, a hold and every switch-off are not affected, and the default margins and delays do not change.

### When updating

- Nothing to configure. The two new settings have defaults: the hourly correction is on, and the notice is at 150 W (it only matters with a backup grid sensor).
- The hourly correction starts with no history. It begins to act on an hour only after at least 4 valid days of that hour, and only if it improves on the original forecast; until then the plan is the same as before.
- The score can be lower on the days without a car plugged in, since the charger no longer counts as an objective met, and it is not fully comparable with the days before the update.
- On the day of the update the `causes` are incomplete: they only cover what is measured after it.

## 0.15.2 (2026-12-28)

### Fixed

- **The Forecast.Solar forecast was placed one hour early on Home Assistant 2026.11 and later.** Up to Home Assistant 2026.10, Forecast.Solar gave the Energy dashboard each hourly value with the time its hour ends, and SolarSplit moved it one hour back. Since 2026.11.0 it gives the time the hour starts, so SolarSplit moved back a value that was already in its place: what is produced from 14:00 to 15:00 was expected from 13:00 to 14:00. On a real day (2026-12-28, Home Assistant 2026.12.3) the forecast SolarSplit held against the production, in Wh per hour, was 1917 / 219 at 09:00, 2398 / 1883 at 10:00, 2039 / 3143 at 13:00, 1288 / 2659 at 14:00, 587 / 1858 at 15:00 and 82 / 883 at 16:00; one hour later the hourly error is about half. SolarSplit now takes the convention from the running Home Assistant version: Forecast.Solar is read as the end of the hour before 2026.11 and as its start from 2026.11 on. The other integrations were already read as the start of the hour and do not change. This corrects everything that uses the forecast: the plan of sunny and grid hours, the surplus reserved for the loads ahead, the `surplus_forecast` message to TankWise, the possible production, the estimated curtailment and the forecast factor.
- **The forecast factor learned with the forecast one hour early is dropped, once.** The factor (real production over the forecast, up to 7 days) had been learned against the wrong hour and would have kept bending the estimated curtailment for a week. On Home Assistant 2026.11 and later, the first start with this version drops those days and the factor starts again from 1; what it learns from then on is saved with a mark and is kept by every later restart. On an earlier Home Assistant the days were right and are kept. Nothing else is touched: the base load and the surplus learned per hour, the objectives, the blocks, the metrics and a pending release stay as they were.

### When updating

- Nothing to configure. On Home Assistant 2026.11 and later the forecast factor starts from scratch, so the estimated curtailment can be less accurate for a few days.

## 0.15.1 (2026-12-23)

### Fixed

- **The wait before Home Assistant stops could end at once on an old "free".** After releasing the limit in the shutdown job, SolarSplit left the wait as soon as the confirmation entity said free. With a limit set shortly before the stop, an entity that lags had not shown it yet, so its "free" was the earlier state: the wait ended immediately, Home Assistant went on to stop, and the automation or script behind the actuator was cut before it wrote to the inverter. The entity is now read before the release is ordered, and the wait is cut short only if it said limited then and says free afterwards. If it already said free, has no state, or there is no confirmation entity, the whole wait (5 seconds) is kept. The same holds for a stop during a release to measure.

### When updating

- Nothing to configure. A stop or restart of Home Assistant with the export limited may take up to 5 seconds longer.

## 0.15.0 (2026-12-23)

A release of the export limit was only an order: SolarSplit told the actuator and took the inverter for free. With an actuator that does not talk to the inverter itself (an input boolean with automations, or scripts) the order can be carried out in Home Assistant and never reach the inverter, which then stays at zero export while every entity says it is free. This version releases before Home Assistant stops, follows a release until the inverter shows it, and stops learning from a production that may be held back. All of it is in [docs/export-control.md](docs/export-control.md#safety).

### Added

- **Confirmation entity** (export control, manage mode, optional). An entity that reads the real state of the inverter's limiter (a switch, binary sensor, input boolean, sensor or select), with the **state that means free**. That state has no default and is required with the entity: with some integrations `on` is free. The entity is read as free, limited or unknown (no state, `unavailable`, `unknown`).
- **A release stays pending until the inverter shows it.** With a confirmation entity, releasing a limit SolarSplit set opens a pending release, saved apart from the order given, with its start, its orders and its cause. It closes when the entity says free, and a new order to limit cancels it. While it is pending and the entity says limited:
  - the export is not shown as free: **Export limited** stays on with the new reason and phase `releasing`, and the power the inverter holds back is not offered to the loads;
  - after the **confirmation time** (new setting, 10 minutes by default) the release is ordered again and a repair issue says so; the next repeats wait twice as long every time, up to an hour. The issue goes away once it is confirmed;
  - an entity with no state for the whole confirmation time is reported with its own repair issue, and nothing is repeated blind.
- **A repeat that really changes something.** A script and a `number` entity are told again. A switch or an input boolean that is already off, and an `input_number` that already holds the free value, would trigger nothing: they get a pulse (limited, 5 seconds, free). A pulse cut half way by an error, a reload or a stop never leaves the limit set.
- **A limit of somebody else is shown, never touched.** If the confirmation entity says limited and SolarSplit neither limited the export nor has a release pending, **Export limited** is on with the reason `follow`, nothing is written to the actuator and, after the confirmation time, a repair issue says so.
- **A limit suspected without a confirmation entity.** In manage mode, with the export free for SolarSplit, a repair issue is raised when the grid stays within ±100 W of zero while the production is below half of the possible one (at least 1000 W possible) for 30 minutes; a break shorter than 2 minutes does not start the count again. It needs the PV power sensor and a solar forecast, is not raised while a regulable or grid-feed load is taking surplus (or its power cannot be read), only reports, and goes away by itself.
- The **Export limited** binary sensor has the attributes `confirmation`, `release_pending_since`, `release_attempts` and `limit_suspected`. The diagnostics include the pending release, what the confirmation entity says and the suspicion.
- The card shows the reason *Being released* in the **Export limited** chip.

### Changed

- **The limit is released before Home Assistant stops**, in a shutdown job, and no longer at the stop event. After the order SolarSplit waits up to 5 seconds for what it started (an automation, a script) to finish, or less once the confirmation entity says free. From then on no cycle writes to the actuator. The release at the stop event stays only as a fallback.
- **A release made at a stop is checked after the start**, once Home Assistant has started completely and the actuator is available. With a confirmation entity: free closes it, limited repeats it at once, no state waits for the confirmation time. Without one it is ordered once more and closed.
- **Nothing is written to the export actuator before Home Assistant has finished starting**: the automations and scripts behind it are not loaded yet.
- **The forecast factor only learns with the export really free**: with the phase `free` (never in a release to measure nor while a release is pending), with the confirmation entity, if there is one, saying free, and with no limit suspected. Days already learned are kept and leave by themselves after 7 days.

### Fixed

- **An inverter left at zero export after a restart of Home Assistant.** The limit was released at the stop event. Home Assistant's integrations close their connections at that same event (a Modbus hub closes its client there, and later writes are dropped without an error or a log line), so with an input boolean and automations as the actuator the helper could be switched off and the automation run without anything reaching the inverter. After the start SolarSplit showed the export as free and did nothing else.
- A release was taken for done as soon as it was ordered, and only an order to limit was checked, against the actuator and not against the inverter.
- The forecast factor was learned during the releases to measure and with the inverter still limited after a release that had not arrived, which lowered the estimate of the possible production for the following days.

### When updating

- **Nothing changes by itself, apart from when the limit is released at a stop**: no new option is needed, and an installation without export control, or in `off` or `follow` mode, behaves as before.
- **With an actuator that is an input boolean with automations, or scripts, set a confirmation entity** in **Configure → Export control**: an entity that reads the inverter's limiter back, and the state it shows while the export is free. Check that state by hand: release, wait for the export to come back, and note what the entity shows. The Fronius recipe in the documentation has an example with a Modbus sensor.
- Set the **confirmation time** above what that entity takes to show a change. While a release is pending and the entity still says limited, **Export limited** is on with the phase `releasing`: with a slow entity that is a few minutes after every release, and it is expected.
- If the forecast factor was learned with the inverter limited, the estimated curtailment may read low for up to 7 days, until those days leave the window.
- An automation or a template that lists the values of **Export limit reason** or of the `phase` attribute may want to know the new value `releasing`.
- If a repair issue says the export is limited by something else right after setting the confirmation entity, the state that means free is probably the wrong one.

## 0.14.0 (2026-12-21)

Two things the water heater can now ask of SolarSplit in cooperative mode, for a heater behind a diverter managed with TankWise. Both are new messages of the [coordination protocol](docs/coordination-protocol.md), each one its own capability, so nothing changes with an older TankWise.

### Added

- **Grid allowance** (`grid_allowance`, from TankWise 0.30.0). A grid heating TankWise plans in hours with sun runs with the diverter in automatic, so it takes the surplus there is and only the rest from the grid. SolarSplit took that import for a lack of surplus: it would have switched off the loads behind the heater, and its limit of the diverter held the import back, which is why TankWise did not use its allowance in cooperative mode. Now TankWise says how many watts it allows and until when, and while that is in force:
  - the authorized import (the smallest of the watts accepted, the import measured and what the heater draws) does not switch off the relay loads behind the heater. It never switches a load on;
  - the power the heater leaves free is not handed out to other loads, and a grid-feed load is told the grid without that import;
  - the heater's limit is raised to what SolarSplit assigns it plus the allowance, never over its maximum, and goes back to normal at the end;
  - the house's power limit (contracted power less the grid margin) is respected: the allowance is accepted for the room there is (`trimmed`, with the watts accepted) or rejected (`grid_limit`) with room for less than 50 W;
  - it ends when TankWise releases it, at its `until`, on a new hello, and when the session is lost or leaves cooperative. It is rejected, or ended, in shadow mode, with the master switch off, and with the heater's **Manage** off or its entities unavailable.
- **Solar opt-out** (`solar_opt_out`, from TankWise 0.30.0). TankWise can say that the water heater wants no sun for now (the home is empty and its option *Heat with the sun with the home empty* is off). While it is active the heater is saturated at once, nothing is reserved for it, its limit goes to its minimum, and the surplus goes to the next loads or to the grid. It never holds a heating from the grid back: it is not applied while the diverter is in manual mode nor during a grid allowance, and TankWise withdraws it before any grid heating. It ends when TankWise withdraws it, at its `until` if it has one, on a new hello, and when the session is lost or leaves cooperative.
- New reason `opt_out` (*The water heater's manager wants no sun for now*), in English and Spanish, in the load's **Reason** sensor, in **Last decision** and in the card.
- The **Coordination** sensor shows the requests in force in the attributes `grid_allowance` (`id`, `asked_w`, `watts`, `until`) and `solar_opt_out` (`reason`, `until`).
- `request_result` also answers these two requests, with the new optional field `watts` (the import accepted).

### Changed

- **The opt-out rules over the heater's own conditions.** The global condition is a condition of each load: with it off, a heater that respects it is no longer limited (its maximum is given back, its power is not counted as assigned surplus, nothing is reserved for it), so the diverter takes the surplus it finds on its own. That has not changed and is now written in the protocol. With a solar opt-out active the limit is closed instead, whatever the global condition, the season or the usage condition say.
- The sun allocated to the heater (`solar_allocation`) and its solar energy of the day leave out the import of a grid allowance.
- The help of **Cooperative mode** says what the water heater can ask for.

### When updating

- **Update both: SolarSplit 0.14.0 and TankWise 0.30.0.** Each one works with an older version of the other, but then neither request is used: a planned grid heating runs in manual mode at full power in cooperative mode, and *Heat with the sun with the home empty* does nothing there, as before.
- **Nothing to configure in SolarSplit**: no new option. In TankWise, the grid allowance needs its *Regulator grid target* and *Use grid allowance during solar hours* (on by default), and the opt-out its option *Heat with the sun with the home empty* switched off.
- For the opt-out to close the diverter, SolarSplit must be acting on the heater: shadow mode off, the master switch on and the heater's **Manage** on. Otherwise it answers that it cannot and TankWise switches the regulator output off itself, if it has that switch.
- The house's power limit only trims an allowance when the contracted power is configured.
- An automation or a template that lists the reasons of a load may want to know the new value `opt_out`.

## 0.13.1 (2026-12-21)

Three faults seen on a real installation between 17 and 21 December (a 6 kW array, a pool pump coordinated with PoolWise in cooperative mode, a water heater with TankWise, and the export limited by price with a switch).

### Added

- **Use curtailed power as budget** (export control, manage mode, on by default). While SolarSplit limits the export, the grid reads about 0 W because the inverter holds its production back, so the budget did not see that sun: on 20 December the export was limited from 10:15 to 10:35 with the pump off and its daily objective pending, and the pump only started at 11:00, from the grid. Now the power the inverter is estimated to hold back is offered to the engine as surplus while the export is limited: loads first, curtailment after.
  - What is offered is the possible production less the real one (the forecast, corrected with what the panels really give, less the PV power), which follows the sun as it grows under the limit and falls by itself once a load takes part of it. Without a PV power sensor or a forecast, what was exported when the limit was last set, less what the managed loads have taken since.
  - The engine decides with it as with any surplus: same priorities, margins, switch-on delay and minimum times.
  - No loop: the offer grows with a ramp, is never added to an export the grid still shows, nothing is judged until the settle time has passed after a switch, and if the grid then imports more than the import tolerance the offer is withdrawn and not made again for a wait that doubles every time (5 minutes, up to 1 hour), as in follow mode.
  - With no load waiting nothing changes: the limit, its releases to measure and what is curtailed are the same. Nothing is offered while the export is not limited, nor during a release to measure.
  - The **Estimated curtailment** sensor shows the offer in `offered`, and `retry_at` while it waits after an import, in manage mode too. See [docs/export-control.md](docs/export-control.md).
- New reason `request_end` (*Its request has ended*), in English and Spanish, in the load's **Reason** sensor, in **Last decision** and in the card.

### Changed

- **Every maintenance window holds every switch.** Until now only the maintenance entity (and its margin) stopped decisions; a window opened by a device of a load that was unavailable, or had restarted, only stopped the learning. On 21 December at 02:40 a pump was switched off with `maintenance: restart` in the attributes of **Last decision**, and the next cycle read `maintenance: unavailable`. Now no load is switched on or off during any window, in any mode (normal, without solar production, with an urgency, with the export limited) and for any cause, the run requests of a participant and their end included: the cycle is `none` with the reason `maintenance`. A participant's safety stop is still carried out at once: it protects the device itself.
  - A device unavailable for longer than 15 minutes is an outage, not maintenance: the window ends and the loop goes on without that load, as before.
  - The attribute `blocking` of **Maintenance in progress** is now true during every window.
- **Estimated curtailment** in manage mode with a switch, scripts or a number in W: what the managed loads have taken since the limit last measured its export is no longer counted as curtailed.

### Fixed

- **At night a load asked to run by a participant was switched off for `no_budget`.** Without solar production SolarSplit decides nothing with the surplus, but a relay load it had switched on for a `run_request` was treated, once the request was over, as a load switched on by surplus that had lost it: with the house importing, the budget is negative all night, so it went off for `no_budget` after its switch-off delay, with a `stop_notice` of `no_surplus`. On 21 December PoolWise asked at 02:13 for a reading run of 25 minutes, and the pump went off at 02:40, 27 minutes after it started: the 25 of the request plus the 2 minutes of the pump's switch-off delay. The night before showed the same 27 minutes. Now, without solar production:
  - a load a request rules stays on until the request ends, expires or is cancelled, whatever the budget, for as long as the request lasts;
  - when the last request ends the load is switched off right then, for the reason `request_end`, without the switch-off delay (the stop was announced with the `stop_notice` of the request) and never for `no_budget`. The minimum on time still applies. If the plan buys that hour from the grid, the load goes on with its plan;
  - a load that is not managed any more (**Manage** off, changed by hand, switched off by something else) is left as it is, and so is a load somebody else had switched on before the request;
  - that switch-off needs no grid reading, like the request itself.
  With solar production nothing changes: when a request ends the load goes back to the surplus, with its delays. The protocol ([docs/coordination-protocol.md](docs/coordination-protocol.md)) is unchanged: this is what it already said.
- A test of the participants depended on the time of day it was run at.

### When updating

- **Nothing to configure.** *Use curtailed power as budget* is on by default; it is in *Configure → Export control*, and only matters in manage mode. Switch it off to go back to sharing the surplus only in the releases to measure.
- **A run request lasts what the participant asks for.** PoolWise's reading run is 25 minutes: the pump now stops at 25 minutes for `request_end`, not at 27 for `no_budget`. If the pump should run longer at night, that is PoolWise's to ask (a longer run, or a hold); SolarSplit keeps it on for as long as a request is active. No update of PoolWise or TankWise is needed.
- **Devices that drop off the network now stop the loop for a while.** While a device of any load is unavailable (15 minutes at most), and for the *Margin after maintenance* (10 minutes) after it comes back or restarts, no load is switched, neither on nor off. If a device with poor coverage holds the loop too often, fix its coverage or shorten the margin; **Maintenance in progress** names the device in `devices`.
- With the default margins (100 W of safety margin and 100 W of switch-on margin), a load needs its power plus 200 W to start, with real surplus or with curtailed power: a pump of 460 W needs 660 W. On 20 December 603 W were being exported when the limit was set, so the pump would still have waited; lower the margins if that is too careful for your loads.
- An automation or a template that lists the reasons of a load may want to know the new value `request_end`.

## 0.13.0 (2026-12-20)

### Added

- **The coordination protocol is now a standard for any integration.** [docs/coordination-protocol.md](docs/coordination-protocol.md) is the *SolarSplit coordination protocol*: SolarSplit is the coordinator and any integration that manages one of its loads can be a participant, with one session per participant. It has profiles (`regulable`, what TankWise does on the water heater, unchanged; and the new `switched`, for relay loads with a daily objective), common messages (`urgency` with an optional `kind`, `safety_stop`, `request_result`), an arbitration, a checklist to integrate a new integration with its conformance tests, and its own changelog. Everything stays in version 1: only new capabilities and optional fields.
- **Any domain can be a participant.** SolarSplit no longer looks for TankWise only: it accepts a hello from any loaded integration that announces the protocol and manages the device of one of its loads. Each session has its own state, version, data and repair issue, and the failure of one changes nothing in the others. The domains it has had a session with are remembered, so it greets them on its own after a restart.
- **Relay loads in cooperative mode (profile `switched`).** For a participant such as PoolWise on the filtration pump, SolarSplit becomes the only one that switches the relay:
  - `load_need` (guaranteed hours, maximum hours, deadline, hours done and energy policy) replaces the entities of the load's daily objective, and the participant's urgency replaces the urgency entity, while the session is cooperative.
  - **Run requests**: the load is switched on now for a time whatever the surplus (reason `run_request`), its time counts in the hours on, and it is switched off when the request ends or is cancelled. **Manage** is never touched and the load is never left `blocked` with `switched_off`.
  - **Holds**: the load is not switched off for a while, up to the new *Longest hold* of the load.
  - **Safety stop**: off at once, and never on again until the participant releases it or you press the new **Acknowledge safety stop** button of the load. Kept across restarts, with a repair notice.
  - SolarSplit answers every request (`request_result`: accepted, rejected or ended, with the reason) and sends `load_state` (whether it switches the load now, and why not), `load_plan` (the planned periods and the expected stop) and `stop_notice` before a stop it can foresee.
  - With the policy `grid_allowed`, an urgent minimum also runs from the grid now (reason `grid_fill_urgent`).
- **Arbitration.** A safety stop goes over everything; frost runs only give way to the contracted power; hot water at risk goes first in the priority walk and breaks the other participants' holds and runs (`water_heater_priority`); then the other urgencies and the normal priorities.
- New settings: **Cooperative order** (which load goes first when a participant's relay load and another participant's regulable load have the same priority: the relay load by default), and per relay load **Longest hold** (60 min) and **Stop notice** (5 min).
- The load's *State* sensor has the attributes `safety_stop`, `run_until` and `hold_until`; the *Coordination* sensor has `participants`. The card names the four new reasons.

### Changed

- The option **Cooperative mode with TankWise** is now **Cooperative mode**: the same option, with its value kept, covers every participant.
- The hello announces the entity of every relay load too, next to the regulator entities of the regulable loads, and the new capabilities. TankWise ignores both.
- A `critical` urgency of TankWise now puts the water heater first in the walk even when another urgent load has a lower urgency priority number. Before, the heater only used its own urgency priority.
- With several participants, the *Coordination* sensor shows the session that most needs attention.

### When updating

- Nothing to do with TankWise: the session, its messages and what SolarSplit does with them are the same, and TankWise needs no update.
- For PoolWise on the pump: update PoolWise to 0.8.0, switch on **Cooperative mode** in both, and leave the pump's objective entities configured as they are (they are used whenever the session is not cooperative). Check *Longest hold* of the pump: it must be at least the hold PoolWise asks for a dose (60 min by default in both).
- One new entity per relay load: the **Acknowledge safety stop** button.

## 0.12.2 (2026-12-17)

### Fixed

- **No false `blocked` right after a start.** For the first seconds after Home Assistant starts, or the integration is reloaded, an entity SolarSplit reads may have no state yet (a helper restored a moment later, the sensors of another integration that is still loading). A load was then shown as `blocked` with `condition_unknown` or `global_unknown` for one cycle: on 17 December a pool pump was `blocked` for 5 s after each of two restarts, the second one 2 s before an hour planned from the grid. There is now a **start-up window**: from the start until every input entity has a state, 60 s at the most, nothing is decided or switched, no load is marked as blocked, no repair issue is created and nothing is added to the metrics. The mode, and the state and the reason of every load, are `starting`.
  - The input entities are the global condition, the season entity, the export-limited entity and, for every load whose **Manage** switch is on, its own entity, its usage condition, its availability and urgency entities, its sensor of hours, its minimum, maximum and deadline entities and, for a regulable load, its mode and limit entities. Meters, prices and the forecast are not waited for.
  - With every entity known at the first cycle there is no window.
  - When it ends, the next cycle decides as usual: an hour planned from the grid that has already begun starts in that cycle.
  - An entity that still has no state after 60 s is used as before (the load that needs it is `blocked` with its `…_unknown` reason), and a warning in the log names it.
- **Minimum hours met by a load that was never managed count.** A load whose **Manage** switch was off all the time with sun (a pump run by a boost all day) was left out of **Objectives met** even with its hours done. Minimum hours that are met now count, at 100 %, whoever made them; the breakdown still says why the load is excluded (`counted: true`, `excluded: unmanaged`). A load that has not met them and was never managed is still left out.

### Changed

- New state `starting` of the **State** sensor of a load, new reason `starting` and new mode `starting`, in English and Spanish. The card shows them (*Starting* in the header, the dot of each load and the sentence *SolarSplit has just started: nothing is decided until its entities have a state.*) and keeps the loads in its lists meanwhile.
- [docs/metrics.md](docs/metrics.md) spells out the minimum hours objective with a sensor of hours done: the percentage is that sensor ÷ the minimum hours, whoever runs the load and whether it is managed or not, and the minimum is the one read at each moment. That was already so; tests now pin it down, with the real day of 17 December (hours made in a boost with **Manage** off count; a minimum entity that grows during the day lowers the percentage).

### When updating

- **Nothing to configure.** No setting or entity ID changes.
- An automation or a template that lists the states of a load's **State** sensor, or of the **Mode** sensor, may want to know the new value `starting`. It lasts a few seconds after a start, a minute at the most.
- If a warning *Still without a state 60 s after the start* names an entity at every start, that entity is missing or unavailable for good: fix it or clear it from the load, or every start waits the whole minute.

## 0.12.1 (2026-12-17)

### Fixed

- **A closed objective no longer passes to the next day.** With a load whose deadline comes from an entity holding a date and time (and its hours from a sensor), the first cycles after the objective's day started could still read the deadline and the hours of the day before: those entities move on a few seconds later. SolarSplit saw a deadline that had already passed and the hours of yesterday, and closed the new day's objective at once with yesterday's result (`final: true`, 100 %), which **Objectives met** and **Day score** then showed all day. Now:
  - a deadline at or before the start of the objective's day is the one of the day before: the objective has no value until its entities move on, and it is never closed by it;
  - every objective starts its day open, with that day's hours (0 % if it has done nothing), and is only closed by its own day's deadline;
  - an objective that is closed while its deadline is still to come is open again. That also repairs a result closed too early by 0.12.0, on the first cycle after the update.
- **A day saved on another date goes to the history when the metrics are restored**, not at the first cycle: after a restart across midnight nothing of the day before is shown as today's.
- **Manage mode and an export-limited entity that is the actuator itself.** After an update from 0.11 the old zero-injection entity can be the same switch or input boolean manage mode limits the export with. That entity was already ignored in manage mode; its help now says so, **Configure** accepts it and shows a notice that it is not used, and a test checks that SolarSplit neither pauses nor takes its own limit for somebody else's.

### When updating

- **Nothing to configure.** No setting, entity or entity ID changes.
- **Today's figures may correct themselves**: if **Objectives met** showed a load at 100 % and closed since midnight without having done its hours, the first cycle after the update opens that objective again with what it has really done today, and **Day score** follows. Days already in the history are not recalculated.
- If the *Export-limited entity* is the same entity as the actuator of manage mode, nothing has to be done: it is not used. You can clear it in **Configure → Export control**.

## 0.12.0 (2026-12-16)

Export control: SolarSplit keeps sharing the sun while the inverter's export is limited (zero injection), and can limit it itself when the sell price says so. Until now it paused and left the loads alone at the very hours with the most sun. Off by default: nothing changes until a mode is chosen.

### Added

- **Export control** ([docs/export-control.md](docs/export-control.md)), a new step of **Configure** with three modes:
  - `off` (default): as before. An export-limited entity, if set, only pauses the loop.
  - `follow`: something else limits the export (an entity is on meanwhile). SolarSplit never touches the inverter and keeps sharing by probing loads.
  - `manage`: SolarSplit decides when to limit and does it with an actuator.
- **Four actuators** for manage mode, none tied to a brand: a **switch** (or input boolean, on = limited), two **scripts** (one limits, one releases), a **number in W** (export limit: 0 W while limited, the maximum of the entity while free, both configurable) and a **number in %** (production limit, regulated in a closed loop that holds the export at a target, 0 W by default, with a maximum step per cycle, a dead band and minimum and maximum limits).
- **When it limits** (manage mode): only while the sell price of the hour is below a threshold (0.00 per kWh by default) **and** more than 300 W have been exported for 5 minutes while no managed load could take them. Loads are filled first; only the real leftover is held back. An optional condition entity can forbid it, and it is never limited without solar production: on entering `no_solar` the export is released.
- **Release to measure** (manage mode): while limited, the export is released for a short window (45 s) every 10 minutes at most, and as soon as a load starts to want the sun, to measure the real surplus, share it, and limit again if the conditions still hold. With a number in % only what the waiting load needs is released.
- **Probing loads** (follow mode): the curtailment is estimated as the solar forecast, corrected with a factor learned against the real production in the hours without a limit, less the PV power. It is offered to the loads with a ramp: if it covers the next load, the load is switched on and, after the settle time, the grid is checked; if it imports more than the tolerance, the offer is withdrawn (the load goes off respecting its minimum on time, a regulable load is cut) and the next probe waits 5 minutes, doubling up to 1 hour.
- **Safety release**: a limit SolarSplit set is released, and logged with its cause, when the integration is unloaded or disabled, Home Assistant stops, the grid or the price is unknown for longer than the stale data timeout, the master switch goes off, or the actuator fails (a missing or unavailable entity, a service error, a switch or number that does not hold what was written). After a failure nothing is limited for 5 minutes and a repair issue shows the error. Shadow mode never touches the actuator and says what it would do (`would_limit`).
- **New entities** (with a mode chosen, or an export-limited entity set): select **Export** (`auto`, `limited`, `free`; manage mode), binary sensor **Export limited** (attributes `reason`, `phase`, `would_limit`, `limit_percent`), sensor **Export limit reason** (`price`, `manual`, `follow`, `none`), sensor **Estimated curtailment** (W; attributes `possible`, `forecast_factor`, `offered`, `retry_at`) and sensor **Curtailed energy today** (kWh, with `average_7d`).
- **Curtailment in the metrics**: the part of the curtailed energy a managed load could have taken counts as avoidable spill; the rest does not. `solarsplit/day` adds `export_limited` and `curtailed` (W) to every slot, `curtailed` to the summaries, and the new entities to `entities`.
- **Card**: an **Export limited** chip in the full header and in the footer sentence, with the reason; a new figure, `curtailed`, offered in the editor; the limited stretches shaded in the curve and the strip, with the estimated curtailment drawn over the surplus and listed in the tooltip.
- **Recipes by inverter brand** in the documentation, each marked as tested or community/untested: Fronius GEN24 and SnapINverter over Modbus TCP (tested), SolarEdge, GoodWe, Sigenergy, Solax, Huawei and OpenDTU/Hoymiles.
- A repair issue when follow mode has no PV power sensor or no solar forecast: without them it cannot estimate, and the loop only pauses as before.

### Changed

- **The *Zero-injection mode entity* is now the *Export-limited entity***, in the new **Export control** step of **Configure** instead of the general settings. The entity that was set is kept, and it does the same in the `off` mode.
- The state `zero_injection` of the **Mode** sensor is shown as "Export limited", and the reason `mode_unknown` as "Export-limited entity unknown". The codes do not change.
- **Configure** has two steps: the general settings, then export control.

### Fixed

- The README no longer says that the loop probes loads while the zero-injection entity is on: until this version it only paused.

### When updating

- **Nothing changes until you choose a mode.** Export control is `off` after the update, and an installation with a zero-injection entity keeps pausing while it is on, as before. That entity is kept; you will find it in **Configure → Export control**.
- With that entity set, four entities appear (**Export limited**, **Export limit reason**, **Estimated curtailment**, **Curtailed energy today**). No existing entity or entity ID changes.
- To keep sharing while something else limits the export: choose `follow`, and make sure the **PV power sensor** and a **solar forecast** entry are set.
- To let SolarSplit limit the export: choose `manage`, an actuator and its entities (see the recipe of your inverter), and check the **Sell price sensor** is set. Try it first in shadow mode: **Export limited** stays off and its attribute `would_limit` says what it would do.
- Reload the browser (or the app) once so the dashboard loads the new card.

## 0.11.0 (2026-12-16)

SolarSplit gets its own Lovelace card: how well the surplus is being used, in the sections and styles you pick, all from a visual editor. The integration serves it and registers it by itself. Only showing is added: no decision changes.

### Added

- **Lovelace card `custom:solarsplit-card`** ([docs/card.md](docs/card.md)). The integration serves it at `/solarsplit/solarsplit-card.js` and adds it to the dashboard resources by itself (the resource goes away with the last entry): it is in the card picker as **SolarSplit**, with nothing to install. `type: custom:solarsplit-card` is the whole config of the default card.
- **Seven sections, each in several styles**, drawn in the order you choose:
  - header: `full`, `minimal`;
  - hero: `rings` (solar use, objectives met and no grid around the chosen figure), `gauge`, `curve` (the chosen figure, the grid power now and the curve of the day's surplus) and `number`;
  - surplus now: `bar`, `flow` (the surplus → a chip per load with its W → what is left);
  - loads: `bars`, `priorities`, `rings` (a small ring per load with an objective);
  - figures: `tiles`, `row`, `inline` (savings, avoidable spill, grid with sun, budget, solar used, production);
  - timeline: `strip` (what each stretch of the day went to) and `curve`;
  - footer: `sentence` (what SolarSplit is doing and why) and `last_decision`.
- **The curve of the day's surplus**, from 06:00 to 20:00 (widened to the hours with production): filled with what every load took, the avoidable spill hatched in amber, the grid in purple under the axis and a line at *now*.
- **Three presets**: `rings` (the default), `cockpit` and `river`; and `custom`, with your own list of sections.
- **Visual editor**: presets and styles with a miniature, sections reordered by dragging or with the arrow keys, hidden and added back with their options, the figure of the hero, the loads and the figures to show, theme (dark glass or the Home Assistant theme), today or the 7-day mean, language and animations. It writes the shortest YAML: a preset is one line.
- **Tooltips** on the curve and the strip, with the pointer, by touch and with the keyboard (arrow keys), announced to screen readers: time, production, grid and the W of every load.
- **Taps**: a load opens the more-info dialog of its state sensor, the hero the one of its figure (the day score by default), a figure its own sensor.
- **Motion**, none of it with `animations: false` or when the browser asks for reduced motion: the sections come in, the rings and the gauge are drawn, the curve is revealed from left to right the first time, values change smoothly, and a load that has just changed is marked for a moment.
- English and Spanish, numbers and hours in the format of the language and the user profile. Works from Chromium 80 on (old wall tablets), with no fonts or files from elsewhere.

### Changed

- **`solarsplit/day` says where everything is.** The command takes an optional `entry_id` and also returns `title`, `entities` (the entity ID of every entity of the loop, by key) and `managed_loads` (each load with its entity IDs by key), so a card finds all it reads from the entry alone, whatever the entities are called or the language they were named in. What it already returned is unchanged. New `solarsplit/entries` command: the loaded entries.
- ***Last decision* keeps the last switch** in the attributes `last_action`, `last_load`, `last_reason`, `last_time` and `last_shadow`, saved across restarts. Its state still goes back to `none` a cycle later.
- ***Available budget* says what the grid reads**: attributes `grid_import` and `grid_export`, the smoothed grid reading the budget comes from, in W (none while it is missing or frozen).

### Fixed

- **Objectives met: a load that was handed over still counts.** A load that did its hours and then stopped being SolarSplit's (its **Manage** switch off, or manual) before its deadline was left out of *Objectives met*, as if it had no objective. A load now counts, with what it has done, if it was managed at some moment with solar production today; only one that never was is left out. An objective closed at its deadline keeps whether it counted.
- A regression test now covers a real handover in which the load was switched off 19 s before its **Manage** switch came back: it is not taken for an external switch-off, and the load is not blocked.

### When updating

- Nothing to configure. No setting, entity or entity ID changes; two sensors gain attributes.
- **The card is ready to use**: after restarting Home Assistant, reload the browser (or the app) once so the dashboard loads the new resource, then add the **SolarSplit** card.
- If you installed the preview of the card: it is the same card and your YAML stays valid. The styles that were shown as *Coming soon* are drawn now, the `river` preset no longer falls back to `rings`, and the `cockpit` preset shows its timeline strip. Reload the browser to get the new bundle.
- *Objectives met* and *Day score* can change today for a load that was handed over after doing part of its objective: it counts now. Days already in the history keep their values.

## 0.10.1 (2026-12-15)

The metrics of 0.10.0 scored a day with a load blocked from morning to evening at about 99 %. A block is SolarSplit's own protection, so what it costs now counts against it. Also fixed: the loop's memory was not being written while Home Assistant ran.

### Changed

- **A blocked load counts as SolarSplit's failure.** The export a load `blocked` by an external switch-off (reason `switched_off`: a relay load something else switched off, or a regulable load whose switch is off) could have taken is now part of `spill_avoidable`, with the same room and thresholds as any other load. `spill_while_blocked` stays as an attribute and is now the part of the avoidable spill that is due to a block, not an amount apart.
- **A blocked load counts in *Objectives met*** with what it has done (`counted: true`), and its breakdown has the new field `blocked: true`. Only the user's own choices leave a load out, of the spill and of the objectives: its **Manage** switch off (`unmanaged`), manual mode (`manual`, now whether it was switched on or off), out of season (`out_of_season`), air conditioning nobody asked for, and the master switch off (`paused`, new). The value `switched_off` of `excluded` is gone.
- **No score before the first sun.** *Day score* is `unknown` until the day's first cycle with solar production. So is *Objectives met*, except for a load with minimum hours that has already done some (from the grid before dawn), which counts from then on.
- **A day without solar production is not kept**: a day with no cycle with solar production does not enter the history of the last 7 days nor the 7-day averages.
- The real day in `docs/metrics.md` (14 December, a pool pump blocked all day) is worked out again: avoidable spill ≈ 1.9 kWh, *Solar use* ≈ 49 %, the pump at 0 % of its objective, *Day score* ≈ 29 % with the pump as the only objective. With 0.10.0 it was about 99 %.
- The `solarsplit/day` websocket command keeps its format; the objectives in `summary` have the new `blocked` field.

### Fixed

- **The loop's memory is really saved.** It was asked to be written every 5-second cycle with a 10-second delay, and each request put the pending write off again, so while Home Assistant ran it was never written: only a clean stop or a reload saved it, and a power cut or a crash lost the hours on today, the blocks, the learned powers and what SolarSplit had switched. Now it is written at once when something that matters changes (a load switches on or off, a block starts or ends, a request, a maximum reached, an objective, **Manage**, the master switch, the day change), every 5 minutes while anything else changed, on unload and when Home Assistant stops. Nothing is written while nothing changes.
- The metrics file did not have that problem (it was asked for once per 5-minute slot), but it is now also skipped when nothing changed, and written without a delay as each slot closes, at the day change, on unload and when Home Assistant stops.

### When updating

- Nothing to configure. No setting, entity or entity ID changes.
- Today's figures may change after the update: if a load was blocked today, the export it could have taken from now on counts as avoidable, and the load counts in *Objectives met*, so *Solar use*, *Objectives met* and *Day score* can drop. What was added up before the update is not recalculated, and the days already in the history keep their values.
- *Day score* and *Objectives met* are `unknown` at night until the first solar production: cards and automations that read them should expect it.

## 0.10.0 (2026-12-15)

SolarSplit now measures how well it does its job: how much solar energy the managed loads took, how much was exported that they could have taken, and whether every load got what it needed. Only measuring is added: no decision changes.

### Added

- **Metrics of the day** (`docs/metrics.md`). Every cycle with solar production, outside a maintenance window, adds up:
  - `solar_used`: solar energy the managed loads took. The grid import is charged to them first: max(0, their power − import).
  - `grid_with_sun`: grid energy they took while the sun was out: min(import, their power).
  - `spill_avoidable`: energy exported while a managed load had room for it and SolarSplit's own settings held it: a switch-on delay, a minimum off time, the settle time, *Do not skip*, no budget while the export really covered it, or a regulable load that was not saturated and below its maximum. Export up to the safety margin never counts.
  - `spill_while_blocked`: energy exported that a load blocked by an external switch-off could have taken. Not avoidable, counted apart.
  - `spill_total`, `production` (with a PV sensor) and `savings` (`solar_used` at the buy price less the sell price of each moment).
  - Export with a load manual, not managed, unavailable, outside its automatic mode, with its target reached, not eligible, out of season, not requested or saturated (the heater's thermostat cut), and in zero injection, is not avoidable.
- **Seven sensors** on the SolarSplit device: *Solar used today*, *Avoidable spill today* and *Grid with sun today* (kWh, totals that start again at local midnight), *Solar use* (%), *Objectives met* (%), *Day score* (%) and, only with a buy price sensor, *Savings today*. Attributes: the 7-day average of each percentage, `spill_total`, `spill_while_blocked`, `production`, the breakdown per load (solar kWh and its objective) and the last 7 days. The large ones (`loads`, `history`) are not recorded in the database.
- **Objectives met**: the mean of the loads with an objective today. Minimum hours: hours done ÷ minimum, final once the deadline has passed. On-demand loads: time requested and on ÷ time requested, with sun. A load with a source of urgency (its urgency entity, or TankWise in cooperative mode): the share of the time with sun out of urgency. A load that is not managed, was switched off by someone else or is out of season does not count; with no load that counts the sensor is `unknown`, not 100 %.
- **Day score**: the weighted mean of *Solar use* and *Objectives met*. New settings **Day score: weight of the solar use** (60) and **Day score: weight of the objectives met** (40). When one of the two percentages is unknown, the other is the whole score.
- **The line of the day**, for a future dashboard card: the day in 5-minute slots (production, export, import, the power of every load, avoidable spill), for today and the last day before it, served by the websocket command `solarsplit/day` (`entry_id`, optional `date`). It also returns that day's summary and the entity IDs of the metric sensors.
- The totals of the day, the last 7 days and the line are saved every 5 minutes and when Home Assistant stops, in their own file, and survive a restart. A day that ended while Home Assistant was stopped is closed at the next start.
- The diagnostics include today's metrics and the last 7 days.

### Changed

- Nothing in how the surplus is shared: the priorities, the cooperative mode with TankWise and the coordination protocol are untouched. The metrics read what a cycle measured and decided after it has acted; if measuring fails, the error is logged once and the loop carries on.
- The integration now declares Home Assistant's `websocket_api` as a dependency (it is part of every installation).

### Fixed

- Nothing.

### When updating

- Nothing to configure. The new sensors appear by themselves and start from zero on the day of the update; the 7-day averages fill in over the next days.
- The two weights of the *Day score* are optional (*Configure*, at the end of the form): 60 and 40 by default.
- *Savings today* only appears if a buy price sensor is set.
- In shadow mode the avoidable spill also counts what SolarSplit would have switched on and did not: it shows what leaving shadow mode would recover.
- The settings, the memory and the entities are kept.

## 0.9.2 (2026-12-14)

A load is no longer blocked by a switch-off that happened while it was not managed, and an external switch-off block now ends with the day and is reported.

### Added

- **The external switch-off block ends at the day change.** A relay load blocked with reason `switched_off` is managed normally again when its next day starts (the *Day start* of its daily objective, midnight by default), its daily minimum and grid fill included. Until now the block lasted until the load was on again or **Manage** was switched off and on, so a load with a daily objective could miss it for days. Within the same day the block holds exactly as before.
- New load setting **Clear external-off block at day change** (on by default), in the section *Manual control, season and urgency*. Off: the block is kept across days, as in 0.9.1.
- **A repair issue while a load is blocked.** When a relay load becomes `switched_off`, a repair issue (warning) names the load, since when it is blocked, when the block ends and how to unblock it by hand (switch **Manage** off and on). It goes away by itself when the block ends: at the day change, when the load is on again, when it is included again, or when Manage is switched off.
- The **State** sensor of a relay load has two new attributes: `blocked_since` and `blocked_until` (empty while it is not blocked; `blocked_until` also when the block is kept across days).
- After a restart the block, its end and the repair issue are restored. If the load's day changed while Home Assistant was stopped, the block ends at the start. A block saved by an earlier version counts from the load's last change.

### Fixed

- **A switch-off while Manage was off blocked the load.** Real case: an automation switched **Manage** off and ran a 530 W pool pump for 30 minutes; when it finished it switched the pump off and Manage back on in the same instant. Including the load again reset what SolarSplit had ordered, but not the last state it had seen (on), so the next cycle took the switch-off as an external one. The pump was `blocked` with reason `switched_off` for the whole next day: 0 of its 2 h minimum, no plan and no grid fill at its deadline, on a day with 17 kWh of production and 6.4 kWh exported. Now:
  - Including a load again (the **Manage** switch, or *Manage again automatically*) adopts the state it has at that moment, and the first state a cycle can read if it could not be read then. A load that is on is adopted as on, not as switched on by hand, and its run still counts in its hours.
  - A switch-off that happened before Manage came back, or within 10 seconds after (the same handover in the other order), is never an external switch-off.
  - A switch-off while the load is not managed is not recorded as external, also when it is first seen after a restart.
- The detection for a load that is managed stays as it was: something else switches it off and it is `blocked` with reason `switched_off` at once.

### When updating

- Nothing to configure. The new setting is on for every load; switch it off in a load whose external switch-off must hold until someone acts (it is then kept across days, as before).
- A load that is blocked by an external switch-off from a previous day is unblocked when this version starts. A load blocked today keeps its block until the day change, and its repair issue appears.
- A safety device that must keep a load off for more than a day should not rely on this block: with the setting on, SolarSplit may switch the load on again the next day.
- The settings, the memory and the entities are kept.

## 0.9.1 (2026-12-12)

In cooperative mode TankWise now says whether the tank takes heat, so the water heater gets its place back from a grid-feed load as soon as its thermostat closes again.

### Added

- **The saturation of the water heater comes from TankWise in cooperative mode.** TankWise 0.20.1 adds two optional fields to the `capacity_now` message of the coordination protocol (`docs/coordination-protocol.md`): `accepts_heat` (whether the tank takes heat if it is offered power now) and `heater_w` (the learned power of its element). For the regulable load on TankWise's heater:
  - `accepts_heat` false (thermostat open, tank at its cut-off temperature): the heater is saturated at once and nothing is reserved for it, with no need to see the surplus exported first.
  - `accepts_heat` true: the heater is not saturated and claims up to its limit even while it draws 0 W. A grid-feed load behind it that was using the surplus sees that reserve as import in its virtual grid in the next cycle, goes down, and the diverter finds the surplus.
  - TankWise does not see the thermostat itself, so it may say the tank takes heat when it does not. If the heater then leaves the surplus (more than 150 W exported for a minute while it draws well below its limit) it counts as saturated, for 10 minutes at most; after that it is offered the surplus again.
  - `heater_w`, when it is below the heater's limit, is the most the heater is taken to draw: nothing more is reserved for it, and drawing that much is not "below its limit".

### Changed

- **The 50 W rule of 0.9.0 is only the fallback now.** In 0.9.0, while the heater drew 50 W or less, what a grid-feed load behind it drew counted as surplus the heater had left, so the heater stayed saturated. That broke the priority when the thermostat closed again: the diverter found no export, and the heater did not get its place back until it happened to draw more than 50 W or TankWise became urgent. With `accepts_heat` from TankWise the rule is not used. Without it (no TankWise, cooperative mode off, an older TankWise, no tank temperature, a session in `degraded`) the detection of 0.9.0 stays as it was, the rule included, and the README documents its limitation.
- In cooperative mode `max_w` 0 of `capacity_now` only marks the heater saturated when TankWise does not send `accepts_heat`. TankWise in its mode Off sends `max_w` 0 with a tank that may still take heat.

### Fixed

- No fixes in this version.

### When updating

- Nothing to configure: no new settings, and the settings, the memory and the entities are kept.
- Update TankWise to 0.20.1 too. With an older TankWise, SolarSplit 0.9.1 works as 0.9.0; an older SolarSplit ignores the new fields of TankWise 0.20.1.
- Without TankWise, or with cooperative mode off, nothing changes.

## 0.9.0 (2026-12-12)

A third type of load, for devices that regulate themselves from the grid power they are given: an EV charger that follows the surplus.

### Added

- **New load type *Regulable via grid feed*.** For a device that reads the grid power from an MQTT topic and regulates itself with it, such as an OpenEVSE charger in its *Grid excess* mode. Fed with the real grid it competes with the other loads for the same surplus, and the first to react takes it. SolarSplit now publishes a **virtual grid** to that topic every cycle, in W (positive: import, negative: export): the real grid plus what the loads ahead of it in the priority order still claim and do not draw yet. The device only sees the surplus that is its own, and keeps applying its own minimum, maximum, smoothing and minimum charge time. SolarSplit never switches it.
- The reserve comes from the same priority walk that decides everything else: a regulable load ahead that is not saturated reserves what it could still take up to its limit; a relay load ahead that is off and about to be switched on (for example the pool pump during its switch-on delay) reserves its power; a load that is already on, saturated or not going to run reserves nothing. The urgency priority and the priority until the minimum count as for any load.
- For the loads behind it: while it draws nothing and what is left is under its minimum power to start, nothing is kept for it. Otherwise it keeps what it draws and what it could still take up to its maximum, like a regulable load that is not saturated. When it leaves what it is offered for 3 minutes (a full battery, a car that limits itself, no car) it is saturated and the loads behind it get the rest.
- New load settings, in the section *Load regulable via grid feed*: *MQTT topic of the virtual grid*, *Retain* (off), *Publication interval* (5 s, never faster than the cycle), *Minimum current* (6 A) or *Minimum power to start*, *Maximum current* (16 A) or *Maximum power*, *Voltage* (230 V) and *Voltage sensor*, and *Availability entity* with its *Available state* (`on`): for example, the car is plugged in and the charger is in its eco mode. The power sensor is required; the entity and the nominal power are not used. The urgency entity and priority work as in the other loads.
- The real grid is published, with nothing reserved, while the load is not available, **Manage** is off, there is no solar production (a charge scheduled at night is the charger's own business), the loop is paused, or a maintenance window is in force. **Nothing is published** while the grid reading is unknown or frozen (the device's own watchdog takes over; a made-up value is never published), in shadow mode, and once the integration is unloaded.
- Without Home Assistant's MQTT integration the load is `unavailable` and a repair issue says so; it goes away by itself.
- The load's *State* sensor is `on` while it draws power and has the new attributes `grid`, `reserve_ahead`, `reserve_loads`, `virtual_grid`, `publishing`, `min_start_power`, `available` and `saturated`. New reasons `grid_feed` (nothing reserved ahead of it) and `grid_feed_reserved`.
- README: the new section [Grid-feed loads](README.md#grid-feed-loads) with an OpenEVSE example, and [Priority order](README.md#priority-order): the urgency priority, the priority until the minimum, the normal priority and the ties (on a tie, the urgent load goes first).

### Changed

- **A water heater stays saturated when a grid-feed load uses the surplus it left.** A regulable load whose thermostat has cut is seen in the surplus that is still exported. With a grid-feed load behind it that surplus is no longer exported once the load takes it, so while the heater draws nothing (50 W or less) what the grid-feed load draws counts as surplus the heater left. As soon as the heater draws again it is first again. Without a grid-feed load nothing changes.
- In the load form *Entity* and *Nominal power* are no longer marked as required, because a grid-feed load has neither; they are still required for relay and regulable loads, and the form says so when one is missing.

### Fixed

- No fixes in this version.

### When updating

- No migration: the settings, the memory and the entities of the existing loads are kept, and nothing changes until you add a load of the new type.
- To hand an EV charger over: add a load of the type *Regulable via grid feed* with the topic the charger reads, its power sensor, its minimum and maximum currents and, better, an availability entity. Home Assistant's MQTT integration must be set up.
- **Disable the automation that published the grid power to the charger's topic.** Two publishers would feed the charger the real grid and the virtual one in turns. Do it when you leave shadow mode: in shadow mode SolarSplit publishes nothing, so keep the automation until then.
- Leave the charger's own settings as they are (minimum current, smoothing, minimum charge time), and check that its watchdog is on: SolarSplit stops publishing when the grid reading is unknown.

## 0.8.0 (2026-12-07)

Three fixes from days of real use without shadow mode.

- **Backup grid sensor.** New optional settings *Backup grid sensor* and *Sign of the backup grid sensor*: one signed sensor of another meter, with its own sign. While the main grid reading is unavailable, unknown or frozen (not reported within the stale data timeout) SolarSplit reads the backup one, and goes back to the main sensors as soon as they report again. The grid is unknown (`grid_unknown`) only when both fail, and then nothing changes from before. After every change of sensor the smoothing starts again and no load is switched on or off for one smoothing window (new reason `source_change`); the switch-on and switch-off delays start again too. New diagnostic sensor *Grid source* (`primary`, `backup` or `none`) with the attribute `backup_switches_today`.
- **No decision during maintenance.** Until now the maintenance window only stopped the learning: decisions went on, so a load could be switched while its device was being updated (a pool pump was switched on two minutes into the update script, its switch-on delay met with the script already running). Now, from the first cycle that sees the *Maintenance entity* on and until its margin ends, no load is switched on or off, whatever the cause (surplus, lack of it, grid fill, a daily objective, the season, the global condition): the loads stay as they are, with the new reason `maintenance`. The delays in progress are reset and must be met again afterwards. A minimum still missing stays pending and is planned again. A window opened only by a device that went unavailable or restarted still stops the learning but not the decisions. The *Maintenance in progress* sensor has a new attribute `blocking`. The limit of a regulable load is still written.
- **The mode no longer changes on one odd reading.** A PV sensor that read 24 W for one cycle, between readings of about 190 W, put the loop in `no_solar` for 5 s, and the loads' reasons with it. Two new settings: *Delay to detect solar production* (120 s) and *Delay to detect no solar production* (300 s). The reading must hold for that long, without a break, before the mode changes; an unknown reading counts as no production but must last as long. Leaving `no_solar` is quicker than entering it: with production the loads are managed again, and a wrong `no_solar` is the one that leaves loads unmanaged. The first reading after a start is taken as it is. Tested on a real cloudy dawn and dusk: the mode changes once in each.
- **Assigned power without noise.** The *Assigned power* sensor added what every managed load drew, also the loads that were off, so a meter reading a fraction of a watt at rest made it jump between 0 and 1 W. A load that is off adds nothing now; the value is in whole watts, and a change of less than 5 W is not published (going back to 0 W always is). The budget is worked out as before.

### When updating

Nothing changes until you set it up, except that the mode now waits for the solar delays and that the maintenance entity, if you have one, stops the switching. To use the backup: choose the *Backup grid sensor* and its sign in the integration's options, and watch *Grid source* for a few days. The entities and the memory are kept; the *Grid source* sensor is added.

## 0.7.0 (2026-12-06)

- **Cooperative mode with TankWise, phase 3: the data messages.** In a cooperative session SolarSplit and TankWise now exchange the data messages defined in [docs/coordination-protocol.md](docs/coordination-protocol.md). Both announce them in their hello and only send them to a peer that announced them, so a TankWise of the previous version gets none.
- SolarSplit sends `solar_state` (production, mode, shadow), `power_margin` (import left before the contracted power less the margin, and the grid fill), `solar_allocation` (only with solar production: the sun the water heater takes now, the kWh it took today and its place in the priority walk) and `surplus_forecast` (the expected surplus of every hour until the end of tomorrow, the reserve and the reserve if the heater were not urgent). **TankWise plans with this reserve instead of reading the *Reserved surplus* sensor.**
- **TankWise's urgency replaces the urgency entity.** In a cooperative session the water heater's urgency comes from TankWise's `urgency` message: `critical` gives it its urgency priority (as *Plan at risk* does alone), `none` and `soon` keep its normal place. Until the first message arrives, the urgency entity stands in.
- **A full tank lets the loads behind the heater have the sun at once.** When TankWise says the heater can take nothing (`capacity_now` with 0 W: the thermostat has cut or the tank is full), the heater counts as saturated without waiting the saturation time, so a load behind it starts as soon as the surplus is there.
- The heater those messages apply to is the regulable load whose regulator entities (or their device) TankWise announced.
- **New load option *Before urgent loads while requested*** (on-demand loads, in *Manual control, season and urgency*), off by default. While someone has the load switched on, it goes ahead of an urgent load with the same priority; without it the urgent load wins the tie, as before. For example, an air conditioner someone switched on keeps the sun even when the water heater is urgent with the same priority.
- **Alone, or outside a cooperative session, nothing changes.** With only SolarSplit installed, with cooperative mode off on a side, or when TankWise goes silent (`degraded`), SolarSplit drops TankWise's data and decides as in independent mode: the urgency entity and the saturation seen in the surplus. SolarSplit still writes the heater's limit in every state; handing it over to TankWise is phase 4.
- The *Coordination* sensor has a new attribute `data_received` (when each message last arrived); the diagnostics show the payloads sent and received.

### When updating

Nothing to do: the settings and the entities do not change, and the new load option is off. Update TankWise to 0.19.0 too so that the data messages flow; with an older TankWise the session works as in 0.6.0. The *Reserved surplus* sensor stays: TankWise uses it when the session is not cooperative.

## 0.6.0 (2026-12-03)

- **Cooperative mode with TankWise, phases 1 and 2.** The contract between the two integrations is the new [docs/coordination-protocol.md](docs/coordination-protocol.md), the same file in both repositories: detection, the `energy_coordination` events on the Home Assistant bus, the hello with the protocol version (1), the heartbeat every 60 s, the mode states and the behaviour in every situation, and the data messages of the next phases (defined, not implemented).
- SolarSplit detects a loaded TankWise entry that manages the same water heater (an entity of a regulable load's regulator in common, or entities of the same regulator device), greets it and sends it a heartbeat every 60 s. Without a heartbeat for 5 minutes the mode is `degraded` and SolarSplit goes on alone; a reload or a restart of either one recovers by itself. With only SolarSplit installed nothing is sent and the mode stays `independent`.
- New option *Cooperative mode with TankWise*, off by default. When TankWise is found on the same water heater, a repair notice says it can be enabled; it is never enabled by itself. With no protocol version in common, another repair issue asks to update them.
- New diagnostic sensor *Coordination* on the SolarSplit device: `independent`, `proposed`, `cooperative` or `degraded`, with the agreed version, the time of the last heartbeat received and the last message as attributes; also in the diagnostics.
- In this version cooperative mode only knows whether TankWise is there and healthy: no allocation or planning decision changes, and the *Reserved surplus* sensor works as before. A test checks the split of the surplus and the limit written in every state.

### When updating

Nothing to do: the settings, the memory and the existing entities do not change; the *Coordination* sensor is added and cooperative mode stays off until you enable it.

## 0.5.2

- **Priority until the minimum in any hour with surplus.** While a load's minimum is missing it now uses its priority until the minimum whenever there is surplus for it, not only in the hours the plan chose: using the sun always means less grid later. The plan only decides the hours of grid fill. Once the minimum is met the load is back to its normal priority (behind the water heater, which then goes first until it is saturated). An urgent load still goes first.
- **The plan no longer ranks sunny hours by their sell price.** Sunny hours come first, in time order (the first ones are those the load will really use), then the hours that need the grid: the preferred window first, then by the cost of their grid part. The sell price only prices the published cost. Before, a sunny hour could lose to a cheap grid hour because its sun was worth more exported.
- **New sensor *Reserved surplus*** (W) on the SolarSplit device: the surplus the loads ahead of the water heater (the first regulable load) count on in the current hour, from their plans. Attributes `hours` (W per local hour start, today and tomorrow), `loads` (the loads that reserve in each hour), `reference_load`, `reference_urgent` and `hours_if_not_urgent` (the same as if the heater were not urgent: TankWise plans with it, so its request for priority does not undo its own reason). 0 W once the minimum is met or while the heater is urgent. TankWise reads it so it does not plan with sun the heater will not get. The format is documented in the README and `docs/design.md`.
- New tests for the split between a relay load and a regulable one in closed loop (`tests/test_split.py`): 2500 W, 1200 W and 400 W of surplus, a drop from 1200 to 400 W, the minimum met and the heater urgent.
- New `docs/design.md`.

### When updating

Nothing to do: the settings, the memory and the entities do not change; the *Reserved surplus* sensor is added. A pump with a minimum and *Priority until the minimum* may now start earlier in the day, with the first surplus.

## 0.5.1

- **The label is "Surplus management" on new installations.** SolarSplit now saves the ID of the label it gives its entities and finds it by that ID, so a renamed label keeps being used. An installation updated from 0.5.0 or earlier saved no ID: it adopts the label it already had ("Gestión de excedentes", found by its ID), and no new label is created.

## 0.5.0

- **Relay loads ahead no longer limit a regulable load.** Only a self-regulating load ahead of it (a variable load, or another regulable one) that draws power does. A relay load ahead, such as a pool pump, already switches on with the surplus the regulable load draws, and the device gives way within seconds when it starts; the limit only held the regulable load back meanwhile, with the surplus exported. In the replay of a cloudy spell the limit is never written: 0 Wh lost to it (25 Wh with 0.4.1, 51 Wh with 0.4.0) and 0 writes (55).
- **The whole surplus is smoothed.** The grid readings and each load's consumption are sampled together every cycle and averaged over the smoothing window, and the budget uses both averages. Before, the smoothed grid was added to each load's power now: a jumpy meter (a diverter's sigma-delta output) made the budget jump by hundreds of watts, and a relay load ahead kept fitting and not fitting. In the replay the pool pump's reason changes 16 times instead of 27.
- **A regulable load's limit rises without waiting.** The *minimum time between writes* only applies to lowering the limit now (renamed *Minimum time before lowering the limit again*). A rise is written in the same cycle while surplus is exported now (the latest grid reading, not the smoothed one), because then the limit is what holds the load back; a saturated load (a thermostat cut) still waits. Before, a diverter limited by a load ahead stayed held back up to 45 s after the sun came back, with the surplus exported. A new test replays that cloudy day (`tests/test_replay.py`): the surplus lost to the limit drops from 51 to 25 Wh in under an hour, and the longest hold from 45 to 40 s; the limit still follows the smoothed surplus, so it can take several cycles to reach the top.
- Docs: for the limit entity, a diverter's external limit that is not saved to flash and expires by itself is better than its maximum power.

## 0.4.1

- The project moves to a new repository, github.com/horizonteroot/ha-solarsplit, with its history starting here. The integration is the same: the domain (`solarsplit`), the settings, the loads, the stored memory, the entities and their unique IDs do not change, so an installation of 0.4.x carries on as it was.
- New compatibility test: a config entry with its loads and the memory saved by 0.4.0 load unchanged, with no migration, the same entities and nothing learned lost.

## 0.4.0

- **Maintenance window.** New options *Maintenance entity* (a script, input boolean, binary sensor or switch that is on while devices are updated, such as the script that updates every ESPHome device; a script is on while it runs) and *Margin after maintenance* (10 min). While the entity is on and for the margin after it, SolarSplit does not learn from the readings: no base load or surplus per hour, no power from a circuit's jumps (a jump whose window touches the maintenance window is discarded) and no saturation of regulable loads. Without an entity, a device of a load (the device of any entity of the load, found in the device registry) that goes unavailable and comes back within 15 minutes, or restarts (its uptime sensor goes back, or its boot time forward), opens the same window; a device unavailable for longer is an outage, handled as unknown data. Safety decisions do not change (the stale data timeout still applies). New binary sensor *Maintenance in progress* (attributes `source`, `until`, `devices`), and a `maintenance` attribute on *Last decision* and on the plan.
- The hours of a load whose entity is unavailable are not counted as on: a run is not counted while its state is unknown.

## 0.3.0 (unreleased)

- **Daily objective with a minimum and a deadline** (relay loads, such as the pool pump). The *Daily target* section becomes *Daily objective*: minimum hours (fixed or from an entity), maximum hours used only with surplus (the former target, same keys), day start (00:00 by default, so an objective can count from the evening to the next morning), deadline (fixed, from an `input_datetime`, `time` or timestamp sensor, or the end of the day), *Priority until the minimum*, a preferred window and the hours done sensor. The hours count from the day start.
- **Grid fill at the lowest cost.** New global settings: buy and sell price sensors (attributes `price_00h`…`price_23h`, and `price_next_day_HHh` when published; otherwise today's same hour is the estimate), contracted power and grid fill margin. SolarSplit learns the expected surplus of every hour (median of the last 7 days) and, every hour and when prices change, plans each load whose minimum is missing: hours with enough expected surplus first, then the cheapest grid hours before the deadline (the preferred window first), costing the surplus part of an hour at the sell price and the rest at the buy price. In a planned grid hour the load is switched on without surplus (reason `grid_fill`; `grid_fill_no_price` when there are no prices and the last hours before the deadline are used), with no switch-on delay and respecting its minimum off time. Its power is not counted as surplus. Loads in grid fill stay under the contracted power less the margin, in the plan and live (reason `grid_limit`); with it unknown, one load at a time. In shadow mode the plan is only published.
- **Without solar production surplus management does not apply** (mode `no_solar`). Production comes from an optional *Solar production entity* (unknown: no production) or else the PV sensor with a *Solar production threshold* (100 W) and 50 W of hysteresis. Without production SolarSplit switches nothing on by surplus, leaves alone the loads it did not switch on (on-demand requests, loads switched on by hand or by automations; reason `no_solar`), gives regulable loads their maximum back and writes nothing else; it still switches off the loads it switched on by surplus when the surplus is gone, and grid fill follows its plan. A load switched on by someone at night and still on when production returns is manual (with *Respect manual changes*). In shadow mode only loads that went on with production are assumed to be SolarSplit's.
- With solar forecast entries set, a plan made without the forecast after a start (it takes a few minutes to be available) is published as `provisional` and runs no grid fill, until the forecast arrives or for 15 minutes at most. Meanwhile the forecast is read every cycle, and the plan is made again as soon as it arrives.
- The plan ranks every hour before the deadline by its effective cost, sunny or not (a sunny hour costs what its sun would earn exported), the preferred window first: with sun all day it uses the hours when exporting is worth least, not the first ones. *Priority until the minimum* applies only in the hours the plan chose; in any other hour the load keeps its normal priority, so it does not get ahead of other loads to spend sun that is worth more exported.
- The State sensor shows `blocked` only for a load that could not start even with surplus (switched off by something else, a condition off or unknown, maximum reached, out of season, no request). A load off for lack of surplus (`no_budget`, `waiting_higher`, `grid_limit`) is `off`.
- **Solar forecast for the expected surplus.** Optional global *Solar forecast entries* (the Forecast.Solar entries, one per string, or any integration that gives the Energy dashboard a forecast), read through Home Assistant's energy platform and summed. The expected surplus of an hour is the forecast less the house's base load at that hour, learned (median of the last 7 days of PV + import − export − the power of every SolarSplit load, with the PV power sensor) or, before any history, the fixed *Base load* (400 W). Without a forecast, or for a day it does not cover, the surplus seen on the last days. The plan publishes its source (`surplus_source`: `forecast`, `learned` or `none`, and `source` on every hour).
- New per-load sensors for loads with a minimum: *Pending hours*, *Deadline* and *Estimated cost*, with the plan (hours, kWh, prices and cost of every planned hour) as an attribute.
- **Urgency**: optional per-load *Urgency entity* and *Urgency priority*. While the entity is on, the load uses the urgency priority instead of its normal one or the one until the minimum, and wins a tie. For the water heater: `binary_sensor.tankwise_plan_at_risk`, so the sun goes to hot water first when TankWise will not make it. The State sensor shows the `effective_priority`.
- **Saturation of regulable loads.** Until a regulable load is saturated it keeps, in the priority walk, what it could take up to its limit, so a relay load behind it does not start with that surplus. It is saturated after a minute with its new optional *Output entity* (%, the diverter's duty) at 99 % or more, or with surplus still exported while it draws well below its limit (a thermostat cut); then the loads behind it get what it does not use. State attribute `saturated`.

## 0.2.0 (unreleased)

- **Power learned from the circuit**: optional per-load *Circuit sensor* (the power of a circuit shared with other loads, such as an IoTaWatt channel). Each switch of the load, by SolarSplit or anyone else, measures the circuit's jump (mean of the 20 s before against 20–60 s after, skipping a compressor's start); a measurement is discarded if another load of the circuit switched in the window, or if the jump is below 50 W or above twice the nominal power. The last 10 valid measurements are kept in the store; from 3 on their mean replaces the nominal power, unless the load has its own power sensor. A climate load that is on counts at least its share of the circuit. New sensor *Learned power* (W) per load with a circuit sensor, with the number of measurements, the last one and whether it is in use.

- Translations of the attributes of *Last decision* (`load`, `reason` with every reason code, `budget`, `shadow`) and of each load's *State* (`power`, `limit`), in English and Spanish. A test checks that `strings.json`, `en.json` and `es.json` have the same keys and that every enum state, selector option, reason code, form field and entity has its text.

- Fix: the load form's sections came with an empty default, so the frontend sent them empty: their fields showed blank and editing a load cleared its optional entities (a regulable load could not be saved again). Sections are now required and without a default, like in Home Assistant core; the frontend fills them from their fields.
- Loads **only on demand** (*Manual control and season* section): a load switched on by anything but SolarSplit starts a request, and switched off by anything but SolarSplit ends it. With a request it is managed by priority (switched off without surplus, after its delays and minimum on time, and on again when the surplus returns; that switch-off keeps the request); without one it is never switched on (reason `waiting_request`) and its power is not reassigned. A climate gets back its HVAC mode, target temperature and fan mode from the request. Replaces *Respect manual changes* for that load. New binary sensor *Request active*; the request is kept in the store.
- **Manage again automatically**: with Manage switched off, it switches back on by itself when the load goes off or at a configurable local time (00:00 by default). With Manage off the load's power is not reassigned.
- **Season**: optional global *Season entity* (`input_select` or `select`) and per-load *Seasons* (its options; empty = all year). Out of season a load is not used (reason `out_of_season`) and, if SolarSplit switched it on, it is switched off without the switch-off delay, after its minimum on time; a regulable load gets its minimum. Combined with the usage condition: both must hold. An unusable season entity leaves the load as it is (`season_unknown`).

- Optional signed grid power sensor, instead of the export and import sensors, with a sign setting (export negative, the default, or positive). With one sensor, a reading not reported within the stale data timeout is unknown, whatever it reads; separate sensors keep their rule. The forms require one mode or the other.
- After a restart, before the first cycle, a regulable load outside its automatic mode whose limit SolarSplit had lowered (according to the saved memory) gets its maximum back, so a restart does not leave a manual heater boost held back. With unknown grid readings the maximum is also given back to regulable loads outside automatic mode or not managed. A limit already at its maximum is not written again.
- Shadow mode never writes a regulable load's limit, not to lower it nor to give it back: the check sits in the one function that writes it. A test covers every path (cycle, switches, unload, start).
- Docs: the water heater is a regulable load behind a diverter, with its configuration in the README; its safety cut (the Shelly) is independent of SolarSplit and is not implemented in it.
- Daily target per load, in a collapsible *Daily target* section: hours on today sensor (or SolarSplit's own count), target hours from an entity (`input_number`, `number` or `sensor`) or a fixed value. Once reached, the load is not eligible until the next day (reason `target_reached`) and is switched off after its minimum on time.
- New per-load sensor *Time on today* (h): SolarSplit's own count of the hours the load was on today, reset at local midnight, kept across restarts.
- New load type **Regulable** (for example a water heater behind a diverter), configured in a collapsible *Regulable load* section of the load form: power sensor, limit entity, mode entity and its automatic value, minimum and maximum limit, smallest change written (100 W) and minimum time between writes (30 s). In automatic mode its power counts in the budget and SolarSplit writes its limit: the maximum when nothing ahead of it uses the budget, otherwise what the loads ahead leave (reasons `full_power`, `limited`). In any other mode it is `external` and its power is grid power. SolarSplit never switches it; with its switch off it is blocked. The maximum is written back when SolarSplit stops limiting it (master switch, Manage, other mode, global condition, unload). The State sensor shows the limit as an attribute.
- Unknown data is never 0 W. A missing or frozen grid reading makes the cycle decide nothing and publish the reason `grid_unknown` (the budget becomes unknown; entities stay available). New setting *Stale data timeout* (20 s): a non-zero grid reading not reported for longer, or both grid sensors quiet at once, counts as unknown.
- An unknown zero-injection entity pauses the loop (`mode_unknown`); an unknown global or usage condition leaves its loads as they are (`global_unknown`, `condition_unknown`) instead of switching them off. A variable load whose power or regulation entity cannot be read is unavailable.
- A load switched off by something else (a safety cut, a person, an automation) is `blocked` with reason `switched_off` and SolarSplit never switches it back on, even without *Respect manual changes*, until it is on again or its Manage switch is turned off and on. Not detected in shadow mode.
- New brand: icon and README banner, with SVG sources in `images/`. The orange logos and `scripts/render_brand.py` are gone.

## 0.1.0 (unreleased)

- Loads as config subentries: add, edit and delete each load from the UI.
- Control loop (coordinator): reads the grid sensors, smooths them, builds every load's state, stores the engine's delay marks and, outside shadow mode, switches the chosen load (`switch`, `input_boolean` or `climate`).
- Shadow mode setting, on by default: the loop decides and publishes without switching anything.
- Entities: master switch, available budget, assigned power, mode and last decision; per load, a managed switch, state and reason sensors and a priority number.
- Manual changes: a load switched by someone else is left alone until it returns to the state SolarSplit set, or its Manage switch is turned on again.
- Diagnostics with the settings, the loads and the last cycle.
- Persistent memory (Home Assistant store): what SolarSplit switched, each load's last transition time, delay marks (dropped after a gap of more than 2 minutes), the master and Manage switches. After a reload or restart a load switched on by SolarSplit stays managed; one changed while Home Assistant was stopped becomes manual. Minimum on/off times use SolarSplit's own transition time, which survives restarts.
- Priority changes from the priority entity apply on the fly without reloading, and are stored in the load's subentry.
- Global condition off: loads switched on by SolarSplit that respect the condition are switched off (reason `global_shutdown`, no off delay, minimum on time respected). Manual loads, loads that ignore the condition and the master switch behave as before. In shadow mode the decision is only published.
- Every entity gets the label "Gestión de excedentes", created if missing.
- README: step-by-step install from `main` through a HACS custom repository and load setup, to try it in shadow mode.
- UI descriptions of the global condition and *Respect the global condition* explain the switch-off.
- Validate workflow runs ruff over the whole repository.
- Engine: unavailable loads and loads held by the global condition are left as they are, and their power is not reassigned.
- Requires Home Assistant 2025.6 or later.

## 0.0.2

- Engine: per-load switch-on and switch-off delays. The engine returns, per load, since when each condition holds (`on_since`, `off_since`); the caller stores the marks and passes them back. A delay not yet met yields the `on_delay` / `off_delay` reason.
- Brand assets (icon and logos) for the HACS brands check, rendered by `scripts/render_brand.py`.
- Validate workflow also runs ruff.

## 0.0.1

- Project skeleton: manifest, HACS metadata and Validate workflow.
- Config and options flows for the global settings (grid sensors, optional PV, zero-injection and global condition entities, loop tuning).
- Pure control engine (`engine.py`): budget, priority walk with skips and "no skip", on/off hysteresis, settle time, minimum on/off times, variable, manual and unmanaged loads. Not yet wired to Home Assistant.
