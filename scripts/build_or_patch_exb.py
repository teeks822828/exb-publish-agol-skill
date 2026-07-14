r"""Generalised EXB dashboard builder/patcher - the three proven patterns in
one parameterised script (see exb-publish skill, references/recipes.md).

MODE = "new-app"   : create a NEW Web Experience item (no map - Tristan adds
                     maps manually in the builder; for a scripted map see
                     build_supply_exb.py). Header + menu + pre-authored
                     chart-free MEDIUM/SMALL layouts for the first page.
                     Respects EXB_DRY_RUN=1 (writes dryrun_config.json only).
MODE = "add-pages" : pull APP_ID's draft, append the PAGES as new pages with
                     auto-allocated non-colliding ids. Never pushes - writes
                     patched_config.json + newonly_config.json for validation.
MODE = "fill-page" : like add-pages but each PAGES entry names an EXISTING
                     empty page (page="page_15") whose layout gets filled.

Widgets supported per page: title text, single-series charts (donut / column
/ bar, count or avg/sum/min/max stats, optional temporal binning), multi-sheet
tables, filter widgets (string dropdowns + date / date-range). All shapes are
the validated canonical ones from the skill.

Always: validate before pushing -
  propy.bat validate_exb_config.py <output json> [--min-id N]
Push patches with exb_tools.py push (auto-backup, both stores, builder tabs
closed first).

Run: "%LOCALAPPDATA%\Programs\ArcGIS\Pro\bin\Python\Scripts\propy.bat" build_or_patch_exb.py
"""
import copy
import json
import os
import tempfile
import time

from arcgis.gis import GIS

# =========================================================
# USER SETTINGS
# =========================================================

MODE = "add-pages"            # "new-app" | "add-pages" | "fill-page"
PORTAL_CONNECTION = "pro"

# patch modes: the app to patch. new-app: ignored.
APP_ID = "e72e0bd41a904aa0a295477cca7e0132"

# new-app only:
APP_TITLE = "New RO Dashboard"
TAGS = "route optimisation,dashboard"
SNIPPET = "Scripted analytics dashboard."
TARGET_FOLDER = None

# where output json files go
OUT_DIR = r"C:\app\dashboard_vrp\exb_template_out"

# team filter applied to every source with team_filtered=True
TEAM_NAME = "Amenities"

# data sources: key -> feature service item (layer/table 0 is used)
SOURCES = {
    "uv": dict(item="77ee89fe316b4b0a8e048e4dbfd24c4f", team_filtered=False),
    "tasks": dict(item="2ff747270c06495d95af494f9dace595", team_filtered=True),
    "unassigned": dict(item="b0e45c57611e444da96cb3df97b42760",
                       team_filtered=True),
}

# donor for widget shapes (any app with canonical chart/text/table widgets)
DONOR_APP_ITEM_ID = "e72e0bd41a904aa0a295477cca7e0132"
DONOR_CACHE = r"C:\app\dashboard_vrp\Amenities\donor_e72e0bd41a904aa0a295477cca7e0132.json"
DONOR_PIE_WIDGET = "widget_239"
DONOR_SERIAL_WIDGET = "widget_354"
DONOR_OUTPUT_DS = "widget_239_output"
DONOR_TEXT_WIDGET = "widget_2"
DONOR_TABLE_WIDGET = "widget_386"

BLUE = "#2A78D6"

