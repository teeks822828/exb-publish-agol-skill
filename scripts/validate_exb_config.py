r"""Validate an EXB app config against the known trap list (see SKILL.md).

Run with ArcGIS Pro python (needs the portal to read layer schemas):
  propy.bat validate_exb_config.py <itemid>
  propy.bat validate_exb_config.py <path\to\config.json>
  propy.bat validate_exb_config.py <config> --widgets widget_400,widget_401
  propy.bat validate_exb_config.py <config> --min-id 400

--widgets / --min-id scope the per-widget checks to script-added widgets so
a patched PRODUCTION app doesn't flood the report with its pre-existing
builder-made widgets (split-series charts etc. work at runtime but fail our
canonical script constraints on purpose). Structural checks (hosting slots,
z-order) always run on everything.

Checks every chart and table widget:
  charts: group/sort fields exist on the layer, single series with no
          per-series query, series y == outStatisticFieldName, temporal
          contract complete when date-binned, output data source consistent
  tables: all referenced fields exist, tableFields carry visible flags,
          at least one visible column, no donor 'updateText' leftover
Exit code 1 if any FAIL.
"""
import json
import os
import re
import sys

from arcgis.gis import GIS
from arcgis.features import FeatureLayer

failures = []
warnings = []


def ok(msg):
    print(f"  [PASS] {msg}")


def fail(msg):
    failures.append(msg)
    print(f"  [FAIL] {msg}")


def warn(msg):
    warnings.append(msg)
    print(f"  [warn] {msg}")


def load_config(arg, gis):
    if os.path.isfile(arg):
        return json.load(open(arg, encoding="utf-8"))
    item = gis.content.get(arg)
    if not item:
        sys.exit(f"not a file and not an item id: {arg}")
    import tempfile
    p = item.resources.get(file="config/config.json", try_json=False,
                           out_folder=tempfile.mkdtemp(),
                           out_file_name="config.json")
    print(f"validating DRAFT config of '{item.title}' ({item.id})")
    return json.load(open(p, encoding="utf-8"))


class LayerResolver:
    """dataSourceId -> set of field names (+ field types) on the actual layer."""

    def __init__(self, cfg, gis):
        self.gis = gis
        self.url_cache = {}
        self.children = {}  # child ds id -> url
        for root in cfg.get("dataSources", {}).values():
            for child in (root.get("childDataSourceJsons") or {}).values():
                if child.get("url"):
                    self.children[child["id"]] = child["url"]
            if root.get("url") and root.get("type") == "FEATURE_LAYER":
                self.children[root["id"]] = root["url"]

    def fields(self, ds_id):
        url = self.children.get(ds_id)
        if not url:
            return None
        if url not in self.url_cache:
            props = FeatureLayer(url, gis=self.gis).properties
            self.url_cache[url] = {f["name"]: f["type"] for f in props.fields}
        return self.url_cache[url]


def main_ds_id(use_data_sources):
    if not use_data_sources:
        return None
    return use_data_sources[0].get("mainDataSourceId")


def exb_minor(cfg):
    try:
        parts = (cfg.get("exbVersion") or "0.0").split(".")
        return int(parts[0]) * 100 + int(parts[1])
    except (ValueError, IndexError):
        return 0


