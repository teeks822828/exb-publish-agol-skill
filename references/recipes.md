# EXB widget recipes — load-bearing config shapes

Pull the named donor app for the full JSON of each; the shapes below are the
parts that matter. Donor apps and cached configs: see donors.md.
Proven sources: 785f2268 (Supply RO Dashboard) widget_10 filter, widget_11
list (+ its card layout_4), widget_13 text-inside-list-card, widget_15
survey123, widget_16 controller (+ its layout_5), messageConfig_3.

## Filter widget (`common/filter/`)

`config.filterItems[]`, each with `useDataSources` and a `sqlExprObj`:
```json
{"logicalOperator": "AND", "parts": [
  {"type": "SINGLE", "jimuFieldName": "task_date",
   "operator": "DATE_OPERATOR_IS_ON",
   "valueOptions": {"isValid": true, "sourceType": "UNIQUE",
                     "inputEditor": "SIMPLE_SELECT", "value": null},
   "displayType": "USE_ASK_FOR_VALUE",
   "askForValueOptions": {"label": null, "display": "BLOCK", "hint": "",
                           "cascade": "NONE"},
   "displayLabel": null, "caseSensitive": false},
  {"type": "SINGLE", "jimuFieldName": "officer",
   "operator": "STRING_OPERATOR_IS", "valueOptions": {...same UNIQUE/SIMPLE_SELECT...},
   "displayType": "USE_ASK_FOR_VALUE", "askForValueOptions": {...}}]}
```
`displayType: "USE_ASK_FOR_VALUE"` + `askForValueOptions` = interactive control
shown to the user; `sourceType: "UNIQUE"` populates the dropdown from layer
values. String operators: `STRING_OPERATOR_IS`; dates: `DATE_OPERATOR_IS_ON`.
All `jimuFieldName`s must exist on the layer (validator-checkable).

**Date-RANGE filter (from... to...):** the operator/editor pair MUST be
`DATE_OPERATOR_IS_BETWEEN` + `valueOptions: {sourceType: "USER_INPUT",
inputEditor: "DOUBLE_DATE_PICKER", value: null}` and the date part carries
`askForValueOptions.cascade: null` (string parts use `"NONE"`).
Pairing IS_BETWEEN with a single-date editor (`DATE_PICKER`) renders an EMPTY
control — the filter opens but shows nothing (found July 2026 on the AV
dashboard; validator now checks the pairing). `displaySQL` has two
placeholders: `"(Date of work is between ? and ?)"`.
Builder-proven reference: widget_419 "Filter 4" on app `c5b70490…`.
Prefer SEPARATE filterItems per clause (one "Date Filter" item + one
"Officer" item, each with its own name/icon/useDataSources) over one item
with multiple parts — independently toggleable, and it is what the builder
writes.

Placement: filters expand a panel — put them LAST in the layout `order`
(z-order trap; see traps.md).

**Multi-data-source filter item (one control filters charts + table + map):**
builder-proven shape (widget_385 "Stops and Tasks Filter" on c5b70490…, up to
5 DSs; re-proven by script on AGOL demo 79fdae69… widget_7). The item is
`type: "GROUP"` and swaps `sqlExprObj` for `sqlExprObjForGroup`:
```json
{"type": "GROUP", "name": "Team",
 "useDataSources": [<one entry per target DS, each with "fields": ["team"]>],
 "icon": {<filter-group.svg>},
 "sqlExprObjForGroup": [
   {"dataSourceId": "<first DS>", "fieldList": ["team"],
    "logicalOperator": "AND",
    "clause": {"type": "SINGLE", "jimuFieldName": "team",
               "operator": "STRING_OPERATOR_IS",
               "displayType": "USE_ASK_FOR_VALUE",
               "askForValueOptions": {"label": null, "display": "BLOCK",
                                      "hint": "", "cascade": null},
               "displayLabel": null,
               "valueOptions": {"isValid": true, "sourceType": "UNIQUE",
                                "inputEditor": "SIMPLE_SELECT", "value": null}}},
   {"dataSourceId": "<other DS>", "fieldList": ["team"],
    "logicalOperator": "AND"}]}
```
Only the FIRST `sqlExprObjForGroup` entry carries the `clause`; the rest are
`{dataSourceId, fieldList, logicalOperator}` stubs. Field names may differ
per DS (`fieldList` maps them). Date-range works inside the group clause too
(`DATE_OPERATOR_IS_BETWEEN` + `DOUBLE_DATE_PICKER`, cascade null). A web-map
child DS (`dataSource_N-<opsLayerId>`) is a valid target — this is how one
filter drives the map layer as well. NOTE: `validate_exb_config.py` only
reads `sqlExprObj.parts`, so GROUP items pass with "all 0 filter fields
exist" — check the clause pairing yourself.

