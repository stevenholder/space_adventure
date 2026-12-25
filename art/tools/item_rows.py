#!/usr/bin/env python3
"""Put the `ITEM {json}` lines a parts.build() script prints into art/manifest.json (a row with that id keeps its other fields)."""
import fcntl
import json
import os
import sys

ART = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = [json.loads(line[5:]) for line in sys.stdin if line.startswith("ITEM ")]
with open(os.path.join(ART, "manifest.json"), "r+") as f:
    fcntl.flock(f, fcntl.LOCK_EX)
    m = json.load(f)
    for r in rows:
        r["file"] = os.path.relpath(r["file"], ART)
        old = next((a for a in m["assets"] if a["id"] == r["id"]), None)
        if not r["description"]:
            r["description"] = (old or {}).get("description") or sys.exit(f"{r['id']}: its function needs a docstring, the manifest's description")
        if old is None:
            m["assets"].append(old := {"id": r["id"]})
        old.pop("surfaces", None)
        old.update(r, license="CC0", source_url=r["source"], author="Space Adventure", pbr=True)
        print(r["id"], r["tris"], "tris", os.path.getsize(os.path.join(ART, r["file"])) // 1024, "KB")
    f.seek(0)
    json.dump(m, f, indent=2, ensure_ascii=False)
    f.write("\n")
    f.truncate()
