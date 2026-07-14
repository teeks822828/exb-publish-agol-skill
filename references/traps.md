# EXB config traps — full detail

Every trap here produced a blank or erroring widget (or a frozen builder) at
least once. The validator (`scripts/validate_exb_config.py`) automates the
checkable ones. Summary list lives in SKILL.md; this file is the detail.

## Charts (`widgets/common/chart/`)

Symptom for all of these: console `queryFeaturesError: Failure to read input data`
or a silently blank chart, while the same query works fine via REST.

1. **`webChart.orderOptions.orderByFields`** keeps the donor's sort field, which
   doesn't exist on the new layer → query rejected. Always set
   `orderByFields: ["<groupField> ASC"]` (builder always writes this).
2. **Split-by (stacked) donor charts carry one series PER split value.**
   `series[1:]` each have `query.where = "<donorField>='<value>'"`. Keep only
   `series[0]` and delete its `query` key. Also remove `webChart.stackedType`
   for plain column/bar (but see canonical-shape note in custom-mobile below:
   single-series column/bar needs `stackedType: "sideBySide"`).
3. **Series identity on split-series donors is the split value**, e.g.
   `id: "found", name: "found", y: "objectid"`. A single-series stats chart needs
   `y = "<outStatisticFieldName>"` (e.g. `count_of_objectid`), `id: "objectid"`,
   `name: "ObjectID"`. Wrong `y` = chart queries fine then fails reading result.
4. **Date-binned (temporal) charts need the full contract** or render blank:
   `series[0]`: `binTemporalData: true, timeIntervalSize: 1` (donor had 0!),
   `timeIntervalUnits: "esriTimeUnitsDays"` (or Months etc.),
   `timeAggregationType: "equalIntervalsFromStartTime"`,
   `trimIncompleteTimeInterval: true, nullPolicy: "null"`, AND
   `axes[0].valueFormat = {"type": "date", "intlOptions": {}}` (donor's was
   `type: "category"`).
4b. **EXB ≥1.21 (AGOL) additionally requires
   `series[0].temporalBinning: {"size": 1, "unit": "months"}`** (units:
   years/months/weeks/days/hours/minutes/seconds, plain lowercase strings).
   Without it the chart renders EMPTY AXES silently — no console error — and
   the builder's Data panel shows "Interval: 0" with a broken unit dropdown:
   the 1.17 keys in (4) are IGNORED by the 1.21 runtime (keep them anyway,
   the builder does). Found July 2026 on the AGOL demo dashboard via the
   golden method: set Interval/unit in the builder UI, save, pull, diff —
   the entire delta was this one key. Validator checks it.
5. Each chart needs an **output data source** (`<widgetId>_output` in
   `dataSources` + `outputDataSources: ["<widgetId>_output"]` on the widget):
   clone the donor's, rewrite `originDataSources` and the `schema.fields` group
   field (keep `__outputid__` and the `count_*` field, in that order).
6. Chart stats query shape lives in `config.webChart.dataSource.query`:
   `groupByFieldsForStatistics: [field]` + `outStatistics` count on objectid.
   Remove any donor `where`.

## Tables (`widgets/common/table/`)

Symptom: sheet shows `Total: N` in the footer but the body looks blank.

7. **Every `tableFields` entry needs `"visible": true`** (plus
   `editable`/`editAuthority` booleans). Without `visible` no columns display —
   rows exist but the sheet looks empty.
8. **`searchFields` keeps donor field names** that don't exist on the new layer
   (they participate in queries). Filter to fields that exist. Also drop donor
   leftovers like `updateText`.
9. Sheet `id` convention: `<childDsId>-<n>`; set `name`, `useDataSource` (with
   curated `fields`), `allFields` (all layer fields), `tableFields` (curated,
   visible=true).

## Filters (`widgets/common/filter/`)

10. **Date-range operator/editor pairing:** `DATE_OPERATOR_IS_BETWEEN` MUST
    pair with `inputEditor: "DOUBLE_DATE_PICKER"`. A single-date editor
    (`DATE_PICKER`) renders an EMPTY control — the filter opens but shows
    nothing (July 2026, AV dashboard). Validator checks the pairing.
    Full shape in references/recipes.md.
10b. **Filter widgets clip expanding content — `overflow: hidden` on the
    widget container.** A collapsed filter item (`collapseFilterExprs: true`)
    that the user expands grows PAST the widget bbox and the overflow is cut
    off at the boundary — it *looks* like the panel is "behind" the widgets
    below, but it is NOT a z-order problem and bring-to-front does nothing
    (July 2026, AGOL demo: `.widget-renderer` computes `overflow: hidden`;
    the select dropdown popper, portaled to `<body>`, draws fine). THE FIX:
    don't rely on expansion in FIXED dashboards — set
    `collapseFilterExprs: false` (always-open controls, builder-proven in
    dozens of production filters), ONE item per filter widget, size the bbox
    to the full control (~12-14% of a FIT_WINDOW page per item), place
    side-by-side. Trap 12 (z-order) still applies to real poppers.
    Validator warns on multi-item filters under 10% height.

## Layout & pages

11. Layout: `FIXED` layout entries are `{type: "WIDGET", widgetId, bbox: {left/top/
    width/height/right/bottom as %}, setting: {autoProps...}}`; page →
    `layout: {"LARGE": "layout_0"}`; include `pageStructure: [{"page_0": []}]`.
