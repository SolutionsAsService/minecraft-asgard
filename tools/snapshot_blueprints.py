#!/usr/bin/env python3
"""Refresh tools/blueprints/structures.json from the Terraria Asgard mod (a sibling checkout), keeping this repo self-contained.

    py -3.10 tools/snapshot_blueprints.py [path/to/PrometheusIntelligence]

Reads terraria-asgard/content/structures.json and builds each blueprint with shadw-modding's Terraria structure generator. The
Minecraft generators (gen_terraria_structures.py) read only the snapshot. Read-only on the Terraria side.
"""
import json
import sys
from pathlib import Path

IDS = ["HeimdallWatchtower", "BifrostGate", "StrandedLongship", "NorneShrine", "ValhallaHall", "GiantsBarrow",
       "FrostGiantHall", "JotunWatchtower", "IcebornDrakkar", "FimbulCryptOne", "FimbulCryptTwo", "FimbulCryptThree"]
root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "shadw-modding/adapters/terraria-tmodloader/lib"))
from shadwtmod.tlib import structs  # noqa: E402

specs = {s["id"]: s for s in json.loads((root / "terraria-asgard/content/structures.json").read_text(encoding="utf-8"))}
out = {}
for i in IDS:
    s = specs[i]
    bp = structs.build(s)
    out[i] = {"kind": s["kind"], "site": s["site"], "tile_map": s["tile_map"], "chest_loot": s["chest_loot"],
              "blueprint": {k: (list(v) if isinstance(v, tuple) else v) for k, v in bp.items() if k in ("width", "height", "ground_row", "rows", "chests", "entrance", "rooms")}}
with open(Path(__file__).resolve().parent / "blueprints/structures.json", "w", encoding="utf-8", newline="\n") as fh:
    fh.write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("snapshot of", len(out), "blueprints")