## List widget (`common/list/`)

The list's **card is a nested layout**: `widget.layouts.DEFAULT.LARGE ->
"layout_N"`, and that layout's content holds real widgets (e.g. a text widget)
positioned within the card (`lockParent: true`, bbox mixes px and %). So a list
= list widget + a layout entry + the card's inner widgets. `config` keys:
`itemStyle` (e.g. STYLE5), `layoutType: "ROW"`, `itemsPerPage`, `cardConfigs`.
Text inside the card uses expression placeholders bound to the data source.
GRID-mode lists: `layoutType: "GRID"` + `gridAlignment` (donor: 47289043
widget_146/155).

## Survey123 widget (`survey123/`)

```json
{"surveyItemId": "<Form item id>", "portalUrl": "",
 "embeds": ["fullScreen", "onSubmitted"],
 "hides": ["navbar", "header", "description", "footer", "theme"],
 "mode": "edit",
 "layerViewInfo": {"dataSourceId": "...", "mainDataSourceId": "...",
                    "rootDataSourceId": "..."},
 "fieldQuestionMapping": null}
```
`mode: "edit"` + `layerViewInfo` pointing at the app's data source = selecting
a record loads it into the survey for editing. `mode: "new"` for capture-only.

## Widget controller (`common/controller/`)

A launchpad holding other widgets: `widget.layouts.controller.LARGE ->
"layout_N"` whose content lists the contained widgets with EMPTY bbox/setting
(`{"type": "WIDGET", "widgetId": "widget_15", "bbox": {}, "setting": {}}`).
Config: `behavior.onlyOpenOne`, `displayType: "STACK"`. Contained widgets do
NOT appear in the page layout — only the controller does.

## Multi-page apps + header menu navigation

Proven by script on the Supply RO Dashboard (`add_page2.py`) and on the
production Amenities app (`add_av_pages.py`):
- Each page: entry in `pages` (`{id, mode: "FIT_WINDOW", type: "NORMAL",
  layout: {"LARGE": "layout_N"}, isDefault, isVisible, label, header: true,
  footer: false, bodyBackgroundColor}`) + an entry in `pageStructure`
  (`[{"page_0": []}, {"page_1": []}]`). `label` is what the menu displays.
- Navigation = root `header` object (`{"layout": {"LARGE": "layout_H"},
  "height": {"LARGE": 50}, "backgroundColor": "var(--info-800)"}`) + a
  **menu widget** (`common/menu/`, config `{type: "nav", vertical: false,
  menuStyle: "underline", advanced: true, variant: {item: {default:
  {color: "#ffffff", bold: true}}}}`) placed in the header layout. The menu
  lists pages automatically — no data wiring. Set `header: true` on every
  page that should show it.
- New pages only need a LARGE layout; Auto handles small screens (charts
  render fine on Auto once they're canonical shape).
- Charts with non-count statistics (avg/sum/min/max): same shape as count
  charts, `outStatistics` statisticType swapped, series `y` = the out field,
  output DS stat field `esriType: esriFieldTypeDouble`, axis
  `maximumFractionDigits: 1`.

## Patching a LIVE app — three proven patterns

1. **Full generator** (new app + all widgets): `build_supply_exb.py`,
   `build_amenities_exb.py` (no-map variant). Creates items; dry-run mode.
2. **Add new pages additively**: `add_av_pages.py` (Amenities production).
   New widgets at safe id offsets (400+), new layouts (200+), new DSs (40+),
   pages appended to `pages` + `pageStructure`. Assert every id free first.
3. **Fill an existing empty page**: `add_pva_plumbing.py` (Plumbing).
   Assert the page's layout has 0 entries, add widgets, write the layout's
   `content`/`order`. Smallest change surface.
All three: pull DRAFT as base, write patched file, validate (`--min-id N`
scopes to new widgets), push with exb_tools (auto-backup). Pushing publishes
any pending draft edits — tell Tristan to Publish-and-save (or diff the
stores) first.

## Accordion (`widgets/layout/accordion/`) — donor 47289043 widget_14

A HOSTING widget (keep its layout slot — see traps.md). Structure:
- widget `layouts: {"DEFAULT": {"LARGE": "layout_N"}}` → a layout of
  **type `ACCORDION`** whose content entries are
  `{"type": "WIDGET", "widgetId": "widget_15", "bbox": {"height": "600px"}}` —
  bbox carries ONLY a px height; `order` = the accordion item order (each
  entry renders as one collapsible item, header label = the widget's label).
- `config`: `gap`, `padding`, `header` (expandIcon/collapseIcon svg,
  `textStyle`, `collapsedColor`/`expandedColor` e.g. var(--info-700/800),
  `togglePosition: "right"`, border/borderRadius), `panel` (border/padding),
  `singleMode: true` (one open at a time), `showToggleAll`.
- Widget-level `style` gives the outer border/background.

## Edit widget (`common/edit/`) — donor 47289043 widget_115

`config.layersConfig[]` per editable layer:
- `id` = child DS id, `useDataSource` (NO fields key here),
- capability flags: `addRecords`, `deleteRecords`, `updateRecords`,
  `updateAttributes`, `updateGeometries` (false = attributes only),
- `showFields` = jimu fields shown in the form; `groupedFields` = same fields
  plus `editable: true, editAuthority: true, subDescription`,
- `layerHonorMode: "WEBMAP"`.
Top-level config: `editMode: "ATTRIBUTE"` (or GEOMETRY with a map),
`snapSettingMode: "FLEXIBLE"`, `tooltip`, `templateFilter`, `relatedRecords`;
`useMapWidgetIds: []` when standalone. CAUTION: an edit widget writes to the
live service — only wire to layers Tristan owns/approves.

## Image (`common/image/`) — donor 47289043 widget_184

`config.functionConfig.imageParam`: uploaded images use
`"url": "${appResourceUrl}/images/<widgetId>/<file>.png"`,
`imgSourceType: "BY_UPLOAD"` — **the file lives in the APP ITEM's resources**
(`images/<widgetId>/...`). Cloning the widget config alone gives a broken
image: also copy the resource file to the target item
(`item.resources.add(file=..., folder_name="images/<newWidgetId>")`) and
rewrite the widget id in the url. For script-added images prefer
`imgSourceType: "BY_URL"` with an absolute url — no resource copy needed.
`scale: "Fit"`, `linkParam` for click-through.

## Button (`common/button/`) — donor 7749fad1 widget_24

`config.functionConfig`: `text` (static) or `textExpression` with parts
`{"type": "FIELD", "exp": "{sequence}", dataSourceId, jimuFieldName,
"isFromRepeatedDataSourceContext": true}` — data-driven label when the button
sits inside a list card (note the card's DS has a `-dataView_1` suffix and
useDataSources carry `dataViewId`). `linkParam` = link target (page/url).
`styleConfig.themeStyle.quickStyleType`: "primary"/"secondary"/"tertiary",
plus optional `customStyle.regular/hover`.

## Sections + views (tabs inside a page) — donor 47289043 section_1

- Config root `sections`: `{"section_1": {"id", "label", "views":
  ["view_1", ...], "style": {...}}}`.
- Config root `views`: `{"view_1": {"id", "label",
  "layout": {"LARGE": "layout_N"}, "backgroundColor", ...}}` — each view owns
  a layout like a mini-page.
- The section is placed in the page layout as an entry of **type `SECTION`**:
  `{"type": "SECTION", "sectionId": "section_1", "bbox": {...}, "setting":
  {...}}` (instead of type WIDGET).
- Switching views: Esri's views-navigation widget (`widgets/common/
  navigator/`) — not present in any donor yet; with a single view a section
  is just a container.

## FLEX_ROW layouts — donor 47289043 layout_76

Row container layout: `type: "FLEX_ROW"`, content entries carry px
`width`/`height` plus `setting.autoProps: {"height": "CUSTOM", "width":
"STRETCH"}` and `style.alignSelf`; layout-level `setting`:
`justifyContent`, `padding`, `space`. Used inside list cards/containers.

## Search widget (`common/search/`) — donor e2ac3b3c widget_114

`config`: `sourceType: "MapCentric"` ties suggestions to a map widget;
`dataSourceConfigWithMapCentric` keyed by `<mapWidgetId>-<webmapItemId>`, each
source entry has `searchServiceType: "GeocodeService"`,
`useUtility: {"utilityId": "utility_N"}` (a config-root `utilities` entry
pointing at the geocode service URL), `singleLineFieldName: "SingleLine"`,
`outputDataSourceId` (search results are an output DS other widgets can use),
`addressFields`. UI keys: `arrangementStyle: "Style2"`,
`searchResultView: "Result_Panel"`, `maxSuggestions`. Layer-based search
(vs geocode) uses a layer source entry with `searchFields` instead.
Widget may carry `offPanel: true` when it floats on the map.

## Embed widget (`common/embed/`) — donor e2ac3b3c widget_136

Tiny: `config: {"embedType": "url", "expression": "<p>https://...</p>",
"enableLabel": false}` — note the URL is wrapped in a rich-text `<p>`.
`embedType: "code"` embeds raw HTML in `expression` instead. CSP/X-Frame
headers of the target site decide whether it actually renders.

## Select widget + query chaining — donor e2ac3b3c widget_126/100/141

The "selection tool" pattern (select areas on the map, then run spatial
queries against the selection):
- SELECT widget (`common/select/`): `useMapWidgetIds: ["widget_1"]`,
  `config.mapInfo` keyed by `<mapWidgetId>-<webmapItemId>` listing selectable
  layers (`dataSourceItems[].useDataSource` + `jimuLayerViewId`),
  `interactiveTools: {"tools": ["circle", "polygon"], "partiallyWithin":
  true}`. `dataActions.showOnMap` carries custom highlight symbols.
- QUERY widget (`arcgis/query/`): `config.queryItems[]` each with the target
  layer `useDataSource`, an `outputDataSourceId`
  (`<widgetId>_output_<configId>`), `spatialRelations: ["intersects"]`, and
  the key move — `spatialRelationUseDataSources` pointing at the OTHER
  layer's **selection data view**: `{dataSourceId:
  "<childDsId>-selection", mainDataSourceId: "<childDsId>",
  dataViewId: "selection"}`. So: user selects postcodes with the select
  widget → query widget finds features intersecting the selection.
  `resultDisplayFields`, `resultTitleExpression: "{FIELD}"`, `sortOptions`.
- General lesson: every layer DS implicitly has a `-selection` data view
  usable as an input elsewhere.

## Sidebar (`layout/sidebar/`) — donor e2ac3b3c widget_123

A hosting widget with TWO layout slots:
`layouts: {"FIRST": {"LARGE": "layout_A"}, "SECOND": {"LARGE": "layout_B"}}`
(keep both slots — same conversion-walk rule as other hosting widgets).
`config`: `direction: "HORIZONTAL"`, `collapseSide: "FIRST"`, `size:
"338px"`, `resizable`, `overlay`, `toggleBtn` (full styling), `defaultState:
1` (expanded), per-panel background styles. The related `layout/fixed`
"Fixed Panel" (widget_135) is a single-slot container: `config: null`,
`layouts: {"DEFAULT": {...}}`.

## Map companions (donor e2ac3b3c, all wired via `useMapWidgetIds`)

- BOOKMARK (`arcgis/bookmark/`): `bookmarks: []` + `runtimeAddAllow: true`
  = users add their own; `displayFromWeb: true` shows web-map bookmarks.
- DRAW (`arcgis/draw/`): `arrangement: "Toolbar"`, `drawingTools` list,
  `measurementsInfo.enableMeasurements: true` for live segment labels.
- ADD-DATA (`common/add-data/`): `config: {}` — completely empty, works.
- PRINT (`common/print/`): `printServiceType/printTemplateType:
  "CUSTOMIZE"` + `printCustomTemplate[]` (layout, format, dpi, CIM
  `elementOverrides` for legend/north arrow/scale bar). Large config —
  clone whole and rewire the service utility only.

## Dialogs / splash windows (`dialogs` at config root) — donor b6f2c80b

Built by Tristan in-builder July 2026 (clone). Each entry in root `dialogs`:
```json
{"dialog_2": {"id": "dialog_2", "mode": "FIXED", "blockPage": true,
  "sizeMode": {"LARGE": {"position": "MIDDLE_CENTER", "widthMode": "CUSTOM",
                          "heightMode": "CUSTOM", "width": "480px",
                          "height": "432px"}},
  "dialogBackground": {"color": "var(--light)", "fillType": "fill",
                        "image": {"url": ""}},
  "overlayColor": "var(--ref-palette-neutral-1200)",
  "layout": {"LARGE": "layout_208"}, "index": 0, "isSplash": false,
  "border": {"color": "var(--light-300)", "type": "solid", "width": "2px"},
  "label": "Splash 2", "closeWhenClickOverlay": true,
  "interactionType": null, "interactionStyles": null,
  "confirmBeforeClose": true, "alwaysShowConfirmation": false,
  "boxShadow": {"presetStyle": "shadow-lg"}}}
