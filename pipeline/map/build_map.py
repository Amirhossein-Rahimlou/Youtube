"""Pipeline map (owner request 2026-11-25): one page that shows the whole production line at a glance.

Source of truth: docs/pipeline-map.json (stages, gates in Persian, channel styles, change log).
  python3 pipeline/map/build_map.py          # check the map against the code, then write docs/pipeline-map.html
  python3 pipeline/map/build_map.py --check  # only check; exit 1 when a gate in the code is missing from the map

Every change to a rule or gate updates docs/pipeline-map.json in the same commit, then the page is rebuilt and
republished to the same Artifact URL (docs/pipeline-map.url).
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "docs/pipeline-map.json"
OUT = ROOT / "docs/pipeline-map.html"
TPL = Path(__file__).with_name("template.html")


def code_gates():
    ids = set()
    for f in (ROOT / "pipeline").rglob("*.py"):
        t = f.read_text(encoding="utf8", errors="ignore")
        ids |= set(re.findall(r'R\.gate\("([A-Za-z0-9-]+)"', t))
        if 'R.gate(f"F-{st_}"' in t:  # final_gates builds these two ids in a loop
            ids |= {"F-plan", "F-render"}
        if f.name == "thumb_gate.py":
            ids |= set(re.findall(r'"(T\d+)"', t))
        if f.parent.name == "publish":
            ids |= set(re.findall(r'"(U\d+[a-z]?)"', t))
    return ids


def main():
    d = json.loads(MAP.read_text(encoding="utf8"))
    mapped = {g for s in d["stages"] for g in s["gates"]}
    code = code_gates()
    missing, stale = sorted(code - mapped), sorted(mapped - code)
    if missing or stale:
        print("pipeline map out of date (docs/pipeline-map.json):")
        for g in missing:
            print(f"  {g}: in the code, not on the map")
        for g in stale:
            print(f"  {g}: on the map, not in the code")
        sys.exit(1)
    print(f"pipeline map matches the code: {len(d['stages'])} stages, {len(mapped)} gates")
    if "--check" in sys.argv:
        return
    upd = dt.date.fromisoformat(d["updated"])
    d["new_gates"] = sorted({g for day, gs in d.get("added", {}).items() if (upd - dt.date.fromisoformat(day)).days <= 7 for g in gs})
    data = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    OUT.write_text(TPL.read_text(encoding="utf8").replace("/*DATA*/null", data), encoding="utf8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
