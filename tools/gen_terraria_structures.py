#!/usr/bin/env python3
"""Generate the structures translated from the Terraria Asgard mod: templates, worldgen data and chest loot.

    python3 tools/gen_terraria_structures.py

Templates come from tools/from_blueprint.py (the 3D translation of the blueprints in tools/blueprints/structures.json). Loot tables mirror the
Terraria chest roles: each Terraria entry is its own pool with a random_chance of 1/denom (or `chance`) and a uniform count, so the odds match.
Terraria items are mapped to this mod's items where they exist, otherwise to the nearest vanilla item (see ITEMS). Stdlib only.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import from_blueprint as fb  # noqa: E402

D = HERE.parent / "src/main/resources/data/asgard"
LANGFILE = HERE / "terraria_structures_lang.json"

# Terraria item -> Minecraft item id, or ("potion", potion id)
ITEMS = {
    "mod:RuneStone": "asgard:rune_stone", "mod:Gungnir": "asgard:gungnir", "mod:Mjolnir": "asgard:mjolnir", "mod:Gjallarhorn": "asgard:gjallarhorn",
    "mod:HeimdallsEye": "minecraft:spyglass", "mod:ValhallaHoney": "asgard:valhalla_honey", "mod:ThunderIron": "asgard:thunder_iron",
    "mod:TyrsShield": "minecraft:shield", "vanilla:GoldCoin": "minecraft:gold_ingot", "mod:SerpentScale": "asgard:serpent_scale",
    "mod:FreyrsTotem": "asgard:golden_sheaf", "mod:SpindleThread": "asgard:spindle_thread", "mod:RainbowShard": "asgard:rainbow_shard",
    "mod:ValkyrieFeather": "minecraft:feather", "mod:DraugrBlade": "minecraft:iron_sword", "mod:FreyrsBow": "minecraft:bow",
    "mod:FenrirsChain": "minecraft:netherite_scrap",       # no chain item here; Fenrir drops netherite scrap
    "mod:OdinsMantle": "minecraft:diamond_chestplate",     # a mantle is body armour; no cloak item exists yet
    "mod:HallMeadPotion": ("potion", "asgard:hall_mead"), "mod:MimirsPotion": ("potion", "asgard:mimirs_knowledge"),
    "mod:BifrostPotion": ("potion", "asgard:bifrost_spark"),
    "mod:FrostGiantTear": "minecraft:blue_ice",              # no tear item here; blue ice is its nearest relative
}

# id: (spacing, separation, salt, biomes, step, terrain_adaptation, max_distance, spawn_overrides, variants)
CFG = {
    "HeimdallWatchtower": (36, 12, 7123411, ["minecraft:plains", "minecraft:meadow", "#minecraft:is_taiga", "#minecraft:is_hill"],
                           "surface_structures", "beard_thin", 40, {}),
    "BifrostGate": (40, 14, 7123412, ["minecraft:plains", "minecraft:sunflower_plains", "minecraft:meadow", "minecraft:savanna"],
                    "surface_structures", "beard_thin", 48, {}),
    "StrandedLongship": (26, 8, 7123413, ["minecraft:beach", "minecraft:snowy_beach", "minecraft:stony_shore"],
                         "surface_structures", "beard_thin", 48, {}),
    "NorneShrine": (30, 10, 7123414, ["#minecraft:is_forest", "#minecraft:is_taiga", "minecraft:dark_forest", "minecraft:swamp"],
                    "surface_structures", "beard_thin", 40, {}),
    "ValhallaHall": (48, 16, 7123415, ["minecraft:plains", "minecraft:meadow", "minecraft:forest", "#minecraft:is_hill"],
                     "surface_structures", "beard_thin", 64, {}),
    "GiantsBarrow": (40, 12, 7123416, ["#minecraft:is_forest", "#minecraft:is_taiga", "minecraft:plains", "#minecraft:is_hill"],
                     "underground_structures", "none", 48,
                     {"monster": {"bounding_box": "piece", "spawns": [{"type": "asgard:draugr", "weight": 10, "minCount": 2, "maxCount": 3}]}}),
}
SNOWY = ["minecraft:snowy_plains", "minecraft:snowy_taiga", "minecraft:ice_spikes"]
CFG.update({
    "FrostGiantHall": (46, 16, 7123417, SNOWY, "surface_structures", "beard_thin", 64, {}),
    "JotunWatchtower": (34, 12, 7123418, SNOWY + ["minecraft:frozen_peaks", "minecraft:snowy_slopes", "minecraft:grove"],
                        "surface_structures", "beard_thin", 40, {}),
    "IcebornDrakkar": (26, 8, 7123419, ["minecraft:frozen_ocean", "minecraft:frozen_river", "minecraft:snowy_beach"],
                       "surface_structures", "beard_thin", 48, {}),
    "FimbulCryptOne": (30, 10, 7123420, SNOWY + ["minecraft:frozen_peaks", "minecraft:snowy_slopes"], "underground_structures", "none", 24, {}),
    "FimbulCryptTwo": (30, 10, 7123421, SNOWY + ["minecraft:frozen_peaks", "minecraft:snowy_slopes"], "underground_structures", "none", 24, {}),
    "FimbulCryptThree": (30, 10, 7123422, SNOWY + ["minecraft:frozen_peaks", "minecraft:snowy_slopes"], "underground_structures", "none", 24, {}),
})


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:   # LF on every platform
        fh.write(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def pool(entry):
    item = ITEMS[entry["item"]]
    e = {"type": "minecraft:item", "name": "minecraft:potion" if isinstance(item, tuple) else item, "weight": 1}
    fns = []
    if "min" in entry:
        fns.append({"function": "minecraft:set_count", "count": {"type": "minecraft:uniform", "min": entry["min"], "max": entry["max"]}})
    if isinstance(item, tuple):
        fns.append({"function": "minecraft:set_potion", "id": item[1]})
    if fns:
        e["functions"] = fns
    chance = entry.get("chance", 1.0 / entry["denom"] if "denom" in entry else 1.0)
    p = {"rolls": 1, "entries": [e]}
    if chance < 1.0:
        p["conditions"] = [{"condition": "minecraft:random_chance", "chance": round(chance, 4)}]
    return p


def main():
    lang = {}
    for sid, (spacing, sep, salt, biomes, step, adapt, maxd, spawns) in CFG.items():
        snake = fb.SNAKE[sid]
        for v in range(fb.VARIANTS[sid]):
            S, meta = fb.build(sid, v)
            (D / "structure").mkdir(parents=True, exist_ok=True)
            (D / "structure" / f"{snake}_{v}.nbt").write_bytes(S.dumps())
        write(D / "worldgen/structure" / f"{snake}.json", {
            "type": "minecraft:jigsaw", "biomes": f"#asgard:has_structure/{snake}", "step": step, "spawn_overrides": spawns,
            "terrain_adaptation": adapt, "start_pool": f"asgard:{snake}", "size": 1, "start_height": {"absolute": meta["start_height"]},
            "project_start_to_heightmap": "WORLD_SURFACE_WG", "max_distance_from_center": maxd, "use_expansion_hack": False})
        write(D / "worldgen/template_pool" / f"{snake}.json", {"fallback": "minecraft:empty", "elements": [
            {"weight": 1, "element": {"element_type": "minecraft:single_pool_element", "location": f"asgard:{snake}_{i}",
                                      "processors": "minecraft:empty", "projection": "rigid"}} for i in range(fb.VARIANTS[sid])]})
        write(D / "worldgen/structure_set" / f"{snake}.json", {
            "structures": [{"structure": f"asgard:{snake}", "weight": 1}],
            "placement": {"type": "minecraft:random_spread", "spacing": spacing, "separation": sep, "salt": salt}})
        write(D / "tags/worldgen/biome/has_structure" / f"{snake}.json", {"values": biomes})
        for role, entries in fb.SNAP[sid]["chest_loot"].items():
            write(D / "loot_table/chests" / f"{snake}_{role}.json", {"type": "minecraft:chest", "pools": [pool(e) for e in entries]})
        lang[f"structure.asgard.{snake}"] = fb.NAMES[sid][1]
    write(LANGFILE, lang)
    print("terraria structures written:", ", ".join(fb.SNAKE.values()))


if __name__ == "__main__":
    main()