```
- **The splash trigger is on the PAGE, not the dialog**:
  `pages.page_X.autoOpenDialogId: "dialog_2"` auto-opens it on page load.
  `isSplash` stays false even for working splashes.
- `mode: "FIXED"` = centred window (splash-capable). `mode: "ANCHORED"` CANNOT
  auto-open — it needs an anchor widget to attach to (Tristan confirmed:
  anchored + autoOpen does nothing).
- The dialog's `layout` is a normal FIXED layout whose content = the window's
  widgets. Template contents: close X button (top-right 20x20), image, text,
  OK/Cancel buttons.
- **Close wiring**: buttons close the dialog via
  `linkParam: {"linkType": "PAGE", "value": "current_page",
  "openType": "_self"}` — "navigate to current page" = dismiss window.
- `interactionType: "NO_BUTTON"` (from the plain Window template);
  confirmation-button templates populate `interactionStyles`
  (text/buttonText).
- `blockPage: true` + `overlayColor` = modal dim; `closeWhenClickOverlay`.

## Sections with MULTIPLE views + Views Navigation — donor b6f2c80b

section_7 has three views; switching is the navigator widget
(`widgets/common/navigator/`):
```json
"config": {"data": {"type": "AUTO", "section": "section_7",
                     "views": ["view_7", "view_8", "view_9"]},
           "display": {"type": "navButtonGroup", "navStyle": "default",
                        "standard": {"showPageNumber": true,
                                     "previousIcon": {...}, "nextIcon": {...}},
                        "vertical": false, "advanced": false}}