# pages. slots for placements: "title", "chart:<label>", "table:<i>", "filter:<i>"
# chart: kind donut|column|bar; stat=(type,onField,outField) default count;
#        temporal="days"|"months"; slices=[(value,label,color)] for donut
# filter items: kind string_is | date_is | date_range
PAGES = [
    dict(
        page="new", label="AV Dashboard",
        title_html=('<p><strong style="color: rgb(50,50,50); font-size: 22px;">'
                    "Amenities Team &#8212; Abandoned Vehicle Inspections"
                    "</strong></p>"),
        charts=[
            dict(kind="donut", label="Vehicle located at inspection",
                 field="at_location", ds="uv",
                 slices=[("found", "Located", "#2A78D6"),
                         ("not_found", "Not located", "#A8B4C0")]),
            dict(kind="column", label="Inspections by month",
                 field="task_date", ds="uv", temporal="months"),
            dict(kind="column", label="Issue type investigated",
                 field="issue_type", ds="uv"),
            dict(kind="bar", label="Registration status result",
                 field="rego_check", ds="uv"),
            dict(kind="bar", label="Officer workload", field="officer",
                 ds="uv"),
        ],
        tables=[("Inspections table",
                 [("Inspections", "uv",
                   ["task_id", "task_date", "at_location", "issue_type",
                    "rego_check", "uv_sticker", "pin_issued", "requires_tow",
                    "officer", "task_location", "officer_actions"])])],
        filters=[dict(label="AV Filter", ds="uv", items=[
            dict(name="Date Filter", field="task_date", kind="date_range"),
            dict(name="Officer", field="officer", kind="string_is"),
        ])],
        placements=[
            ("title",                                1,  0.5, 48,  5),
            ("chart:Vehicle located at inspection",  1,  6.5, 24, 29),
            ("chart:Inspections by month",          26,  6.5, 36, 29),
            ("chart:Issue type investigated",       63,  6.5, 36, 29),
            ("chart:Registration status result",     1, 36.5, 48.5, 29),
            ("chart:Officer workload",            50.5, 36.5, 48.5, 29),
            ("table:0",                              1, 66.5, 98, 32.5),
            ("filter:0",                            50,  0.5, 49,  5),  # last = on top
        ],
    ),
    dict(
        page="new", label="Planned vs Actual",
        title_html=('<p><strong style="color: rgb(50,50,50); font-size: 22px;">'
                    "Planned vs Actual &#8212; Amenities Team</strong></p>"),
        charts=[
            dict(kind="column",
                 label="Avg actual duration by planned duration (min)",
                 field="task_duration", ds="tasks",
                 stat=("avg", "actual_task_duration", "avg_actual_duration")),
            dict(kind="column", label="Task count by planned duration (min)",
                 field="task_duration", ds="tasks"),
        ],
        tables=[("Planned tasks table",
                 [("Planned tasks", "tasks",
                   ["task_id", "task_desc", "task_duration",
                    "actual_task_duration", "complete", "completed_date",
                    "officer", "address"]),
                  ("Unassigned", "unassigned", None)])],
        filters=[],
        placements=[
            ("title",                                                  1,  0.5, 60, 5),
            ("chart:Avg actual duration by planned duration (min)",    1,  7, 48.5, 43),
            ("chart:Task count by planned duration (min)",          50.5,  7, 48.5, 43),
            ("table:0",                                                1, 52, 98, 46.5),
        ],
    ),
]

EXB_VERSION = os.environ.get("EXB_VERSION", "1.21.0")  # ArcGIS Online, July 2026
DRY_RUN = os.environ.get("EXB_DRY_RUN") == "1"

# =========================================================
# CONNECT, BASE CONFIG, ID ALLOCATION
# =========================================================

gis = GIS(PORTAL_CONNECTION) if PORTAL_CONNECTION == "pro" else GIS(*PORTAL_CONNECTION)
PORTAL_URL = gis.url.rstrip("/")
print(f"Portal: {PORTAL_URL} | user: {gis.users.me.username} | MODE={MODE}"
      + (" | DRY RUN" if DRY_RUN else ""))
os.makedirs(OUT_DIR, exist_ok=True)

if os.path.exists(DONOR_CACHE):
    DONOR = json.load(open(DONOR_CACHE, encoding="utf-8"))
else:
    donor_item = gis.content.get(DONOR_APP_ITEM_ID)
    p = donor_item.resources.get(file="config/config.json", try_json=False,
                                 out_folder=OUT_DIR,
                                 out_file_name="donor_cache.json")
    DONOR = json.load(open(p, encoding="utf-8"))

if MODE == "new-app":
    cfg = {
        "exbVersion": EXB_VERSION, "originExbVersion": EXB_VERSION,
        "mainSizeMode": "LARGE", "theme": "themes/default/",
        "template": "blank", "forBuilderAttributes": {"lockLayout": False},
        "attributes": {"portalUrl": PORTAL_URL},
        "sharedThemeVariables": copy.deepcopy(
            DONOR.get("sharedThemeVariables", {})),
        "widgetsManifest": {}, "pages": {}, "pageStructure": [],
        "layouts": {}, "widgets": {}, "views": {}, "sections": {},
        "dialogs": {}, "messageConfigs": {}, "dataSources": {},
        "timestamp": int(time.time() * 1000),
    }
    wid_next = 1
    lay_next = 100
    ds_next = 1
    page_next = 0
