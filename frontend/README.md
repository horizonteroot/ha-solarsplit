# SolarSplit card

Sources of `solarsplit-card`, the Lovelace card that ships with the integration,
and of its visual editor. They are written in TypeScript with Lit and compiled
into a single minified ES module,
`custom_components/solarsplit/frontend/solarsplit-card.js`, which is committed:
installing the integration needs no build step. The integration serves that
file at `/solarsplit/solarsplit-card.js` and registers it as a dashboard
resource by itself; the resource goes away with the last entry.

| File | What it holds |
| --- | --- |
| `src/card.ts` | The card: config, the day asked to the integration, the sections in order, the error message |
| `src/config.ts` | Section types, styles, presets, defaults; reading a config (`resolve`) and writing the shortest one (`compose`) |
| `src/model.ts` | What the sections draw, from the states and the day: figures, loads, mode, last decision |
| `src/sections.ts` | One renderer per section and style |
| `src/charts.ts` | The curve and the strip of the day, their tooltip and their legend |
| `src/line.ts` | The line of the day as they draw it: 15-minute means over the hours with sun |
| `src/context.ts` | What every section draws from, and the block that opens an entity |
| `src/editor.ts` | Visual editor: presets, the list of sections (drag, hide, unfold), appearance |
| `src/thumbs.ts` | The miniatures of the styles in the editor |
| `src/i18n.ts` | Texts in English and Spanish, and number formats |
| `src/styles.ts` | Look: glass (always dark) or the Home Assistant theme |
| `src/data.ts`, `src/types.ts` | WebSocket commands, state helpers and types |

## What the card reads

The card only needs the config entry, and not even that with a single one. It
asks the integration with two WebSocket commands, `solarsplit/entries` (the
entries, for the editor) and `solarsplit/day` (the line of the day, its
summary and the entity ID of every entity by key, for the loop and for each
managed load), so renamed or translated entities keep working. The day is
asked when the card loads and every 5 minutes; everything else follows the
states. Nothing is decided in the browser: the figures are the metric sensors
and their attributes, and the sentence of the footer is built from the mode,
the last decision and the state and reason of each load.

The format of `solarsplit/day` is in `docs/metrics.md`. The keys the demo uses
are checked against the real command: `tests/test_frontend.py` keeps
`demo/day-format.json` equal to what the integration answers, and the smoke
test checks the demo against that file.

## Sections, styles and presets

A card is a list of sections, each drawn once in one style: `STYLES` and
`PRESETS` in `src/config.ts`, one renderer per style in `RENDERERS`
(`src/sections.ts`). A preset is a fixed list of sections; changing anything in
the editor turns it into `custom` with the same sections. The config is kept
short: a preset is one line, defaults are left out. What a user needs to know
is in `docs/card.md`.

Unknown is never 0: a figure that is not known is "—", the hero says "No data
yet" before the first sun, and a section with nothing to show is not drawn.
The curve is drawn once: with the curve as hero, the timeline is the strip.
Keys, sections, styles or values the card does not know are ignored and listed
in the editor.

## Browser support

The bundle must load on the old WebViews of wall tablets: **Chromium 80 or
later**. That means:

- **ES2019 syntax only.** Lit ships ES2021 (`??=` and the like), so the build
  lowers the whole bundle, Lit included, with TypeScript after bundling
  (`rollup.config.mjs`). No polyfills are added: do not use APIs newer than
  Chromium 80 without a guard.
- **CSS that degrades.** No `inset`, `aspect-ratio`, `color-mix()` or `gap` in
  flex containers (grids and margins instead), no `<button>` laid out as a
  grid or a flex container (an inner `span` is), `:focus-visible` in rules of
  its own. Container queries are doubled with a class set from a
  `ResizeObserver` (`sized()` in `src/styles.ts`), and the glass look has an
  opaque fallback where `backdrop-filter` is missing.
- **Never an empty space.** `render()` catches what the card throws, shows the
  error inside an `ha-card` and logs it to the console.
- **No fonts or files from elsewhere.** The figures use Space Grotesk only
  when the dashboard already has it; otherwise the font of the theme.
- **Motion that can be left out.** Everything that moves is a CSS transition
  or animation (the sections coming in, the rings and the gauge being drawn,
  the curve revealed from the left with `clip-path: inset()`, the mark of a
  load that has just changed): none of it with `prefers-reduced-motion` or with
  `animations: false`, and nothing depends on it having run.