```
- `sections.section_N = {"id", "label", "views": [ids]}`; each view owns a
  layout (`views.view_N.layout.LARGE`) like a mini-page.
- The section is placed in its host layout as `{"type": "SECTION",
  "sectionId": ...}` (works inside a DIALOG layout too — this one lives in a
  window).
- Navigator `data.type: "AUTO"` follows the section it sits nearest;
  `display.type: "navButtonGroup"` = prev/next arrows + page number; menu
  styles also exist (`navStyle`).

## GRID page layouts — donor b6f2c80b layout_214 ("grid page" page_23)

A grid page is a normal page (`mode: FIT_WINDOW`) whose layout has
`type: "GRID"`. Unlike FIXED, content is a TREE of split panels, not a flat
bbox list:
```json
{"type": "GRID",
 "content": {
   "2": {"gridType": 0, "bbox": {"width": 100}, "children": ["4", "7"]},
   "4": {"gridType": 1, "parent": "2", "bbox": {"width": 59.2},
          "children": ["1", "3", "5"]},
   "1": {"type": "WIDGET", "gridType": 3, "parent": "4",
          "bbox": {"width": 33.33}, "widgetId": "widget_438"},
   ...},
 "order": [],
 "setting": {"rootItem": "2", "mainItemId": "widget_436"}}
