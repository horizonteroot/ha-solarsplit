# Export control

What SolarSplit does when the inverter must not export: when the limit is set, how the
surplus is still shared while it is in force, and what protects the installation if
something fails. Everything is set in **Settings → Devices & services → SolarSplit →
Configure**, second step (**Export control**).

Nothing in SolarSplit knows a brand of inverter. It limits and releases through plain
Home Assistant entities (a switch, two scripts or a number), and the [recipes](#recipes)
at the end say which ones to use for each brand.

- [The problem](#the-problem)
- [The three modes](#the-three-modes)
- [Actuators](#actuators)
- [When the export is limited](#when-the-export-is-limited)
- [Sharing while limited](#sharing-while-limited)
- [Safety](#safety)
- [Entities and metrics](#entities-and-metrics)
- [Settings](#settings)
- [Recipes](#recipes)

## The problem

With an hourly sell price, spring and summer middays often pay nothing for the energy
exported, or charge for it. The usual answer is zero injection: the inverter is told
not to export, and it lowers its production to what the house consumes.

A surplus manager reads the surplus at the grid meter. With the export limited there is
no export to read: the meter shows 0 W while the panels could give 3 kW more, at the
very hours with the most sun. Until 0.11 SolarSplit paused in that situation and left
every load as it was, so the inverter threw away energy the water heater or the pool
pump could have used.

Export control fixes both sides:

- the loads are filled **before** anything is limited, and only what nobody can take is
  held back;
- while the export is limited, SolarSplit keeps finding out how much sun there really
  is, and hands it out.

## The three modes

| Mode | Who limits | What SolarSplit does |
| --- | --- | --- |
| `off` (default) | Nobody, or something SolarSplit only watches | As before 0.12: with an *Export-limited entity* set, the loop pauses while it is on and leaves every load alone (mode `zero_injection`). Without one, nothing changes at all. |
| `follow` | Something else: an automation of yours, the inverter's own schedule, the retailer | It never touches the inverter. While the *Export-limited entity* is on it keeps sharing by [probing loads](#follow-probing-loads). |
| `manage` | SolarSplit | It decides when to limit, does it with the [actuator](#actuators) you choose, and [releases the export for a moment](#manage-release-to-measure) now and then to measure the real surplus. |

An installation that updates stays in `off`: nothing changes until a mode is chosen. The
*Export-limited entity* is the former *Zero-injection mode entity*: the one that was set
is kept, and it is now in the **Export control** step.

In `manage` mode the *Export-limited entity* is ignored: SolarSplit knows what it
ordered. It may even be the same entity as the actuator (after an update from 0.11, the
old zero-injection input boolean is often the switch you now let SolarSplit drive): the
loop does not pause when SolarSplit switches it on, and it is never taken for a limit
set by something else. **Configure** accepts it and only shows a notice that the entity
is not used; you can leave it or clear the field.

[Shadow mode](../README.md#shadow-mode) applies here too: in shadow mode SolarSplit
never touches the actuator. The **Export limited** binary sensor stays off and its
attribute `would_limit` says what it would have done.

## Actuators

Only for `manage` mode. Pick the one your inverter's integration offers:

| Actuator | Entities | To limit | To release |
| --- | --- | --- | --- |
| **Switch** | A `switch` or `input_boolean` that is on while limited | Turned on | Turned off |
| **Scripts** | Two `script` entities | The *script that limits* is run once | The *script that releases* is run once |
| **Number in W** | A `number` or `input_number` with the export limit in W | The *value while limited* is written (0 W by default) | The *value while free* is written (the maximum of the entity by default) |
| **Number in %** | A `number` or `input_number` with the production limit in % | Regulated in a closed loop, see below | The *maximum limit* is written (100 % by default) |

Only changes are written: SolarSplit does not repeat an order every cycle. After an
order it checks that a switch or a number holds what was written (a script cannot be
checked); if it does not, that is an actuator failure (see [Safety](#safety)).

Use the **Export** select to control the export by hand, not the actuator's own
entities: a switch turned off by hand while SolarSplit wants it on is taken for a
failing actuator.

### Number in %: the closed loop

Some inverters only take a limit of their production, as a percentage of their rated
power. Limiting the export then means moving that percentage all the time, so the
production follows the consumption. Every cycle while limited:

- error = net export − *export target* (0 W by default);
- inside the *dead band* (100 W) the limit is not moved;
- outside it, the limit moves by what the error asks for at the W each % is worth now
  (the PV power over the present limit; without a PV power sensor, a fifth of the
  maximum step), never by more than the *maximum step per cycle* (10 %), and always
  between the *minimum limit* and the *maximum limit*.

So when a load switches on and the grid starts to import, the limit goes up within a
cycle or two; when it switches off and the export grows, the limit comes down. A small
positive *export target* (for example 50 W) keeps the house from importing through the
oscillations of the loop.

## When the export is limited

In `manage` mode, with the **Export** select in `auto`, the export is limited only while
**all** of this holds:

1. **The sell price is below the threshold.** The price of this hour in the *Sell price
   sensor* is strictly below the *Sell price threshold* (0.00 per kWh by default: only
   negative prices). `manage` mode needs that sensor.
2. **What is exported is real leftover.** More than the *leftover export power* (300 W)
   has been exported for the *time with leftover export* (5 minutes) while **no managed
   load could take it**. Loads are filled first: as long as a load is waiting for its
   switch-on delay, its minimum off time or the load before it, the time does not
   count, and the engine keeps switching loads on as it always does.
3. **The condition entity allows it**, if one is set: while it is off, or cannot be
   read, the export is not limited.
4. **There is solar production.** On entering `no_solar` the export is released, and it
   is never limited at night.
5. The master switch is on, and the grid reading and the price are known.

When any of them stops holding, the export is released at once.

The select overrides the price:

| **Export** select | Effect |
| --- | --- |
| `auto` | The rules above. |
| `limited` | Limited at once, whatever the price and the condition entity say (reason `manual`). Still never without solar production, with the master switch off or with the grid unknown; the windows to measure go on. |
| `free` | Never limited. |

The choice is kept across restarts.

## Sharing while limited

### Manage: the curtailed power as budget

Loads first, curtailment after. With *Use curtailed power as budget* (on by default),
while the export is limited SolarSplit offers the engine, as surplus, the power it
estimates the inverter is holding back. With the export limited the grid reads about
0 W, so without this the budget would not see that sun and a load that is waiting
would stay off while its power is curtailed.

- **What is offered.** The possible production less the real one (the solar forecast,
  corrected with what the panels really give, less the PV power): it follows the sun
  as it grows under the limit, and it falls by itself when a load takes part of it,
  because the inverter then produces more. Without a PV power sensor or a forecast,
  what was exported when the limit was last set, less what the managed loads have
  taken since.
- **The engine decides as always.** The offer is added to the budget and nothing else
  changes: the priorities, the margins, the switch-on delay and the minimum times are
  the same as with real surplus. A load of 460 W needs 660 W on offer with the default
  margins, for the whole of its switch-on delay.
- **No loop.** The offer grows with a ramp (50 W per second), is never added to an
  export the grid still shows, and after a switch nothing is judged until the settle
  time has passed. If the grid then imports more than the *import tolerance*, the
  estimate was wrong: the offer is withdrawn at once, the engine sheds what the grid
  cannot feed with its own rules, and nothing is offered again for a wait that
  doubles every time (5 minutes, up to 1 hour), exactly as in `follow` mode.
- **With nothing waiting, nothing changes.** The offer only raises the budget: with no
  load to switch on, the limit, its releases to measure and what is curtailed are the
  same as without it.
- Nothing is offered during a release to measure: the grid shows the real surplus then.

The **Estimated curtailment** sensor shows the offer in its `offered` attribute, and
`retry_at` while it waits after an import. With the option off, the loads only get the
real surplus of the releases to measure, as before 0.13.1.

### Manage: release to measure

With an actuator, the simplest way to know the real surplus is to let it show for a
moment. While limited:

- every *release to measure every* (10 minutes), and earlier, as soon as a load **starts
  to want the sun** (a load that became eligible, a request that arrived, a thermostat
  that asked again; at most once every 2 minutes), SolarSplit releases the export;
- for the *length of a release to measure* (45 s) the inverter produces all it can and
  the grid meter shows the real surplus. The engine works as on any other day: it
  switches on what fits, with its delays and its minimum times;
- when the window ends, the export is limited again if the conditions still hold.
  While a load can still take what is exported (it is in its switch-on delay), the
  window is held open, for the *time with leftover export* more at most.

With a **number in W** or a switch the window releases everything. With a **number in
%** the loop only raises its target by what the first waiting load needs, so the
inverter gives just enough for it to switch on; and with no load waiting, no window is
opened at all.

While a window is open the **Export limited** binary sensor shows the phase
`measuring`. The energy exported in those windows is a few Wh per hour: 45 s every
10 minutes at 3 kW is about 0.2 kWh an hour at most, and it is what makes it possible
to use the rest.

A load that takes the sun raises the house's consumption, and an inverter that limits
its export (not its production) follows it by itself: nothing else is needed to keep
the load on after the window.

### Follow: probing loads

Without an actuator SolarSplit cannot make the surplus show, so it estimates it:

- **Possible production** = the solar forecast for this moment × a **forecast factor**.
  The factor is the real production over the forecast in the hours **without** a limit
  of the last 7 days (between 0.2 and 2; 1 until 0.5 kWh of forecast have been seen).
- **Estimated curtailment** = possible production − real PV power.

That estimate is offered to the engine as if it were surplus, growing by 50 W per
second, and the engine does what it always does with a surplus:

- if it covers the next load, the load is switched on, after its switch-on delay;
- a regulable load receives it as its limit, with that same ramp.

Then the grid is checked. If the inverter really was holding production back, it now
produces more and the grid stays near 0. If, once the *settle time* has passed, the
grid **imports more than the import tolerance**, the estimate was wrong: the offer is
withdrawn at once, so the engine switches the load off (respecting its minimum on
time) or cuts the limit of the regulable load, and nothing is offered again for
5 minutes. Every probe that ends in import doubles that wait, up to 1 hour; a probe
that settles without import ends the waits, and so does the end of the limit.

The **Estimated curtailment** sensor shows the estimate, with the possible production,
the factor, what is being offered and when the next probe will be (`retry_at`).

Follow mode needs the **PV power sensor** and at least one **solar forecast** entry.
Without them there is nothing to estimate with: the loop pauses while the export is
limited, as it did before, and a repair issue explains it.

[Grid-feed loads](../README.md#grid-feed-loads) are not probed: while the export is
limited in follow mode they are told the real grid, with nothing reserved.

### Cooperative mode with TankWise

Unchanged. The session, the messages and the diverter's handling are the same; while
the export is limited and SolarSplit keeps sharing, the water heater receives its
part as on any other day.

## Safety

SolarSplit never leaves the inverter limited with nobody watching it. A limit it set is
released, and the release is logged with its cause, when:

| Situation | Cause in the log |
| --- | --- |
| The integration is unloaded, reloaded, disabled or removed | `unload` |
| Home Assistant stops or restarts | `stop` |
| The grid reading is unknown or frozen for longer than the *stale data timeout* | `grid_unknown` |
| The sell price is unknown for longer than the *stale data timeout* (select in `auto`) | `price_unknown` |
| There is no solar production | `no_solar` |
| The master switch is turned off | `paused` |
| The actuator fails: its entity is missing or unavailable, the service raises an error, or a switch or number does not hold what was written within a minute | `actuator_failed` |

After an actuator failure the export is not limited for 5 minutes, then it is tried
again; a repair issue shows the error until the actuator works.

What was ordered is saved at once. After a restart without a clean stop (a power cut),
SolarSplit knows it had limited the export: it decides again from scratch and releases
it unless the conditions hold after the usual wait.

An actuator SolarSplit never limited is never released: it does not write to an
entity it has not used.

Two limits remain yours to cover, because no integration can:

- If Home Assistant itself is down, nobody releases. With the **scripts** actuator on
  an inverter that supports it, give the limit a timeout in the inverter (see the
  Fronius recipe), so it falls back by itself.
- A release that fails (the inverter does not answer) is logged as an error and
  retried on the next occasion; watch the repair issue.

## Entities and metrics

The entities exist once a mode other than `off` is chosen, or an *Export-limited
entity* is set. The select exists only in `manage` mode.

| Entity | What it shows |
| --- | --- |
| `select.solarsplit_export` | **Export**: `auto`, `limited` or `free`. |
| `binary_sensor.solarsplit_export_limited` | **Export limited**: on while the export is limited (by SolarSplit, or by something else in `off` and `follow`). Attributes: `reason`, `phase` (`free`, `limited`, `measuring`), `would_limit` (shadow mode) and `limit_percent` (number in %). |
| `sensor.solarsplit_export_limit_reason` | **Export limit reason**: `price`, `manual`, `follow` or `none`. |
| `sensor.solarsplit_estimated_curtailment` | **Estimated curtailment** (W): what the inverter is holding back now. Attributes: `possible`, `forecast_factor`, `offered`, `retry_at`. |
| `sensor.solarsplit_curtailed_energy_today` | **Curtailed energy today** (kWh), with `average_7d`. |

The entity IDs are the ones of an installation in English with the default names.

**How the curtailment is estimated.** In `manage` mode with a switch, scripts or a
number in W: what was being exported when the limit was last set, measured again at
every release to measure, less what the managed loads have taken since (a load that
is switched on with the curtailed power is no longer curtailment). With a number in %, and in `follow` and `off`: the possible
production less the real one, which needs the PV power sensor and a solar forecast;
without them it is unknown, never 0.

**Avoidable or not.** Energy the inverter held back is treated like energy exported:
the part a managed load could have taken counts as **avoidable spill**, and lowers
*Solar use* and the day score; the rest does not, because nobody could have used it.
A day of negative prices with every load full is still a perfect day.
See [metrics.md](metrics.md).

**The line of the day.** Every 5-minute slot of `solarsplit/day` carries
`export_limited` (true when the export was limited for most of it) and `curtailed`
(mean W held back), and `entities` lists the entities above. The
[card](card.md) shades those stretches in the curve and the strip, draws the
estimated curtailment over the surplus, shows an **Export limited** chip with the
reason, and has a `curtailed` figure.

![The card while the export is limited: the chip with the reason, the limited stretch shaded in the curve with the estimated curtailment over the surplus, and the sentence that says what the inverter holds back](../images/card/card-export-limited.png)

## Settings

| Setting | Default | Mode | Description |
| --- | --- | --- | --- |
| Mode | off | | `off`, `follow` or `manage`. |
| Export-limited entity | none | off, follow | An entity that is on while something else limits the export. Ignored in manage mode, also when it is the same entity as the actuator. |
| Actuator | switch | manage | `switch`, `scripts`, `number_w` or `number_percent`. |
| Limit switch | none | manage, switch | The switch or input boolean. |
| Script that limits | none | manage, scripts | Run once to limit. |
| Script that releases | none | manage, scripts | Run once to release. |
| Limit number entity | none | manage, numbers | The export limit in W, or the production limit in %. |
| Value while limited | 0 W | manage, number in W | Written to limit. |
| Value while free | the entity's maximum | manage, number in W | Written to release. |
| Export target | 0 W | manage, number in % | The export the loop holds. |
| Maximum step per cycle | 10 % | manage, number in % | The largest change of the limit in one cycle. |
| Dead band | 100 W | manage, number in % | The limit is not moved within this distance of the target. |
| Minimum limit | 0 % | manage, number in % | The limit never goes below it. |
| Maximum limit | 100 % | manage, number in % | The limit while free, and its top while limited. |
| Sell price threshold | 0.00 per kWh | manage | Limited only while the sell price is below it. |
| Time with leftover export | 5 min | manage | How long the export must be leftover before limiting. |
| Leftover export power | 300 W | manage | Export above which that time counts. |
| Condition entity | none | manage | While off or unknown, the export is not limited. |
| Release to measure every | 10 min | manage | The longest time between two releases to measure. |
| Length of a release to measure | 45 s | manage | How long a release lasts. |
| Use curtailed power as budget | on | manage | While limited, the estimated curtailment is offered to the loads as surplus. Off: only the releases to measure share it. |

## Recipes

How to give SolarSplit an actuator for each brand. **Tested** means it runs on a real
installation with SolarSplit. **Community / untested** means it follows the
documentation of the integration named, and nobody has confirmed it with SolarSplit
yet: check the entity names in your installation, try it in shadow mode first, and
open an issue or a pull request with what you find.

Whatever the brand, try the actuator by hand before choosing `manage`: limit, see the
export go to 0, release, see it come back.

### Fronius GEN24 and SnapINverter, Modbus TCP — tested

The inverter keeps the export limit itself, and Modbus only says whether it applies.

**In the inverter's web interface:**

1. *Communication → Modbus*: enable **Modbus TCP**, with the SunSpec model type
   **int + SF**, and allow inverter control over Modbus.
2. *Safety and grid requirements → Export limitation*: enable it for the **whole
   system**, with a **maximum feed-in of 0 W**. This is the limit that applies while
   Modbus does not say otherwise, and the inverter regulates it with its own meter.

**In Home Assistant**, a hub of the `modbus` integration and two scripts
(`configuration.yaml`, or the hub there and the scripts from the interface):

```yaml
modbus:
  - name: inverter
    type: tcp
    host: <address of the inverter>
    port: 502

script:
  export_limit:
    alias: Export limit
    sequence:
      # WMaxLim_Ena = 0: no power limit over Modbus, so the inverter's own
      # export limitation (0 W) applies.
      - action: modbus.write_register
        data:
          hub: inverter
          slave: 1
          address: 40236
          value: 0

  export_release:
    alias: Export release
    sequence:
      - action: modbus.write_register
        data:
          hub: inverter
          slave: 1
          address: 40236
          value: 0
      # WMaxLimPct = 100.00 % (scale factor -2).
      - action: modbus.write_register
        data:
          hub: inverter
          slave: 1
          address: 40232
          value: 10000
      # WMaxLim_Ena = 1: the Modbus limit of 100 % takes over, and the inverter
      # produces all it can.
      - action: modbus.write_register
        data:
          hub: inverter
          slave: 1
          address: 40236
          value: 1
```

The addresses are the ones the `modbus` integration takes, one below the register
numbers in the Fronius documentation: `WMaxLimPct` is documented as 40233 and
`WMaxLim_Ena` as 40237. `slave` is the Modbus unit of the inverter (1 by default).

**In SolarSplit:** mode `manage`, actuator **Scripts**, with `script.export_limit` and
`script.export_release`.

If you prefer a switch you can also turn by hand outside SolarSplit, create an
`input_boolean` and two automations that run those scripts when it turns on and off,
and choose the **Switch** actuator with it.

For protection while Home Assistant is down, the inverter's Modbus settings can revert
a limit that is not refreshed (`WMaxLimPct_RvrtTms`); with this recipe the state
without Modbus control is the limited one, so decide which state you want the
inverter to fall back to.

### SolarEdge — community / untested

Use the export limit of your SolarEdge Modbus integration: a `number` with the site
export limit in W. Actuator **Number in W**, *value while limited* 0, *value while
free* empty (the entity's maximum) or your grid connection's limit. The inverter must
have export limitation and its control over Modbus enabled.

### GoodWe — community / untested

The GoodWe integration has a number for the grid export limit. If yours is in W,
actuator **Number in W**. Some models express it in % of the rated power: then it is
still an **export** limit, not a production limit, so use **Number in W** all the
same, with *value while limited* 0 and *value while free* 100.

### Sigenergy — community / untested

The Sigenergy integrations expose the grid export limitation as a number (in kW or W
depending on the integration). Actuator **Number in W** with *value while limited* 0
and *value while free* set by hand in the unit of the entity.

### Solax — community / untested

The Solax Modbus integration has an export control number with the user limit in W.
Actuator **Number in W**, *value while limited* 0, *value while free* empty or your
connection's limit.

### Huawei — community / untested

Huawei Solar offers active power control in several forms. With a number for the
**maximum feed-in power in W**, actuator **Number in W**. With only a **power limit in
%** of the inverter's production, actuator **Number in %**: SolarSplit then regulates
it against the grid meter. Changing these needs the integration connected with
installer rights.

### OpenDTU, Hoymiles and other microinverters — community / untested

OpenDTU and similar gateways expose the limit of each inverter as a number, relative
(%) or absolute (W), and it limits **production**, not export. With one inverter,
actuator **Number in %** on the relative limit: the closed loop holds the export at
the target. With several, create a template `number` that writes the same percentage
to all of them and give SolarSplit that one. Use the non-persistent limit, so the
inverter's flash memory is not written every few seconds, and raise the *dead band*
if the limit moves too often.

### Anything else

- An inverter with a zero-export switch in its integration: actuator **Switch**.
- Two services, buttons or scenes: wrap them in two scripts, actuator **Scripts**.
- Nothing to act on, but something tells when the export is limited: mode `follow`
  with that entity.
