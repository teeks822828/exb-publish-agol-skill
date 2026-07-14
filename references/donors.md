# Donor app index — ArcGIS Online

To register one:

1. Build the widget manually in the AGOL builder (or find an app you own
   with the widget type you need).
2. `propy.bat scripts/exb_tools.py pull <itemid> --out-dir donors/`
3. Add a row below: item id, org, EXB version, which widget ids hold which
   widget types.

| Item id | Widget types (widget ids) | EXB version | Notes |
|---|---|---|---|
| 79fdae697c3f4c9ebd0366867661337b | donut (widget_1), bar avg-stat (widget_2), temporal monthly column w/ builder-written `temporalBinning` (widget_3), text (widget_4), map (widget_5), table w/ DS-scoped sheet (widget_6), always-open multi-DS GROUP filters — team string (widget_7) + date-range (widget_8), map→table message action (messageConfig_1), dark theme (`themes/dark/`) + dark-restyled charts, pre-authored MEDIUM/SMALL layouts | 1.21.0 | greentegro org, "DEMO — City Asset Inspections Dashboard" (July 2026). Script-built, then hardened live: temporalBinning key came FROM the builder (golden method), filters rebuilt always-open after the clipping trap (10b). Viewer-verified incl. cross-DS team filtering. Config cached here as `79fdae69..._published.json`; generator as `build_demo_exb.py.example` (both traps fixed) — the DEMO item can be deleted freely. |

Notes proven on this build (July 2026, AGOL EXB 1.21.0):
- `theme: "themes/dark/"` is valid on AGOL (seen on public apps; renders).
- Enterprise 1.17.0 donor chart/text/map/table shapes work on AGOL 1.21.0
  with `exbVersion`/`originExbVersion`/per-widget `version` bumped to 1.21.0.
- AGOL viewer/builder URLs: `https://experience.arcgis.com/experience/<id>` /
  `.../builder/?id=<id>` (set the item `url` to the experience URL).

## Seeding shapes from the Enterprise skill

The sibling skill `~/.claude/skills/exb-publish/donors/` has cached donor
configs from an Enterprise 11.5 portal at **EXB 1.17.0** (charts, tables,
filters, list/cards, controller, survey123, message actions). Widget shapes
are broadly forward-compatible, but when borrowing:

- Bump `exbVersion` / `originExbVersion` / per-widget `version` fields to the
  current AGOL version — the builder migrates old configs on open, but a
  pushed config must already match.
- Re-validate with `validate_exb_config.py` and, for any widget that
  misbehaves, do the golden method: build it manually in the AGOL builder,
  pull, diff. New AGOL EXB releases add keys the validator may not know yet —
  fold differences back into traps.md and the validator.
- Never let donor data-source ids, field names, or item ids survive rewiring.

## Esri docs that exist

- EXB release notes (per-version, what changed):
  https://doc.arcgis.com/en/experience-builder/latest/get-started/whats-new.htm
- The config JSON format itself is NOT officially documented — donor cloning
  and manual-build-then-diff remain the only reliable sources of truth.