```
- **Leaf cells**: `gridType: 3` + `type: "WIDGET"` + `widgetId`.
- **Containers**: `gridType: 0` or `1` + `children` — the two values encode
  the split direction, and they ALTERNATE per nesting level (root 0 →
  children 1 → grandchildren 0...), i.e. each nesting flips between
  column-split and row-split.
- `bbox` carries ONLY `width` = the item's size % along its parent's split
  axis (children of one container sum to ~100). Dragging a divider in the
  builder just rewrites these numbers.
- `order` is empty (tree order comes from `children` arrays);
  `setting.rootItem` names the root container, `setting.mainItemId` the
  primary widget.
- When scripting a grid page: build the tree, keep every parent/children
  link consistent, and make sibling widths sum to 100.

## Message actions (`messageConfigs` at config root)

Record-selection in one widget filtering another:
```json
{"messageConfig_3": {"id": "messageConfig_3", "widgetId": "widget_11",
  "messageType": "DATA_RECORDS_SELECTION_CHANGE",
  "actions": [{"actionId": "widget_7-filter-<epoch-ms>", "widgetId": "widget_7",
    "messageWidgetId": "widget_11", "actionName": "filter",
    "config": {"useAnyTriggerData": false,
      "messageUseDataSource": {<source DS + "fields": ["task_id"]>},
      "actionUseDataSource": {<target DS + "fields": ["task_id"]>},
      "sqlExprObj": null, "enabledDataRelationShip": true,
      "connectionType": "SET_CUSTOM_FIELDS"},
    "version": "<portal EXB version, e.g. 1.21.0>", "useDataSources": [<both DSs>]}]}}
```
`SET_CUSTOM_FIELDS` joins source→target on the listed fields (here task_id ->
task_id across two different data sources: the FS layer and the web-map layer).
