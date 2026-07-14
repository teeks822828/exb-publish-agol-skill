# exb-publish-agol — Claude Code skill

A [Claude Code skill](https://docs.claude.com/en/docs/claude-code/skills) for
building, publishing, and debugging **ArcGIS Experience Builder (EXB) apps by
script on ArcGIS Online** — authoring the (officially undocumented) EXB config
JSON programmatically via the ArcGIS API for Python, plus every config trap we
have hit in production (blank charts, frozen builders, clipped filters, racy
mobile layout conversion, ...).

## Install

Copy this folder to your Claude Code skills directory:

```
~/.claude/skills/exb-publish-agol/
```

Then trigger it in Claude Code with `/exb-publish-agol`, or just ask it to
build or fix an Experience Builder app on ArcGIS Online.

## What's inside

| Path | What |
|---|---|
| `SKILL.md` | Entry point: environment, ground rules, donor-cloning approach, trap summary, workflow checklist |
| `references/traps.md` | Every known config trap in full detail — read before writing or rewiring any widget |
| `references/recipes.md` | Proven widget config shapes (filters incl. date-range, list/cards, controller, multi-page + menu, message actions, live-app patch patterns) |
| `references/donors.md` | Donor app index + how to register your own donors |
| `scripts/build_or_patch_exb.py` | Generalised generator/patcher — new app, add pages, or fill a page from a declarative spec |
| `scripts/validate_exb_config.py` | Runs the trap list as assertions against a config — run before every push |
| `scripts/exb_tools.py` | `pull` / `push` (with backups) / recursive widget `diff` — the golden debugging tool |
| `donors/build_demo_exb.py.example` | Full working generator for a demo dashboard (donut, bar, temporal chart, table, map, cross-DS filters, dark theme) |

Cached donor config JSONs are **not** included — pull your own from any app
you own with `exb_tools.py pull <itemid> --out-dir donors/` and register them
in `references/donors.md`.

## Requirements

- ArcGIS Online org + ArcGIS Pro (scripts run via `propy.bat`, auth via
  `GIS("pro")` — no credentials in scripts)
- `arcgis` Python package (ships with Pro)

## The golden rule

Never hand-write widget JSON from theory. Build the widget manually in the
builder, pull the config, and diff it against yours — every trap in
`references/traps.md` was found that way.
