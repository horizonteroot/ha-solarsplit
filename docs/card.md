# The SolarSplit card

`custom:solarsplit-card` is the Lovelace card that comes with the integration. It
answers one question, *how well is the surplus being used?*, with the figures the
integration already works out ([metrics.md](metrics.md)): the day score, what every
load is taking now, the objectives of the day, and the surplus of the day as a curve.

Nothing is decided in the browser. The card only draws the metric sensors, the state
of every load and the 5-minute line of the day; it never switches anything.

![The river preset: the curve of the day's surplus, a ring per load, the split now and three figures](../images/card/card-river.png)

## Adding it

The integration serves the card and adds it to the dashboard resources by itself:
there is nothing to install or to register. In a dashboard, **Add card** and pick
**SolarSplit**, or write:

```yaml
type: custom:solarsplit-card
```

That is the whole config of the default card. Everything below can be set from the
[visual editor](#visual-editor); the YAML is only shown to explain it.

## General options

| Option | Default | What it does |
| --- | --- | --- |
| `entry_id` | the only entry | The SolarSplit entry to show. Only needed with more than one. |
| `title` | "Surplus" / «Excedentes» | Title in the header. |
| `preset` | `rings` | `rings`, `cockpit`, `river` or `custom` (see [Presets](#presets)). With a list of `sections` and no preset, `custom`. |
| `sections` | those of the preset | The sections of a `custom` card, in order (see [Sections and styles](#sections-and-styles)). |
| `theme` | `glass` | `glass` (a dark glass card, whatever the theme) or `auto` (the colours of the Home Assistant theme, light or dark). |
| `period` | `today` | `today`, or `7d`: the percentages and the energy figures show the mean of the last 7 days. |
| `language` | `auto` | `auto` (the language of the user profile; the server's if the card is not translated into it; English otherwise), `en` or `es`. |
| `animations` | `true` | `false`: no motion at all. The card is also still when the browser asks for reduced motion. |

Numbers follow the language of the card. Hours follow the time format of the user
profile (12 or 24 hours), or the language when the profile leaves it to it.

## Sections and styles

A card is a list of sections. Each section type is drawn at most once, in one style.
The first style of each is its default.

| Section | Style | What it draws |
| --- | --- | --- |
| `header` | `full` | The mark, the title, "free · assigned" in W and the mode as a pill. While the inverter's export is limited, the pill is the **Export limited** chip, with the reason (sell price, manual, by the inverter). |
| | `minimal` | The title and the mode as a dot. |
| `hero` | `rings` | Three concentric rings (solar use, objectives met, no grid) around the chosen figure, with a legend. |
| | `gauge` | A 270° gauge of the chosen figure, its difference with the 7-day mean and the three values under it. |
| | `curve` | The chosen figure, the grid power now, and the curve of the day's surplus (see [The curve and the strip](#the-curve-and-the-strip)). |
| | `number` | Only the chosen figure, big, with its name and its difference with the 7-day mean. |
| `split_now` | `bar` | One bar shared by the loads that are running and what is left free, with a legend in W. |
| | `flow` | The surplus → a chip per running load with its W → what is left free. |
| `loads` | `bars` | A row per load: priority, name, state, objective and a progress bar. |
| | `priorities` | Every managed load in priority order: a state dot, the reason, its W and its objective. |
| | `rings` | A small ring per load with an objective, with its figure under it. |
| `figures` | `tiles` | Up to six figures in boxes, two per row, each with a detail line. |
| | `row` | Three figures in a row of boxes. |
| | `inline` | Three centred figures without a box. |
| `timeline` | `strip` | The day as a strip: what each stretch went to. |
| | `curve` | The curve of the day's surplus, small. |
| `footer` | `sentence` | One sentence: what SolarSplit is doing now and why. It starts with the export limit and what the inverter holds back, while there is one. |
| | `last_decision` | The last switch: action, load, how long ago and its reason. |

Options of a section, besides `type` and `style`:

| Section | Option | Default | What it does |
| --- | --- | --- | --- |
| any | `hidden` | `false` | The section is kept in the config, with its options, but not drawn. |
| `hero` | `metric` | `day_score` | The figure of the hero: `day_score`, `solar_use` or `objectives_met`. |
| `loads` | `loads` | all with something to show | The loads to list, by name or by ID. |
| `figures` | `figures` | by style | The figures to show, in order: `savings`, `avoidable_spill`, `grid_with_sun`, `budget`, `solar_used`, `production`, `curtailed` (the energy the inverter held back, estimated; only with [export control](export-control.md)). `tiles` shows `savings`, `avoidable_spill`, `grid_with_sun` and `budget`; `row` and `inline` the first three, and never more than three. |

### The curve and the strip

Both draw the 5-minute line of the day in 15-minute means, from 06:00 to 20:00,
widened to the whole hours with solar production (a summer day starts earlier and
ends later). A dashed line marks *now*.

- **Curve.** The line is the surplus: what the loads took plus what was exported.
  Under it, one area per load with what it took, the **avoidable spill hatched in
  amber** (exported while a managed load had room for it) and the rest of the
  export in a faint amber. **Grid import is drawn in purple under the axis.**
- **Strip.** Each stretch is coloured with what happened in it: a colour per load
  that ran (loads that ran together share the height), hatched amber for avoidable
  spill and purple for grid import. An empty stretch had none of them.
- **Export limited.** With [export control](export-control.md), the stretches in
  which the inverter's export was limited are shaded in red, in the curve and in the
  strip (a red edge along the top). In the curve, the **estimated curtailment** is
  drawn over the surplus, under a dashed red line: what the panels could have given.

A load has the same colour in every section: the blues, darkest first, in priority
order.

Hovering, touching or focusing a chart shows a tooltip with the time, the
production, the grid (to or from), the W of every load and, in a limited stretch,
the estimated curtailment. With the keyboard: Tab
reaches the chart, the left and right arrows move a quarter of an hour, Home and
End go to the ends, and Escape closes it. The tooltip is announced to screen
readers.

### Taps

Tapping a load (in any section) opens the more-info dialog of its state sensor.
Tapping the hero opens the one of its figure: the day score unless another
`metric` was chosen. A figure opens its own sensor, the header the budget and the
mode (the **Export limited** chip opens its binary sensor), and the last decision its sensor. Everything that can be tapped can also be
reached with Tab and pressed with Enter or the space bar.

## Presets

A preset is a fixed list of sections. Changing anything in the editor turns it
into `custom` with the same sections.

| Preset | Sections |
| --- | --- |
| `rings` (default) | header `full`, hero `rings`, split_now `bar`, loads `bars`, figures `row`, footer `sentence` |
| `cockpit` | header `full`, hero `gauge`, figures `tiles`, loads `priorities`, timeline `strip`, footer `last_decision` |
| `river` | header `full`, hero `curve`, loads `rings`, split_now `flow`, figures `inline`, footer `sentence` |
| `custom` | the ones listed in `sections` |

| Rings | Cockpit | River |
| --- | --- | --- |
| ![The rings preset: three rings around the day score, the split now as a bar, a row per load and three figures](../images/card/card-rings.png) | ![The cockpit preset: a gauge of the day score, four tiles, the loads by priority, the strip of the day and the last decision](../images/card/card-cockpit.png) | ![The river preset: the curve of the day's surplus, a ring per load, the split now as a flow and three figures](../images/card/card-river.png) |

| Home Assistant theme (`theme: auto`), light | A 360 px phone |
| --- | --- |
| ![The river preset with the light theme of Home Assistant](../images/card/card-river-light.png) | ![The cockpit preset on a phone 360 px wide: the tiles in one column](../images/card/card-cockpit-mobile.png) |

The pictures are made from example data with generic loads (`npm run shots` in
`frontend/`).

## Rules

- **Unknown is never 0.** A figure that is not known is "—". Before the first sun
  the hero says "No data yet" instead of 0 %, and the rings and the gauge are empty.
- **A section with nothing to show is not drawn.** No loads to list, no figure
  whose sensor exists (savings need a buy price sensor), or a day without a line
  for the timeline: the section is left out and the rest closes up. The hero
  `curve` keeps its figure and leaves the chart out.
- **The curve is drawn once.** With the hero `curve`, the timeline cannot be
  `curve`: it is drawn as `strip`, and the editor does not offer it.
- **Each section type once.** A type listed twice is drawn the first time.
- **What the card does not understand is ignored**, never an error: unknown keys,
  sections, styles or values are left out and listed in the editor under *Ignored
  in the YAML*.
- **Never an empty space.** If the card cannot be drawn, it says so inside the
  card, with the cause, and logs it to the console.
- **Old tablets.** The card works from Chromium 80 on (the WebView of old wall
  tablets), without fonts or files from elsewhere.

## Visual editor

Everything above is set without YAML:

- **Integration** and **Title**.
- **Preset**: four buttons with a miniature.
- **Sections**: the list in order. Drag a section by its handle, or focus the
  handle and use the up and down arrow keys. The eye hides a section; the arrow
  unfolds its options: the **style** (each with a miniature), and the figure of the
  hero, the loads to list or the figures to show. Hidden sections are offered
  under the list to be added back, and keep their options meanwhile.
- **Appearance**: theme, period, language and animations.

The editor writes the shortest config: a preset is one line, and defaults are left
out. Every control is a button of at least 44 px with a name, reachable with the
keyboard.

![The visual editor: presets, the list of sections with the hero unfolded, and its styles](../images/card/editor.png)

## Where the data comes from

The card needs nothing but the config entry. It asks the integration with two
websocket commands, so renamed or translated entities keep working:

- `solarsplit/day` ([format](metrics.md#the-line-of-the-day-solarsplitday)): the
  5-minute line of the day (production, export, import, the W of every load, the
  avoidable spill), and the entity ID of every entity the card reads, by key. Asked
  when the card loads and every 5 minutes.
- `solarsplit/entries`: the loaded entries, for the editor.

Everything else follows the states of those entities as they change:

| What | From |
| --- | --- |
| Day score, solar use, objectives met, and their 7-day means | The three percentage sensors and their `average_7d` attribute |
| No grid | *Solar used today* and *Grid with sun today*: the share of what the managed loads took that did not come from the grid |
| Energy figures and savings | The *today* sensors; with `period: 7d`, the `history` attribute of *Day score* |
| Budget, assigned and free W | *Available budget* and *Assigned power* |
| The grid now | The `grid_import` and `grid_export` attributes of *Available budget* |
| Mode and shadow mode | *Mode* and the `shadow` attribute of *Last decision* |
| Loads: state, reason, W, priority | The *State* and *Reason* sensors of each load |
| Objectives | The `loads` attribute of *Objectives met*, and *Pending hours* of each load |
| Last decision | `last_action`, `last_load`, `last_reason` and `last_time` of *Last decision* |
| The curve and the strip | The line of `solarsplit/day` |
| Export limited, its reason and the curtailment | *Export limited*, *Export limit reason*, *Estimated curtailment* and *Curtailed energy today* |

## An example

A custom card with the seven sections:

```yaml
type: custom:solarsplit-card
title: Solar
preset: custom
theme: auto
sections:
  - type: header
    style: minimal
  - type: hero
    style: number
    metric: solar_use
  - type: timeline
    style: curve
  - type: split_now
    style: flow
  - type: loads
    style: rings
    loads:
      - Pool pump
      - Water heater
  - type: figures
    style: tiles
    figures:
      - savings
      - solar_used
      - production
      - avoidable_spill
  - type: footer
    style: last_decision
```

The sources of the card, how it is built and tested, and its demo page are in
[frontend/README.md](../frontend/README.md).