def check_chart(wid, w, cfg, resolver):
    print(f"chart {wid} ({w.get('label')}):")
    ds_id = main_ds_id(w.get("useDataSources"))
    fields = resolver.fields(ds_id) if ds_id else None
    if fields is None:
        fail(f"cannot resolve data source '{ds_id}' to a layer url")
        return
    wc = w["config"]["webChart"]
    q = wc.get("dataSource", {}).get("query", {})
    groups = q.get("groupByFieldsForStatistics", [])
    stats = q.get("outStatistics", [])
    stat_out = stats[0]["outStatisticFieldName"] if stats else None

    for g in groups:
        if g in fields:
            ok(f"group field '{g}' exists")
        else:
            fail(f"group field '{g}' NOT on layer")
    if "where" in q:
        warn(f"query has where clause: {q['where']!r} - donor leftover?")

    series = wc.get("series", [])
    if len(series) != 1:
        fail(f"{len(series)} series - split-by donor leftover (keep series[0] only)")
    for i, s in enumerate(series):
        if "query" in s:
            fail(f"series[{i}] has per-series query {json.dumps(s['query'])[:60]} - donor split leftover")
    s = series[0] if series else {}

    if s.get("type") == "pieSeries" or not stats:
        pass
    if stat_out and s.get("y") not in (stat_out,):
        fail(f"series y '{s.get('y')}' != outStatisticFieldName '{stat_out}'")
    elif stat_out:
        ok(f"series y == '{stat_out}'")
    if groups and s.get("x") != groups[0]:
        fail(f"series x '{s.get('x')}' != group field '{groups[0]}'")

    for ob in (wc.get("orderOptions") or {}).get("orderByFields", []):
        f = re.split(r"\s+", ob.strip())[0]
        if f in fields or f == stat_out:
            ok(f"orderBy field '{f}' valid")
        else:
            fail(f"orderBy field '{f}' NOT on layer (donor leftover)")

    if s.get("binTemporalData"):
        need = {"timeIntervalUnits", "timeAggregationType",
                "trimIncompleteTimeInterval", "nullPolicy"}
        missing = sorted(need - set(s))
        if missing:
            fail(f"temporal chart missing {missing}")
        if not s.get("timeIntervalSize"):
            fail(f"temporal chart timeIntervalSize={s.get('timeIntervalSize')!r} (must be >= 1)")
        axes = wc.get("axes") or []
        vf = axes[0].get("valueFormat", {}) if axes else {}
        if vf.get("type") != "date":
            fail(f"temporal chart axes[0].valueFormat.type '{vf.get('type')}' (must be 'date')")
        if groups and fields.get(groups[0]) != "esriFieldTypeDate":
            fail(f"temporal group field '{groups[0]}' is {fields.get(groups[0])}, not a date field")
        # EXB >= 1.21 reads ONLY series.temporalBinning; the legacy keys are
        # ignored and the chart renders empty axes silently (trap 4b)
        tb = s.get("temporalBinning")
        if exb_minor(cfg) >= 121:
            if not isinstance(tb, dict) or not tb.get("size") \
                    or not tb.get("unit"):
                fail(f"temporal chart missing series.temporalBinning "
                     f"{{size, unit}} (required on EXB >= 1.21; chart "
                     f"renders EMPTY without it): {tb!r}")
            else:
                ok(f"temporalBinning present ({tb['size']} {tb['unit']})")
        if not missing and s.get("timeIntervalSize") and vf.get("type") == "date":
            ok("temporal contract complete")

    for out_id in w.get("outputDataSources", []):
        out = cfg.get("dataSources", {}).get(out_id)
        if not out:
            fail(f"output data source '{out_id}' missing from dataSources")
            continue
        sch = set(out.get("schema", {}).get("fields", {}))
        for needed in (groups[:1] + ([stat_out] if stat_out else [])):
            if needed not in sch:
                fail(f"output DS '{out_id}' schema missing '{needed}'")
        else:
            ok(f"output DS '{out_id}' schema consistent")
        # a fields key here hangs the builder's custom-mobile conversion
        bad = [o for o in out.get("originDataSources", []) if "fields" in o]
        if bad:
            fail(f"output DS '{out_id}' originDataSources has 'fields' key "
                 f"(freezes custom-device layout conversion - remove it)")
        else:
            ok(f"output DS '{out_id}' originDataSources clean")


def check_table(wid, w, resolver):
    print(f"table {wid} ({w.get('label')}):")
    for n, lc in enumerate(w["config"].get("layersConfig", [])):
        ds_id = (lc.get("useDataSource") or {}).get("mainDataSourceId")
        fields = resolver.fields(ds_id) if ds_id else None
        if fields is None:
            fail(f"sheet {n}: cannot resolve data source '{ds_id}'")
            continue
        for group, names in [
            ("useDataSource.fields", (lc.get("useDataSource") or {}).get("fields", [])),
            ("searchFields", lc.get("searchFields", [])),
            ("tableFields", [f.get("name") for f in lc.get("tableFields", [])]),
        ]:
            bad = [x for x in names if x not in fields]
            if bad:
                fail(f"sheet {n}: {group} reference missing fields {bad}")
            else:
                ok(f"sheet {n}: all {group} exist ({len(names)})")
        tf = lc.get("tableFields", [])
        no_flag = [f.get("name") for f in tf if "visible" not in f]
        if no_flag:
            fail(f"sheet {n}: tableFields missing 'visible' flag: {no_flag} (columns won't display)")
        elif tf and not any(f.get("visible") for f in tf):
            fail(f"sheet {n}: no tableFields are visible")
        elif tf:
            ok(f"sheet {n}: {sum(1 for f in tf if f.get('visible'))} visible columns")
        if "updateText" in lc:
            warn(f"sheet {n}: donor 'updateText' leftover present")