- **Charts without a library.** The curve is an SVG stretched to its box
  (`preserveAspectRatio="none"`, strokes with `vector-effect`); the marks, the
  hours and the tooltip are HTML over it, placed in percentages.

## Build

```bash
cd frontend
npm ci
npm run build
```

`npm run check` type-checks the sources and `npm run watch` rebuilds on every
change. `npm run syntax` checks that the bundle parses as ES2019. The build is
deterministic and the `Validate` workflow fails when the committed bundle does
not match the sources, so rebuild and commit the bundle together with any
change under `frontend/src/`. `package.json` carries the version of the
integration.

## Tests

`npm run smoke` loads the demo in a headless Chrome or Chromium (set
`CHROME_BIN` to pick one) and checks what the card draws, with the mouse and
the keyboard of the browser itself:

- the presets: sections in order, figures, legends, rows, the sentence;
- the line of the day: the areas of the curve, the stretches of the strip,
  now, the hours (12 and 24 h, a long summer day), the legend, a day without a
  line, and the tooltip with the mouse and with the keyboard;
- motion: what is animated, the load that has just changed, and nothing of it
  with `animations: false`;
- unknown data (night, sensors without a value): "—" and "No data yet", never
  0; sections without data left out;
- the options: sections of one's own, metric of the hero, loads and figures,
  period, languages (profile, server, the option of the card), themes, no
  motion;
- other moments: a blocked load, the evening with the objectives closed, the
  master switch off, shadow mode;
- a 360 px phone: tiles in one column, a smaller gauge, nothing overflowing;
- unknown keys ignored and told in the editor; an error message instead of an
  empty card when drawing fails or there is no entry;
- states that change, and the day asked again;
- the editor: presets, styles with their miniature, options of each section,
  hiding and adding, reordering with the arrow keys and by dragging, the
  appearance, the exact config written at each step, and every control a
  button of 44 px with a name.

The `Validate` workflow runs it twice, in the current Chrome and in Chromium
80. The tests of the integration (`tests/test_frontend.py`) cover the serving
of the bundle, the dashboard resource and the names shared with the card.

## Demo

```bash
npm run build
npm run demo
```

Then open <http://127.0.0.1:8125/frontend/demo/>. The page loads the built
bundle with a mock of Home Assistant, so no Home Assistant is needed. The
loads are generic (Water heater, Pool pump, Living room A/C, Towel rail).
Query parameters:

| Parameter | Values | Default |
| --- | --- | --- |
| `case` | `day`, `night`, `blocked`, `evening`, `summer` | `day` |
| `view` | `card`, `editor`, `all` | `card` |
| `preset` | `rings`, `cockpit`, `river`, `custom` | `rings` |
| `sections` | the sections of the card, as JSON | |
| `theme` | `glass`, `auto` | `glass` |
| `mode` | `dark`, `light` (page background and theme colours) | `dark` |
| `period` | `today`, `7d` | `today` |
| `lang` | language of the user profile: `en`, `es`, … | `en` |
| `server` | language of the server | same as `lang` |
| `time` | time format of the user profile: `12`, `24` | by language |
| `language` | option of the card: `auto`, `es`, `en` | `auto` |
| `title`, `entry_id` | options of the card | |
| `animations` | `0`: no motion | |
| `extra` | more keys for the config, as JSON | |
| `savings` | `0`: no price sensor, so no savings | |
| `shadow` | `1`: shadow mode | |
| `paused` | `1`: the master switch is off | |
| `starting` | `1`: the start-up window: mode, state and reason of every load are `starting` | |
| `unknown` | `1`: every sensor is unknown | |
| `empty` | `1`: a day without a line | |
| `noentry` | `1`: no SolarSplit entry | |
| `fail` | `1`: data the card cannot draw, to see its error message | |
| `refresh` | milliseconds between two requests of the day | 5 minutes |
| `width` | width of the card in pixels, or `fill` | `440` |
| `pad` | padding of the page in pixels | `24` |

The demo is not part of the bundle.

## Screenshots

```bash
npm run build
npm run shots -- --out=/tmp/card
```

writes the pictures of the README and of `docs/card.md` into the directory
given (`images/card/` without `--out`): the three presets, the light theme, a
360 px phone and the editor. Other moments (`card-night`, `card-blocked`,
`card-evening`, `card-tooltip`, `card-export-limited`…) are written when asked for by name. The card
is in English in them (texts, numbers and hours), with example data.