12. **The `order` array is the z-order (later = on top).** Widgets that expand
    a panel over their neighbours (filter, dropdown-ish widgets) must come
    LAST in `order`, or their popup renders BEHIND the widgets below them
    (July 2026: AV filter dropdown hidden behind the charts; fixed with
    bring-to-front, i.e. moving it to the end of `order`). Validator warns.

## General

13. After rewiring, **assert the serialized widgets contain zero donor field
    names** (`json.dumps(widgets).count("<donorField>") == 0`) before uploading.
    Every round of bugs was a missed donor leftover. (Meaningless when the
    target layer IS the donor's layer — assert the canonical chart contract
    instead: single series, no series query, no query where, orderBy == group
    field, clean output DS origins.)
14. Validate all chart/table field names against `lyr.properties.fields` before
    creating anything — fail fast in the script.

## Custom-mobile freeze — findings (live bisection July 2026)

1. **Never put a `fields` key on `originDataSources` entries of a chart's
   OUTPUT data source.** Builder-authored output DSs carry only
   `{dataSourceId, mainDataSourceId, rootDataSourceId}`; adding
   `"fields": [...]` (correct on widget `useDataSources`!) made the builder's
   custom-device layout conversion hang deterministically — 100% CPU, no
   network, no JS errors, frozen tab. Runtime unaffected, so invisible until
   someone clicks mobile → Custom. Validator checks this.
   (Note: some OLD builder-made apps, e.g. e72e0bd4's charts, carry the
   `fields` key too — assume they'd hang the conversion as well.)
2. **Even with (1) fixed, the conversion routine is RACY on chart-heavy
   apps** — converted cleanly in 2 of 3 trials, hung on the third, same
   config. Do not rely on it. **The robust fix: PRE-AUTHOR the MEDIUM/SMALL
   custom layouts in the config** (entries in `pages[*].layout`, and per-size
   entries in every hosting widget's `layouts` map — map/controller/list).
   With custom layouts already present the conversion never runs: the
   builder's device views open directly in Custom. `build_supply_exb.py`
   does this.
3. **Charts render blank/hang in the small-device canvas unless they match
   builder-canonical shape exactly.** Solved by building the same charts
   manually IN THE MOBILE VIEW and diffing (they rendered; script ones
   didn't). The deltas that matter for column/bar charts:
   - `webChart.stackedType: "sideBySide"` must be PRESENT (donor's "stacked"
     is wrong for single series, but deleting the key entirely is also wrong)
   - keep `series[0].hideOversizedStackedLabels: false` (do not pop it)
   - drop donor extras the builder never writes: widget `style`,
     `enableDataAction`, `config.messages`, `config.options`
   - `config.tools.cursorEnable: true`, `legend.visible: true`,
     count axis `maximumFractionDigits: 0`; temporal:
     `trimIncompleteTimeInterval: false`
   Charts CAN live in mobile custom layouts with this shape — including
   docked on the map (`MapFixedLayout` SMALL) and inside the controller's
   SMALL layout. When in doubt: build the widget manually in the builder,
   pull, diff, adopt — never hand-tune from theory.

Found by bisection: push config variants, click Custom per variant, halve the
widget set until the culprit emerged.

## Hosting widgets MUST keep their layout slots

Widgets that can HOST other widgets own named layout slots in their `layouts`
map: map = `MapFixedLayout`, controller = `controller`, list = `DEFAULT`,
accordion = `DEFAULT`. Builder-made apps always carry these (one layout id per
enabled size). When cloning a donor map widget, do NOT `pop("layouts")` — give
it a fresh slot pointing at an EMPTY layout:

```json
widget:  "layouts": {"MapFixedLayout": {"LARGE": "layout_map"}}
layouts: "layout_map": {"type": "FIXED", "label": "Map FixedLayout",
                         "content": {}, "order": []}
```

The builder's custom-device (mobile) conversion recursively clones every
widget's layout slots; a map widget with a missing slot hangs that walk
forever. Non-hosting widgets (chart/table/text/filter) have no slots — popping
`layouts` from those is correct. Reference for healthy multi-size structure:
app `7749fad1b2e04055b15529d775f23828` (page.layout LARGE/MEDIUM/SMALL, each
hosting widget with three slot entries; per-size layouts may legitimately
contain fewer widgets than LARGE — widgets can be hidden per device).
Validator checks slot presence.

## Mobile / custom layouts — operational notes

With the two fixes above (no `fields` on output DS origins; map keeps its
`MapFixedLayout`), custom mobile/tablet conversion works on script-built apps.
Remaining hygiene from the incident:

- A frozen builder tab jams the shared Chrome renderer process for the whole
  portal site (all portal tabs unresponsive; CDP times out). Break the loop by
  navigating the tab away or closing it via Chrome Task Manager.
- The builder remembers device mode + unsaved conversions locally and can
  **replay a hang on reopen** — decline "restore unsaved changes"; if needed
  clear the origin's localStorage keys matching /exb|jimu|builder/.
- A partial conversion can auto-save (we once got a half-written custom MEDIUM
  layout in the draft). Recovery: `exb_tools.py push` a last-good backup and
  strip `MEDIUM`/`SMALL` keys from `pages[*].layout` and widget `layouts`
  maps plus their orphan layout entries.
- Delete empty/abandoned widgets (e.g. a filter with no filterItems).
- Debugging method of record: **bisection by config push** — halve the widget
  set per variant, test the failing builder action per push, then confirm by
  applying only the suspected fix to the full config.