else:
    app = gis.content.get(APP_ID)
    if not app:
        raise SystemExit(f"app not found: {APP_ID}")
    print("Target app:", app.title, "| owner:", app.owner)
    p = app.resources.get(file="config/config.json", try_json=False,
                          out_folder=OUT_DIR, out_file_name="patch_input.json")
    cfg = json.load(open(p, encoding="utf-8"))
    if cfg.get("exbVersion") != EXB_VERSION:
        raise SystemExit(f"exbVersion {cfg.get('exbVersion')} != {EXB_VERSION}")

    def next_free(ids, prefix):
        nums = [int(k.split("_")[-1]) for k in ids
                if k.startswith(prefix) and k.split("_")[-1].isdigit()]
        top = max(nums) if nums else 0
        return (top // 100 + 1) * 100  # round up to a clean block

    wid_next = next_free(cfg["widgets"], "widget")
    lay_next = next_free(cfg["layouts"], "layout")
    ds_next = next_free(cfg["dataSources"], "dataSource")
    page_next = next_free(cfg["pages"], "page")
    print(f"free id blocks: widget_{wid_next}+ layout_{lay_next}+ "
          f"dataSource_{ds_next}+ page_{page_next}+")

WIDGET_ID_FLOOR = wid_next  # for the validator hint printed at the end

# =========================================================
# DATA SOURCES
# =========================================================

ESRI2JIMU = {
    "esriFieldTypeOID": "NUMBER", "esriFieldTypeInteger": "NUMBER",
    "esriFieldTypeSmallInteger": "NUMBER", "esriFieldTypeDouble": "NUMBER",
    "esriFieldTypeSingle": "NUMBER", "esriFieldTypeString": "STRING",
    "esriFieldTypeDate": "DATE", "esriFieldTypeGlobalID": "STRING",
    "esriFieldTypeGUID": "STRING",
}


class Src:
    def __init__(self, key, item_id, ds_id, team_filtered):
        self.key = key
        self.item = gis.content.get(item_id)
        if not self.item:
            raise SystemExit(f"item not found: {item_id} ({key})")
        lyrs = list(self.item.layers or []) + list(self.item.tables or [])
        if not lyrs:
            raise SystemExit(f"no layers/tables in item {item_id} ({key})")
        self.lyr = lyrs[0]
        self.layer_id = str(self.lyr.properties.id)
        self.url = self.lyr.url
        self.fs_url = self.item.url
        self.geometry = getattr(self.lyr.properties, "geometryType", None)
        self.fields = [dict(f) for f in self.lyr.properties.fields]
        self.by_name = {f["name"]: f for f in self.fields}
        self.oid = next(f["name"] for f in self.fields
                        if f["type"] == "esriFieldTypeOID")
        self.ds_id = ds_id
        self.layer_ds = f"{ds_id}-{self.layer_id}"
        self.team_filtered = team_filtered and "team_name" in self.by_name
        print(f"{key}: {self.url} | {self.geometry or 'table'}"
              f"{' | filtered to ' + TEAM_NAME if self.team_filtered else ''}")

    def alias(self, name):
        return self.by_name[name].get("alias") or name

    def jimu_field(self, f, visible=False):
        return {"jimuName": f["name"], "name": f["name"],
                "type": ESRI2JIMU.get(f["type"], "STRING"),
                "esriType": f["type"], "alias": f.get("alias") or f["name"],
                "format": None,
                "visible": visible, "editable": False, "editAuthority": False}

    def use_ds(self, xfields):
        return [{"dataSourceId": self.layer_ds, "mainDataSourceId": self.layer_ds,
                 "rootDataSourceId": self.ds_id, "fields": xfields}]

    def child_json(self):
        child = {"id": self.layer_ds, "type": "FEATURE_LAYER",
                 "sourceLabel": self.item.title, "url": self.url,
                 "layerId": self.layer_id,
                 "portalUrl": PORTAL_URL, "itemId": self.item.id}
        if self.geometry:
            child["geometryType"] = self.geometry
        if self.team_filtered:
            child["query"] = {
                "id": "default", "label": self.item.title,
                "where": {
                    "logicalOperator": "AND",
                    "parts": [{
                        "type": "SINGLE", "jimuFieldName": "team_name",
                        "operator": "STRING_OPERATOR_IS",
                        "valueOptions": {
                            "isValid": True, "sourceType": "USER_INPUT",
                            "inputEditor": "TEXT_BOX",
                            "value": [{"value": TEAM_NAME,
                                       "label": TEAM_NAME}]},
                        "displayType": "NONE", "askForValueOptions": None,
                        "displayLabel": None, "caseSensitive": False}],
                    "sql": f"LOWER(team_name) = '{TEAM_NAME.lower()}'",
                    "displaySQL": f"(team_name = '{TEAM_NAME}')"}}
        return child

    def root_json(self):
        return {"id": self.ds_id, "type": "FEATURE_SERVICE",
                "sourceLabel": self.item.title,
                "itemId": self.item.id, "portalUrl": PORTAL_URL,
                "url": self.fs_url,
                "childDataSourceJsons": {self.layer_id: self.child_json()}}


SRC = {}
for key, spec in SOURCES.items():
    ds_id = f"dataSource_{ds_next}"
    ds_next += 1
    assert ds_id not in cfg["dataSources"], f"ds id taken: {ds_id}"
    SRC[key] = Src(key, spec["item"], ds_id, spec.get("team_filtered", False))
    cfg["dataSources"][ds_id] = SRC[key].root_json()

# fail fast on any misspelt field
for pg in PAGES:
    for c in pg.get("charts", []):
        if c["field"] not in SRC[c["ds"]].by_name:
            raise SystemExit(f"Chart field not on {c['ds']}: {c['field']}")
        if c.get("stat") and c["stat"][1] not in SRC[c["ds"]].by_name:
            raise SystemExit(f"Stat field not on {c['ds']}: {c['stat'][1]}")
        if c.get("stat"):
            null_check = SRC[c["ds"]].lyr.query(
                where="1=1" if not SRC[c["ds"]].team_filtered
                else f"team_name = '{TEAM_NAME}'",
                out_statistics=[{"statisticType": "count",
                                 "onStatisticField": c["stat"][1],
                                 "outStatisticFieldName": "n"}],
                return_geometry=False)
            n = null_check.features[0].attributes.get("n") or 0
            if n == 0:
                print(f"  WARNING: stat field {c['stat'][1]} has NO non-null "
                      f"values in scope - chart '{c['label']}' will be empty "
                      f"until data arrives")
    for _, sheets in pg.get("tables", []):
        for _, ds_key, flds in sheets:
            for nfield in (flds or []):
                if nfield not in SRC[ds_key].by_name:
                    raise SystemExit(f"Table field not on {ds_key}: {nfield}")
    for f in pg.get("filters", []):
        for it in f["items"]:
            if it["field"] not in SRC[f["ds"]].by_name:
                raise SystemExit(f"Filter field not on {f['ds']}: {it['field']}")

# =========================================================
# WIDGET BUILDERS (canonical shapes)
# =========================================================

PIE_DONOR = DONOR["widgets"][DONOR_PIE_WIDGET]
SERIAL_DONOR = DONOR["widgets"][DONOR_SERIAL_WIDGET]
OUTPUT_DS_DONOR = DONOR["dataSources"][DONOR_OUTPUT_DS]
TEMPORAL_UNITS = {"days": "esriTimeUnitsDays", "months": "esriTimeUnitsMonths"}
FILTER_ICON = {
    "svg": ('<svg xmlns="http://www.w3.org/2000/svg" fill="none" '
            'viewBox="0 0 16 16"><path fill="#000" fill-rule="evenodd" '
            'd="M15 1.53V0H1v1.53h.07l5.374 5.288v6.121l2.26 2.224a.5.5 0 0 0 '
            '.852-.356V6.825l5.382-5.295zM2 1h12v.049L8.556 6.406l-.001 '
            '7.207-1.111-1.093V6.399L2 1.042z" clip-rule="evenodd"></path></svg>'),
    "properties": {"color": "", "filename": "Filter",
                   "originalName": "filter.svg", "inlineSvg": True, "size": 14},
}

widgets = cfg["widgets"]
data_sources = cfg["dataSources"]
new_widget_ids = []


def new_wid():
    global wid_next
    wid = f"widget_{wid_next}"
    wid_next += 1
    assert wid not in widgets, f"widget id taken: {wid}"
    new_widget_ids.append(wid)
    return wid


def new_lid():
    global lay_next
    lid = f"layout_{lay_next}"
    lay_next += 1
    assert lid not in cfg["layouts"], f"layout id taken: {lid}"
    return lid


def add_output_ds(wid, src, xfield, label, stat_field, stat_esri_type,
                  stat_on):
    out = copy.deepcopy(OUTPUT_DS_DONOR)
    out["id"] = f"{wid}_output"
    out["label"] = label + " statistics"
    # NEVER add a "fields" key on originDataSources (mobile-convert freeze)
    out["originDataSources"] = [{
        "dataSourceId": src.layer_ds, "mainDataSourceId": src.layer_ds,
        "rootDataSourceId": src.ds_id}]
    sch = out["schema"]
    sch["label"] = label + " statistics"
    gk = next(k for k in sch["fields"]
              if k != "__outputid__" and not k.startswith("count_"))
    old_group = sch["fields"].pop(gk)
    esri = src.by_name[xfield]["type"]
    sk = next(k for k in sch["fields"] if k.startswith("count_"))
    old_stat = sch["fields"].pop(sk)
    sch["fields"][xfield] = {**old_group, "jimuName": xfield, "name": xfield,
                             "alias": src.alias(xfield),
                             "originFields": [xfield],
                             "type": ESRI2JIMU.get(esri, "STRING"),
                             "esriType": esri}
    # originFields must be the TRUE origin field (donor leftover trap: the
    # builder rewrites e.g. ["objectid"] -> ["OBJECTID"]/["condition_score"])
    sch["fields"][stat_field] = {**old_stat, "jimuName": stat_field,
                                 "name": stat_field, "alias": stat_field,
                                 "originFields": [stat_on],
                                 "type": "NUMBER", "esriType": stat_esri_type}
    assert out["id"] not in data_sources
    data_sources[out["id"]] = out


def base_chart(donor, label, xfield, src, stat):
    stat_type, stat_on, stat_out = stat
    wid = new_wid()
    w = copy.deepcopy(donor)
    w["id"], w["label"] = wid, label
    w.pop("layouts", None)
    w.pop("style", None)
    w.pop("enableDataAction", None)
    w["config"].pop("messages", None)
    w["config"].pop("options", None)
    w["config"].setdefault("tools", {})["cursorEnable"] = True
    wc = w["config"]["webChart"]
    q = wc["dataSource"]["query"]
    q["groupByFieldsForStatistics"] = [xfield]
    q["outStatistics"] = [{"statisticType": stat_type,
                           "onStatisticField": stat_on,
                           "outStatisticFieldName": stat_out}]
    q.pop("where", None)
    wc["series"] = wc["series"][:1]
    s = wc["series"][0]
    s["x"], s["y"], s["id"], s["name"] = xfield, stat_out, stat_on, stat_on
    s.pop("query", None)
    wc.setdefault("orderOptions", {})["orderByFields"] = [f"{xfield} ASC"]
    wc.setdefault("legend", {})["visible"] = True
    if wc.get("title", {}).get("content"):
        wc["title"]["content"]["text"] = label
        wc["title"]["visible"] = True
    w["useDataSources"] = src.use_ds([xfield, src.oid] +
                                     ([stat_on] if stat_on != src.oid else []))
    w["outputDataSources"] = [f"{wid}_output"]
    add_output_ds(wid, src, xfield, label, stat_out,
                  "esriFieldTypeDouble" if stat_type != "count"
                  else "esriFieldTypeInteger", stat_on)
    widgets[wid] = w
    return wid, w


def build_chart(spec, slots):
    src = SRC[spec["ds"]]
    stat = spec.get("stat") or ("count", src.oid, f"count_of_{src.oid}")
    if spec["kind"] == "donut":
        wid, w = base_chart(PIE_DONOR, spec["label"], spec["field"], src, stat)
        s = w["config"]["webChart"]["series"][0]
        donor_slice = copy.deepcopy(s["slices"][0]) if s.get("slices") else None
        s["slices"] = []
        for sid, slabel, colour in spec.get("slices", []):
            sl = copy.deepcopy(donor_slice)
            sl["sliceId"], sl["label"] = sid, slabel
            sl["fillSymbol"]["color"] = colour
            s["slices"].append(sl)
        s["innerRadius"] = 60
        w["config"]["template"] = "donut"
        w["config"]["webChart"]["id"] = "donut"
    else:
        wid, w = base_chart(SERIAL_DONOR, spec["label"], spec["field"], src,
                            stat)
        rotated = spec["kind"] == "bar"
        w["config"]["template"] = "bar" if rotated else "column"
        wc = w["config"]["webChart"]
        wc["rotated"] = rotated
        wc["id"] = w["config"]["template"]
        wc["stackedType"] = "sideBySide"
        s = wc["series"][0]
        s["hideOversizedStackedLabels"] = False
        s["fillSymbol"]["color"] = BLUE
        s["binTemporalData"] = bool(spec.get("temporal"))
        if len(wc.get("axes", [])) > 1:
            wc["axes"][1]["valueFormat"]["intlOptions"][
                "maximumFractionDigits"] = 1 if stat[0] == "avg" else 0
        if spec.get("temporal"):
            s.update({"timeIntervalSize": 1,
                      "timeIntervalUnits": TEMPORAL_UNITS[spec["temporal"]],
                      "timeAggregationType": "equalIntervalsFromStartTime",
                      "trimIncompleteTimeInterval": False,
                      "nullPolicy": "null",
                      # EXB >= 1.21 reads ONLY this key; the legacy keys
                      # above are ignored (blank chart without it - trap 4b)
                      "temporalBinning": {"size": 1,
                                          "unit": spec["temporal"]}})
            wc["axes"][0]["valueFormat"] = {"type": "date", "intlOptions": {}}
    slots[f"chart:{spec['label']}"] = wid


def build_title(html, slots):
    w = copy.deepcopy(DONOR["widgets"][DONOR_TEXT_WIDGET])
    wid = new_wid()
    w["id"], w["label"] = wid, "Title " + wid
    w.pop("layouts", None)
    w.pop("useDataSources", None)
    w["config"]["text"] = html
    w["config"].setdefault("style", {})["color"] = "#323232"
    widgets[wid] = w
    slots["title"] = wid


def build_table(label, sheet_specs, idx, slots):
    w = copy.deepcopy(DONOR["widgets"][DONOR_TABLE_WIDGET])
    wid = new_wid()
    w["id"], w["label"] = wid, label
    w.pop("layouts", None)
    w.pop("outputDataSources", None)
    donor_sheet = w["config"]["layersConfig"][0]
    sheets, use = [], []
    for n, (sheet_name, ds_key, flds) in enumerate(sheet_specs):
        src = SRC[ds_key]
        curated = flds or [f["name"] for f in src.fields
                           if f["type"] != "esriFieldTypeGlobalID"]
        lc = copy.deepcopy(donor_sheet)
        lc["id"] = f"{src.layer_ds}-{n + 1}"
        lc["name"] = sheet_name
        lc["useDataSource"] = {"dataSourceId": src.layer_ds,
                               "mainDataSourceId": src.layer_ds,
                               "rootDataSourceId": src.ds_id,
                               "fields": curated}
        lc["allFields"] = [src.jimu_field(f) for f in src.fields]
        lc["tableFields"] = [src.jimu_field(src.by_name[x], visible=True)
                             for x in curated]
        lc["searchFields"] = [f for f in lc.get("searchFields", [])
                              if f in src.by_name]
        lc.pop("updateText", None)
        sheets.append(lc)
        use.append(lc["useDataSource"])
    w["config"]["layersConfig"] = sheets
    w["useDataSources"] = use
    widgets[wid] = w
    slots[f"table:{idx}"] = wid


FILTER_KINDS = {
    # kind -> (operator, sourceType, inputEditor, cascade, displaySQL fmt)
    "string_is": ("STRING_OPERATOR_IS", "UNIQUE", "SIMPLE_SELECT", "NONE",
                  "({alias} = ?)"),
    "date_is": ("DATE_OPERATOR_IS_ON", "UNIQUE", "SIMPLE_SELECT", "NONE",
                "({alias} is on ?)"),
    "date_range": ("DATE_OPERATOR_IS_BETWEEN", "USER_INPUT",
                   "DOUBLE_DATE_PICKER", None, "({alias} is between ? and ?)"),
}


def build_filter(spec, idx, slots):
    src = SRC[spec["ds"]]
    items = []
    all_fields = []
    for it in spec["items"]:
        op, stype, editor, cascade, dsql = FILTER_KINDS[it["kind"]]
        all_fields.append(it["field"])
        items.append({
            "type": "SINGLE", "name": it["name"],
            "useDataSources": src.use_ds([it["field"]]),
            "icon": copy.deepcopy(FILTER_ICON),
            "sqlExprObj": {
                "logicalOperator": "AND",
                "parts": [{
                    "type": "SINGLE", "jimuFieldName": it["field"],
                    "operator": op,
                    "valueOptions": {"isValid": True, "sourceType": stype,
                                     "inputEditor": editor, "value": None},
                    "displayType": "USE_ASK_FOR_VALUE",
                    "askForValueOptions": {"label": None, "display": "BLOCK",
                                           "hint": "", "cascade": cascade},
                    "displayLabel": None, "caseSensitive": False}],
                "sql": "",
                "displaySQL": dsql.format(alias=src.alias(it["field"]))},
            "autoApplyWhenWidgetOpen": False,
            # always-open controls: expanding items get CLIPPED at the widget
            # bbox in FIXED layouts (trap 10b) - prefer one item per filter
            # widget, ~12-14% page height, side by side
            "collapseFilterExprs": it.get("collapse", False)})
    wid = new_wid()
    widgets[wid] = {
        "uri": "widgets/common/filter/", "version": EXB_VERSION,
        "label": spec.get("label", "Filter"), "id": wid,
        "config": {"logicalOperator": "AND", "filterItems": items,
                   "arrangeType": "BLOCK", "triggerType": "TOGGLE",
                   "omitInternalStyle": False, "resetAll": False,
                   "turnOffAll": False},
        "useDataSources": src.use_ds(sorted(set(all_fields))),
    }
    slots[f"filter:{idx}"] = wid


def entry(widget_id, left, top, width, height):
    return {"type": "WIDGET", "widgetId": widget_id,
            "bbox": {"left": f"{left}%", "top": f"{top}%",
                     "width": f"{width}%", "height": f"{height}%",
                     "right": f"{round(100 - left - width, 2)}%",
                     "bottom": f"{round(100 - top - height, 2)}%"},
            "setting": {"autoProps": {"left": False, "right": True,
                                      "top": False, "bottom": True},
                        "vCenter": False, "hCenter": False,
                        "effect": {"SCROLL_IN": {"type": "NONE",
                                                 "option": {"direction": None}}}}}


def layout_from(placements, slots):
    content = {}
    for i, (slot, left, top, width, height) in enumerate(placements):
        if slot not in slots:
            raise SystemExit(f"placement slot has no widget: {slot}")
        content[str(i)] = entry(slots[slot], left, top, width, height)
    return {"type": "FIXED", "content": content,
            "order": [str(i) for i in range(len(placements))]}


# =========================================================
# BUILD PAGES
# =========================================================

first_page_slots = None
for pg in PAGES:
    slots = {}
    build_title(pg["title_html"], slots)
    for c in pg.get("charts", []):
        build_chart(c, slots)
    for i, (tlabel, sheets) in enumerate(pg.get("tables", [])):
        build_table(tlabel, sheets, i, slots)
    for i, f in enumerate(pg.get("filters", [])):
        build_filter(f, i, slots)
    if first_page_slots is None:
        first_page_slots = dict(slots)

    if pg["page"] == "new":
        pid = f"page_{page_next}"
        page_next += 1
        assert pid not in cfg["pages"], f"page id taken: {pid}"
        lid = new_lid()
        cfg["layouts"][lid] = layout_from(pg["placements"], slots)
        cfg["pages"][pid] = {"id": pid, "type": "NORMAL",
                             "mode": "FIT_WINDOW",
                             "layout": {"LARGE": lid},
                             "isDefault": not cfg["pageStructure"],
                             "isVisible": True, "label": pg["label"],
                             "header": True, "footer": False,
                             "bodyBackgroundColor": "#ffffff"}
        cfg["pageStructure"] = list(cfg["pageStructure"]) + [{pid: []}]
        pg["_page_id"], pg["_layout_id"] = pid, lid
    else:  # fill-page: existing empty page
        pid = pg["page"]
        assert pid in cfg["pages"], f"{pid} missing"
        lid = cfg["pages"][pid]["layout"]["LARGE"]
        lay = cfg["layouts"][lid]
        assert not lay.get("content"), \
            f"{lid} on {pid} is not empty - aborting"
        filled = layout_from(pg["placements"], slots)
        lay["content"], lay["order"] = filled["content"], filled["order"]
        pg["_page_id"], pg["_layout_id"] = pid, lid
    print(f"page {pg['_page_id']} '{pg['label']}': "
          f"{len(pg['placements'])} widgets on {pg['_layout_id']}")

# header + menu: required for multi-page navigation
if not cfg.get("header"):
    menu_id = new_wid()
    widgets[menu_id] = {"uri": "widgets/common/menu/",
                        "version": EXB_VERSION, "label": "Menu",
                        "id": menu_id,
                        "config": {"type": "nav", "vertical": False,
                                   "menuStyle": "underline", "advanced": True,
                                   "variant": {"item": {"default": {
                                       "color": "#ffffff", "bold": True}}}}}
    hlid = new_lid()
    cfg["layouts"][hlid] = {"type": "FIXED",
                            "content": {"0": entry(menu_id, 2, 20, 70, 60)},
                            "order": ["0"]}
    cfg["header"] = {"layout": {"LARGE": hlid}, "height": {"LARGE": 50},
                     "backgroundColor": "var(--info-800)"}
    print("header + menu created")
else:
    print("existing header kept (new pages appear in its menu automatically)")

# new-app: pre-author chart-free MEDIUM/SMALL layouts for the first page so
# the builder's racy custom-device conversion never has to run
if MODE == "new-app" and PAGES:
    mob_slots = [s for s in ("title", "filter:0", "table:0")
                 if s in first_page_slots]
    tops = {"title": (2, 0.5, 96, 4), "table:0": (0, 12, 100, 87),
            "filter:0": (2, 5, 96, 6)}
    content, order = {}, []
    # order: title, table, filter LAST (z-order)
    seq = [s for s in ("title", "table:0", "filter:0") if s in mob_slots]
    for i, s in enumerate(seq):
        content[str(i)] = entry(first_page_slots[s], *tops[s])
        order.append(str(i))
    m_id, s_id = new_lid(), new_lid()
    cfg["layouts"][m_id] = {"type": "FIXED",
                            "content": copy.deepcopy(content),
                            "order": list(order)}
    cfg["layouts"][s_id] = {"type": "FIXED",
                            "content": copy.deepcopy(content),
                            "order": list(order)}
    first_pid = PAGES[0]["_page_id"]
    cfg["pages"][first_pid]["layout"]["MEDIUM"] = m_id
    cfg["pages"][first_pid]["layout"]["SMALL"] = s_id

# canonical chart contract asserts on everything we added
for wid in new_widget_ids:
    w = widgets[wid]
    if "common/chart" not in w.get("uri", ""):
        continue
    wc = w["config"]["webChart"]
    assert len(wc["series"]) == 1
    assert "query" not in wc["series"][0]
    assert "where" not in wc["dataSource"]["query"]
    assert wc["orderOptions"]["orderByFields"] == \
        [f"{wc['dataSource']['query']['groupByFieldsForStatistics'][0]} ASC"]
    for out in w["outputDataSources"]:
        assert all("fields" not in o
                   for o in data_sources[out]["originDataSources"])

# =========================================================
# OUTPUT
# =========================================================

cfg_text = json.dumps(cfg)

if MODE == "new-app":
    if DRY_RUN:
        out = os.path.join(OUT_DIR, "dryrun_config.json")
        open(out, "w", encoding="utf-8").write(cfg_text)
        print("\nDRY RUN complete - no Portal items created.")
        print("Config written to:", out)
        raise SystemExit(0)
    keywords = ["EXB Experience", "JavaScript",
                f"publishVersion:{EXB_VERSION}", "Ready To Use",
                "status: Published", f"version:{EXB_VERSION}",
                "Web Application", "Web Experience",
                "Web Mapping Application", "Web Page", "Web Site"]
    app_item = gis.content.add({
        "title": APP_TITLE, "type": "Web Experience",
        "typeKeywords": keywords, "tags": TAGS, "snippet": SNIPPET,
        "text": cfg_text}, folder=TARGET_FOLDER)
    tmp = os.path.join(tempfile.mkdtemp(), "config.json")
    open(tmp, "w", encoding="utf-8").write(cfg_text)
    app_item.resources.add(file=tmp, folder_name="config",
                           file_name="config.json")
    app_url = (f"{PORTAL_URL}/apps/experiencebuilder/experience"
               f"?id={app_item.id}")
    app_item.update(item_properties={"url": app_url})
    print("\nDONE\nViewer :", app_url)
    print("Builder:", f"{PORTAL_URL}/apps/experiencebuilder/builder/"
                      f"?id={app_item.id}")
else:
    full = os.path.join(OUT_DIR, "patched_config.json")
    open(full, "w", encoding="utf-8").write(cfg_text)
    newonly = {"exbVersion": EXB_VERSION,
               "widgets": {w: widgets[w] for w in new_widget_ids},
               "dataSources": data_sources}
    sub = os.path.join(OUT_DIR, "newonly_config.json")
    open(sub, "w", encoding="utf-8").write(json.dumps(newonly))
    print("\nPatched config :", full)
    print("Validator file :", sub,
          f"(or validate the full file with --min-id {WIDGET_ID_FLOOR})")
    print("New widgets:", new_widget_ids)
    print("Nothing pushed. Validate, then push with exb_tools.py push",
          APP_ID)