def check_filter(wid, w, resolver):
    print(f"filter {wid} ({w.get('label')}):")
    items = w["config"].get("filterItems", [])
    if not items:
        warn("no filterItems configured (empty filter widget)")
        return
    for n, item in enumerate(items):
        ds_id = main_ds_id(item.get("useDataSources"))
        fields = resolver.fields(ds_id) if ds_id else None
        if fields is None:
            fail(f"item {n}: cannot resolve data source '{ds_id}'")
            continue
        parts = (item.get("sqlExprObj") or {}).get("parts", [])
        bad = [p.get("jimuFieldName") for p in parts
               if p.get("jimuFieldName") not in fields]
        if bad:
            fail(f"item {n} '{item.get('name')}': sqlExprObj fields not on layer: {bad}")
        else:
            ok(f"item {n} '{item.get('name')}': all {len(parts)} filter fields exist")
        # a BETWEEN date operator needs the two-box editor; a single-date
        # editor renders an empty control (found on the AV date-range filter)
        for p in parts:
            op = p.get("operator", "")
            ed = (p.get("valueOptions") or {}).get("inputEditor")
            if op in ("DATE_OPERATOR_IS_BETWEEN", "DATE_OPERATOR_IS_NOT_BETWEEN"):
                if ed != "DOUBLE_DATE_PICKER":
                    fail(f"item {n}: {op} paired with inputEditor '{ed}' "
                         f"(must be DOUBLE_DATE_PICKER or the control is empty)")
                else:
                    ok(f"item {n}: date-range editor pairing correct")


def check_message_configs(cfg, resolver):
    mcs = cfg.get("messageConfigs", {})
    if not mcs:
        return
    print("messageConfigs:")
    for mid, mc in mcs.items():
        for act in mc.get("actions", []):
            for key in ("messageUseDataSource", "actionUseDataSource"):
                uds = (act.get("config") or {}).get(key)
                if not uds:
                    continue
                fields = resolver.fields(uds.get("mainDataSourceId"))
                if fields is None:
                    # web-map child DSs nest deeper than the resolver walks;
                    # only a missing ROOT is definitely a bug
                    if uds.get("rootDataSourceId") in cfg.get("dataSources", {}):
                        warn(f"{mid}: {key} child DS not resolvable to a "
                             f"layer url (web-map nesting) - check manually")
                    else:
                        fail(f"{mid}: {key} root data source missing from config")
                    continue
                bad = [f for f in uds.get("fields", []) if f not in fields]
                if bad:
                    fail(f"{mid}: {key} fields not on layer: {bad}")
                else:
                    ok(f"{mid}: {key} fields valid")


# hosting widgets own named layout slots; a missing slot hangs the builder's
# custom-device conversion walk (proven for maps; others are builder-standard)
HOSTING_SLOTS = {
    "arcgis/arcgis-map": ("MapFixedLayout", "fail"),
    "common/controller": ("controller", "warn"),
    "common/list": ("DEFAULT", "warn"),
    "layout/accordion": ("DEFAULT", "warn"),
}


def check_hosting_slots(cfg):
    layouts = cfg.get("layouts")
    print("hosting-widget layout slots:")
    for wid, w in cfg.get("widgets", {}).items():
        uri = w.get("uri", "")
        for frag, (slot, severity) in HOSTING_SLOTS.items():
            if frag not in uri:
                continue
            slots = w.get("layouts") or {}
            if slot not in slots:
                msg = (f"{wid} ({w.get('label')}): {uri} missing '{slot}' "
                       f"layout slot (custom-device conversion hangs on maps "
                       f"without it)")
                fail(msg) if severity == "fail" else warn(msg)
                continue
            missing = []
            if layouts is not None:
                missing = [lid for lid in slots[slot].values()
                           if lid not in layouts]
            if missing:
                fail(f"{wid}: layout slot '{slot}' points at missing "
                     f"layouts {missing}")
            else:
                ok(f"{wid}: '{slot}' slot present")


