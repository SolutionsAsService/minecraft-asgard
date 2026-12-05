#!/usr/bin/env python3
"""Refresh tools/blueprints/structures.json from the Terraria Asgard mod (a sibling checkout), keeping this repo self-contained.

    py -3.10 tools/snapshot_blueprints.py [path/to/PrometheusIntelligence]

Read-only on the Terraria side. The Minecraft generators read only the snapshot.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from shadwlib import translate  # noqa: E402

IDS = ["HeimdallWatchtower", "BifrostGate", "StrandedLongship", "NorneShrine", "ValhallaHall", "GiantsBarrow",
       "FrostGiantHall", "JotunWatchtower", "IcebornDrakkar", "FimbulCryptOne", "FimbulCryptTwo", "FimbulCryptThree"]
root = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[1]
print("snapshot of", translate.snapshot(IDS, root / "terraria-asgard", root / "shadw-modding", HERE / "blueprints/structures.json"), "blueprints")
