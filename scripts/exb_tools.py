"""EXB config toolbox: pull / push / diff for Web Experience items.

Run with ArcGIS Pro python:
  propy.bat exb_tools.py pull <itemid> [--out-dir DIR]
  propy.bat exb_tools.py push <itemid> <config.json>
  python    exb_tools.py diff <file> --a widget_3 --b widget_9
  python    exb_tools.py diff <fileA> <fileB> --a widget_3

pull  - downloads BOTH config stores: the draft (item resource
        config/config.json) and the published copy (item data), and reports
        whether they differ.
push  - backs up both current stores to the skill's backups folder
        (timestamped), then writes the given config to BOTH stores.
        Remind the user to close builder tabs first and Ctrl+F5 after.
diff  - value-level recursive diff of two widgets (within one file, or the
        same/different widget across two files). This is the golden debugging
        tool: build the widget manually in builder, pull, diff against the
        generated one.

diff needs no portal connection, so it runs under plain python too.
"""
import argparse
import json
import os
import sys
import tempfile
import time

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUP_DIR = os.path.join(SKILL_DIR, "backups")


def get_gis():
    from arcgis.gis import GIS
    gis = GIS("pro")
    print("portal:", gis.url, "| user:", gis.users.me.username)
    return gis


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f)


def cmd_pull(args):
    gis = get_gis()
    item = gis.content.get(args.itemid)
    if not item:
        sys.exit(f"item not found: {args.itemid}")
    out_dir = args.out_dir or os.getcwd()
    draft_path = os.path.join(out_dir, f"{args.itemid}_draft.json")
    pub_path = os.path.join(out_dir, f"{args.itemid}_published.json")
    item.resources.get(file="config/config.json", try_json=False,
                       out_folder=out_dir,
                       out_file_name=os.path.basename(draft_path))
    save(pub_path, item.get_data())
    same = json.dumps(load(draft_path), sort_keys=True) == \
           json.dumps(load(pub_path), sort_keys=True)
    print("draft    :", draft_path)
    print("published:", pub_path)
    print("stores identical:" , same,
          "" if same else "(builder has unsaved-to-publish changes, or a patch hit only one store)")


def cmd_push(args):
    gis = get_gis()
    item = gis.content.get(args.itemid)
    if not item:
        sys.exit(f"item not found: {args.itemid}")
    cfg_text = json.dumps(load(args.config))  # validate it parses

    # backup both current stores first
    ts = time.strftime("%Y%m%d_%H%M%S")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    item.resources.get(file="config/config.json", try_json=False,
                       out_folder=BACKUP_DIR,
                       out_file_name=f"{args.itemid}_{ts}_draft.json")
    save(os.path.join(BACKUP_DIR, f"{args.itemid}_{ts}_published.json"),
         item.get_data())
    print("backed up to", BACKUP_DIR, "as", f"{args.itemid}_{ts}_*")

    tmp = os.path.join(tempfile.mkdtemp(), "config.json")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(cfg_text)
    item.resources.update(file=tmp, folder_name="config",
                          file_name="config.json")
    item.update(item_properties={"text": cfg_text})
    print("pushed to BOTH stores of", args.itemid)
    print("remind user: builder tabs must have been closed; Ctrl+F5 to see it")


def value_diff(a, b, name_a="A", name_b="B", path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                print(f"only {name_b}: {path}.{k} = {json.dumps(b[k])[:120]}")
            elif k not in b:
                print(f"only {name_a}: {path}.{k} = {json.dumps(a[k])[:120]}")
            else:
                value_diff(a[k], b[k], name_a, name_b, f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            print(f"LEN  {path}: {name_a}={len(a)} {name_b}={len(b)}")
        for i in range(min(len(a), len(b))):
            value_diff(a[i], b[i], name_a, name_b, f"{path}[{i}]")
    elif a != b:
        print(f"DIFF {path}: {name_a}={json.dumps(a)[:100]}  {name_b}={json.dumps(b)[:100]}")


def cmd_diff(args):
    cfg_a = load(args.file_a)
    cfg_b = load(args.file_b) if args.file_b else cfg_a
    wa, wb = args.a, (args.b or args.a)
    if args.file_b is None and wa == wb:
        sys.exit("diff within one file needs different --a and --b widgets")
    A = cfg_a["widgets"][wa]
    B = cfg_b["widgets"][wb]
    ignore = {"id"}
    print(f"=== {wa} ({A.get('label')}) vs {wb} ({B.get('label')}) ===")
    value_diff({k: v for k, v in A.items() if k not in ignore},
               {k: v for k, v in B.items() if k not in ignore},
               wa, wb)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("pull")
    sp.add_argument("itemid")
    sp.add_argument("--out-dir")
    sp.set_defaults(fn=cmd_pull)

    sp = sub.add_parser("push")
    sp.add_argument("itemid")
    sp.add_argument("config")
    sp.set_defaults(fn=cmd_push)

    sp = sub.add_parser("diff")
    sp.add_argument("file_a")
    sp.add_argument("file_b", nargs="?")
    sp.add_argument("--a", required=True, help="widget id in file A")
    sp.add_argument("--b", help="widget id in file B (default: same as --a)")
    sp.set_defaults(fn=cmd_diff)

    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
