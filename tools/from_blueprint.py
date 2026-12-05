#!/usr/bin/env python3
"""Asgard's translation of the Terraria Asgard structures into Minecraft 3D templates (side-view blueprint -> 3D).

The converters (lathe, extrude, plan) are in shadwlib/blueprint.py and the per-kind builders in shadwlib/kinds.py. This file is Asgard's part:
the palette (Terraria tile -> Minecraft block) for each structure, names, and the list. Blueprints come from tools/blueprints/structures.json, a
snapshot of the Terraria generator's output (refresh it with tools/snapshot_blueprints.py), so this repo builds without the Terraria one.

Block mapping: RuneStoneBrick stone bricks with moss and cracks, CarvedRune chiseled stone bricks, ValhallaGold gold block with blackstone accents,
AsgardTimber spruce and dark oak planks, TurfSod grass and moss, LongshipPlank planks, SailCloth white wool, HelStone and RuneMoss deepslate and
blackstone with moss, FrostBrick packed ice, blue ice and snow, Rimestone tuff and deepslate bricks with snow flecks (powder snow was left out:
a fleck in a floor would swallow the player). Kinds and why: see the docstring of shadwlib/kinds.py.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from shadwlib import kinds  # noqa: E402
from shadwlib.kinds import mc, mix, pick  # noqa: E402

NS = "asgard"
SNAP = json.loads((HERE / "blueprints/structures.json").read_text(encoding="utf-8"))
NAMES = {"HeimdallWatchtower": ("heimdall_watchtower", "Heimdall's Watchtower"), "BifrostGate": ("bifrost_gate", "Bifrost Gate"),
         "StrandedLongship": ("stranded_longship", "Stranded Longship"), "NorneShrine": ("norne_shrine", "Norn Shrine"),
         "ValhallaHall": ("valhalla_hall", "Valhalla Hall"), "GiantsBarrow": ("giants_barrow", "Giant's Barrow"),
         "FrostGiantHall": ("frost_giant_hall", "Frost Giant Hall"), "JotunWatchtower": ("jotun_watchtower", "Jotun Watchtower"),
         "IcebornDrakkar": ("iceborn_drakkar", "Iceborn Drakkar"), "FimbulCryptOne": ("fimbul_crypt_one", "Fimbul Crypt I"),
         "FimbulCryptTwo": ("fimbul_crypt_two", "Fimbul Crypt II"), "FimbulCryptThree": ("fimbul_crypt_three", "Fimbul Crypt III")}
SNAKE = {k: v[0] for k, v in NAMES.items()}
# name, description and caption for the site's structures page (tools/gen_site_structures.py writes it)
DESC = {
    "HeimdallWatchtower": ("A square stone tower on a stepped plinth: floors every eight blocks joined by a ladder, an open lookout of corner posts under a turf roof, a chest at the foot and one at the top. Forests, plains and hills.", "Lathed from the Terraria silhouette."),
    "BifrostGate": ("A monumental gateway seven blocks thick: two towers with hollow chambers joined by a lintel with a rune band and a gold crest, a passage through the middle, and a chest in each tower. Plains and savanna.", "Extruded."),
    "StrandedLongship": ("A beached longship with a tapering hull, shields along the rails, a striped sail on a mast and a dragon head at the bow, with three chests in the hold. Beaches and stony shores.", "Extruded with a narrowing beam."),
    "NorneShrine": ("A ruined court of broken pillars and walls round a gold altar, a ladder down to a sunken chamber with three relic chests. Forests, taiga and swamp.", "Extruded, then weathered."),
    "ValhallaHall": ("A great gabled temple on steps, ringed by columns round a walled cella with a gold altar and two chests; a hatch in the floor leads down a ladder to a crypt with three more. Plains, meadows and hills.", "Extruded 35 long."),
    "GiantsBarrow": ("An underground maze of deepslate corridors four blocks high with chests in the dead ends and a great chest in the middle, reached by a ladder shaft under a small cairn. Draugr walk it. Forests, taiga and hills.", "Raised from the floor plan."),
    "FrostGiantHall": ("The Valhalla temple in ice: packed ice and snow walls, tuff frieze, a gold altar, and a crypt below with the rarer chest. Snowy plains and ice spikes.", "Extruded 35 long."),
    "JotunWatchtower": ("A giant's watchtower of packed ice with a snow-capped lookout. Snowy biomes and frozen peaks.", "Lathed."),
    "IcebornDrakkar": ("A longship of frozen tuff stranded on the ice, with a pale striped sail and three chests in the hold. Frozen oceans, rivers and snowy beaches.", "Extruded with a narrowing beam."),
    "FimbulCryptOne": ("A sealed vault of tuff and deepslate buried under the snow: a hall of ice pillars, a spike bed and two chests, reached by a ladder shaft from the surface. One of three with different pillar ruins.", "Extruded; a shaft to the surface."),
    "FimbulCryptTwo": ("The second Fimbul crypt: the same vault with other fallen pillars.", "Extruded; a shaft to the surface."),
    "FimbulCryptThree": ("The third Fimbul crypt: the same vault with other fallen pillars.", "Extruded; a shaft to the surface."),
}
VARIANTS = {k: (1 if k == "GiantsBarrow" or k.startswith("FimbulCrypt") else 2) for k in NAMES}

# Terraria tile -> block (a state or f(x, y, z, row))
RUNE = lambda moss, crack: mix(mc("stone_bricks"), (moss, mc("mossy_stone_bricks")), (crack, mc("cracked_stone_bricks")))  # noqa: E731
CARVED = mc("chiseled_stone_bricks")
GOLD = pick((88, mc("gold_block")), (12, mc("polished_blackstone_bricks")))
TIMBER = pick((70, mc("spruce_planks")), (30, mc("dark_oak_planks")))
TURF = pick((55, mc("grass_block", snowy="false")), (45, mc("moss_block")))
FROST = mix(mc("packed_ice"), (15, mc("blue_ice")), (28, mc("snow_block")))
RIME = mix(mc("tuff_bricks"), (30, mc("deepslate_bricks")), (10, mc("cracked_deepslate_bricks")), (8, mc("snow_block")))


def palette(sid):
    if sid == "HeimdallWatchtower":
        return {"B": RUNE(14, 10), "G": GOLD, "H": CARVED, "L": TURF, "p": TIMBER}
    if sid == "BifrostGate":
        return {"B": RUNE(10, 8), "G": GOLD, "H": CARVED, "L": mc("spruce_planks"), "p": mc("spruce_planks")}
    if sid == "StrandedLongship":
        return {"B": pick((68, mc("spruce_planks")), (32, mc("dark_oak_planks"))), "G": mc("gold_block"), "H": CARVED, "L": mc("white_wool"),
                "trim": mc("dark_oak_planks"), "stripe_a": mc("red_wool"), "stripe_b": mc("blue_wool")}
    if sid == "NorneShrine":
        return {"B": RUNE(32, 18), "G": GOLD, "H": pick((60, CARVED), (40, mc("mossy_stone_bricks"))), "L": mc("spruce_planks"),
                "floor": pick((45, mc("mossy_cobblestone")), (55, mc("stone_bricks")))}
    if sid == "ValhallaHall":
        return {"B": RUNE(8, 8), "G": GOLD, "H": CARVED, "w": mc("polished_andesite"), "L": pick((60, mc("spruce_planks")), (40, mc("dark_oak_planks"))),
                "p": mc("spruce_planks")}
    if sid == "GiantsBarrow":
        moss = pick((40, mc("deepslate_bricks")), (22, mc("mossy_stone_bricks")), (14, mc("cracked_deepslate_bricks")), (14, mc("blackstone")), (10, mc("moss_block")))
        hel = pick((70, mc("deepslate_bricks")), (15, mc("cracked_deepslate_bricks")), (15, mc("blackstone")))
        return {"L": moss, "B": hel, "G": hel, "H": mc("chiseled_deepslate"), "wall": mc("deepslate_bricks"),
                "floor": pick((75, mc("deepslate_tiles")), (25, mc("cracked_deepslate_tiles"))), "ceiling": mc("deepslate_bricks"),
                "lantern": mc("soul_lantern", hanging="true", waterlogged="false"),
                "spike": mc("pointed_dripstone", thickness="tip", vertical_direction="up", waterlogged="false")}
    if sid == "FrostGiantHall":
        return {"B": FROST, "G": GOLD, "H": RIME, "L": RIME, "w": mc("polished_tuff"), "p": mc("spruce_planks")}
    if sid == "JotunWatchtower":
        return {"B": FROST, "G": GOLD, "H": RIME, "L": mix(mc("snow_block"), (35, mc("tuff_bricks"))), "p": TIMBER}
    if sid == "IcebornDrakkar":
        return {"B": RIME, "G": mc("gold_block"), "H": FROST, "L": mc("white_wool"), "trim": FROST, "stripe_a": mc("light_blue_wool"),
                "stripe_b": mc("white_wool")}
    if sid.startswith("FimbulCrypt"):
        return {"B": RIME, "G": FROST, "H": FROST, "K": mc("pointed_dripstone", thickness="tip", vertical_direction="up", waterlogged="false"),
                "wall": RIME}
    raise KeyError(sid)


def loot_id(sid, role):
    return f"asgard:chests/{SNAKE[sid]}_{role}"


def build(sid, variant=0):
    kinds.set_seed(variant)
    spec = SNAP[sid]
    bp = json.loads(json.dumps(spec["blueprint"]))
    kind = spec["kind"]
    opts = {"watchtower": {"pillar_rows": [(8, 10)]}}.get(kind, {})
    return kinds.KINDS[kind](bp, palette(sid), lambda role: loot_id(sid, role), **opts)


if __name__ == "__main__":
    for sid in SNAKE:
        S, meta = build(sid)
        print(sid, S.size, len(S.blocks), "start_height", meta["start_height"])
