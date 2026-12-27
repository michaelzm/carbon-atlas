---
name: pages-and-charts
description: "HTML page, chart, dashboard, list: load this FIRST."
version: 1.0.0
platforms: [linux]
metadata:
  hermes:
    tags: [html, chart, dashboard, page, checklist, report, infographic, design]
---

# Pages and charts for the phone

The page arrives as a file in Signal and is opened in the preview of an iPhone. **That preview runs no scripts and loads nothing from the internet.** Whatever a script would draw stays empty. So:

- One single .html file. No `<script>`, no `<canvas>`, no web fonts, no CDN, no outside pictures.
- Charts are `<svg>`. To open something: `<details>`. To tick something: `<input type="checkbox">` inside a `<label>` (at least 44 px high).
- Width 390 px, `<meta name="viewport" content="width=device-width, initial-scale=1">`, no sideways scrolling, text 16 px, nothing under 12 px.
- Only if the owner explicitly wants an app or a game for the computer may you use scripts; say then that it has to be opened in a browser.

## Steps

1. **Know the point.** What should be clear after three seconds? That becomes the headline, as a full statement ("You get 70 € back"), not a topic ("Electricity costs 2026").
2. **Never do sums in your head.** For charts use the tool; it calculates the key figures, places the labels and handles dark mode:
   ```bash
   python3 ${HERMES_SKILL_DIR}/chart.py --help
   echo '{"type":"columns","unit":"€","data":[["Jan",92],["Feb",88]],"ref":["Budget",75]}' | python3 ${HERMES_SKILL_DIR}/chart.py -
   ```
   `bars` = ranking and comparison (sort it), `columns` = months or days, `line` = a course over time. Paste the SVG unchanged. Other sums: python3 in the terminal.
   For another kind of chart ask `python3 ${HERMES_SKILL_DIR}/../../uiux/ui-ux-pro-max/scripts/search.py "part of a whole" --domain chart`.
3. **Choose a look that fits this subject** (see below) and write the file, with a clear name, into the folder from which you send documents.
4. **Check it. Always.**
   ```bash
   node ${HERMES_SKILL_DIR}/check.mjs page.html /tmp/page.png
   ```
   Fix everything under TO FIX and check again (at most three rounds). Then look at the picture with your image tool: is the point clear at once, is anything cramped, empty or cut off?
5. **Send** the file with MEDIA:<path>, plus one or two sentences with the answer itself. If something could not be fixed, say so.

## Skeleton

```html
<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>…</title><style>
:root{color-scheme:light dark; --bg:…; --surface:…; --ink:…; --muted:…; --grid:…; --c1:…}
@media (prefers-color-scheme:dark){:root{--bg:…; --surface:…; --ink:…; --muted:…; --grid:…; --c1:…}}
*{box-sizing:border-box} body{margin:0;padding:28px 16px 40px;background:var(--bg);color:var(--ink);font:16px/1.5 -apple-system,system-ui,sans-serif}
h1{font-size:32px;line-height:1.12;letter-spacing:-.02em;margin:0 0 10px;text-wrap:balance} .lead{color:var(--muted);margin:0 0 26px} svg.dg{margin:0 0 28px}
</style></head><body>
<h1>The statement</h1>
<p class="lead">One sentence that explains it.</p>
<!-- chart or list --><!-- details, only if they help -->
</body></html>
```
`--surface` is the colour directly behind the chart (without a frame around it: the same as `--bg`).

## Look

- Decide on 4 to 6 colours as CSS variables, from the world of the subject (ski trip: snow, pine, signal orange; electricity: something else). One strong colour for the one thing that matters, everything else quiet. Set `--c1 --ink --muted --grid --surface` so that the chart matches, and give dark mode its own values under `@media (prefers-color-scheme: dark)`. Text always clearly readable.
- Fonts of the device: `-apple-system, system-ui`; for character `ui-rounded` (friendly) or `ui-serif, Georgia` (calm, editorial) in the headline. Big difference between headline (28 to 36 px, tight) and text (16 px).
- Order by importance: statement, then the chart, then details. Space and size separate things; a frame only where something really belongs together.
- Leave out what makes pages look machine-made: dark blue with neon, gradients as decoration, a row of equal cards with one number each, small CAPITAL labels above every heading, emoji as icons, a closing box that repeats everything, invented facts, notes like "tap a bar".
- Every number appears once, in the place where it helps. A table only if the chart does not already show all values; put long ones into `<details>`.
- Lists: plain lines with a thin separator, no box around each entry; nothing twice, at most about 30 entries, the important ones first. Ticks are lost when the preview is closed: say that in your message, not on the page.
- Give the chart room: 20 to 28 px above and below. Put `:root{color-scheme:light dark}` in, so that ticks and controls fit dark mode too.
- Words: short, natural, in the language of the owner. No advertising, no instructions for use.

For something bigger (a real website, a poster, a brand look) also read the skills `frontend-design`, `ui-ux-pro-max` or `canvas-design`; the rules above about scripts, internet and checking stay in force.