def check_filter_heights(cfg):
    # expanding filter content is CLIPPED at the widget bbox (overflow:
    # hidden) - not a z-order issue (trap 10b). Warn on cramped filters.
    layouts = cfg.get("layouts")
    if layouts is None:
        return
    widgets = cfg.get("widgets", {})
    print("filter sizing (clipping trap):")
    clean = True
    for lid, lay in layouts.items():
        if lay.get("type") != "FIXED":
            continue
        for key, e in (lay.get("content") or {}).items():
            wid = e.get("widgetId") if isinstance(e, dict) else None
            w = widgets.get(wid) or {}
            if "common/filter" not in w.get("uri", ""):
                continue
            items = (w.get("config") or {}).get("filterItems", [])
            h = str((e.get("bbox") or {}).get("height", ""))
            try:
                hval = float(h.rstrip("%")) if h.endswith("%") else None
            except ValueError:
                hval = None
            per_item = 10 * max(1, len(items))
            if hval is not None and len(items) >= 1 and hval < per_item \
                    and any(fi.get("collapseFilterExprs") is not False
                            for fi in items):
                warn(f"layout {lid}: filter {wid} ({len(items)} item(s)) is "
                     f"{h} tall with collapsible items - expanded content "
                     f"will clip at the bbox; use collapseFilterExprs: false "
                     f"+ one item per widget, or grow the bbox")
                clean = False
    if clean:
        ok("no cramped collapsible filters found")


def check_layout_zorder(cfg):
    # FIXED layout `order` is the z-order (later = on top). A filter's
    # expanded panel opens BEHIND anything after it in the order.
    layouts = cfg.get("layouts")
    if layouts is None:
        return  # widget-subset file (e.g. *_newonly.json) - skip
    widgets = cfg.get("widgets", {})
    print("layout z-order (expanding widgets should be last):")
    clean = True
    for lid, lay in layouts.items():
        if lay.get("type") != "FIXED":
            continue
        order = lay.get("order", [])
        wids = [lay.get("content", {}).get(k, {}).get("widgetId") for k in order]
        for pos, wid in enumerate(wids):
            uri = (widgets.get(wid) or {}).get("uri", "")
            if "common/filter" in uri and pos != len(wids) - 1:
                warn(f"layout {lid}: filter {wid} at z-position "
                     f"{pos + 1}/{len(wids)} - its panel opens behind "
                     f"{[x for x in wids[pos + 1:]]}; move it last in 'order'")
                clean = False
    if clean:
        ok("no expanding widget buried in a FIXED layout")


def main():
    args = sys.argv[1:]
    only, min_id = None, None
    if "--widgets" in args:
        i = args.index("--widgets")
        only = set(args[i + 1].split(","))
        del args[i:i + 2]
    if "--min-id" in args:
        i = args.index("--min-id")
        min_id = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1:
        sys.exit(__doc__)

    def in_scope(wid):
        if only is not None:
            return wid in only
        if min_id is not None:
            tail = wid.split("_")[-1]
            return tail.isdigit() and int(tail) >= min_id
        return True

    gis = GIS("pro")
    cfg = load_config(args[0], gis)
    resolver = LayerResolver(cfg, gis)
    skipped = 0
    for wid, w in cfg.get("widgets", {}).items():
        uri = w.get("uri", "")
        if not any(t in uri for t in ("common/chart", "common/table",
                                      "common/filter")):
            continue
        if not in_scope(wid):
            skipped += 1
            continue
        if "common/chart" in uri:
            check_chart(wid, w, cfg, resolver)
        elif "common/table" in uri:
            check_table(wid, w, resolver)
        elif "common/filter" in uri:
            check_filter(wid, w, resolver)
    if skipped:
        print(f"(skipped {skipped} out-of-scope widgets; structural checks "
              f"below still cover the whole app)")
    if only is None and min_id is None:
        check_message_configs(cfg, resolver)
    check_hosting_slots(cfg)
    check_filter_heights(cfg)
    check_layout_zorder(cfg)
    print()
    print(f"RESULT: {len(failures)} failure(s), {len(warnings)} warning(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
