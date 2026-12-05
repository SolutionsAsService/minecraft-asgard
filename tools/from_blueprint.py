#!/usr/bin/env python3
"""Asgard's translation of the Terraria Asgard structures into Minecraft 3D templates (side-view blueprint -> 3D).

The generic converters (lathe, extrude, plan) live in shadwlib/blueprint.py. This file decides, per structure, which one to use, with the
palette (Terraria tile -> Minecraft block) and the few hand rules. Blueprints come from tools/blueprints/structures.json, a snapshot of
the Terraria generator's output (refresh it with tools/snapshot_blueprints.py), so this repo builds without the Terraria one.

Choices, and why:
  HeimdallWatchtower  lathe, square. It is a hollow tower on a square plan with floors every 8 rows, so the right half spun round the
                      centre is the tower. The rope becomes a ladder, platforms floors with a hatch, the open lookout posts at corners and sides.
  BifrostGate         extrude 7 thick. Two towers joined by a lintel with a passage through: a gate IS a thick wall, and the passage runs along z.
  StrandedLongship    extrude 11 wide with a tapering beam (narrower at bow, stern and keel); sail and mast stay on the centre line, shields on the rails.
  NorneShrine         extrude 15 deep with pillars at the court edges, then ruin gaps (hole scatter, worse higher up), a ladder shaft to the relic chamber.
  ValhallaHall        extrude 35 long: a gabled temple with a colonnade ring, a walled cella with doors, a hollow pediment, a ladder shaft to the crypt.
  GiantsBarrow        plan: the maze is a floor plan; walls 4 tall, a shaft with a ladder to the surface under a small cairn.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from shadwlib import blueprint as bpl  # noqa: E402
from shadwlib.structure import state, AIR, chest, hole  # noqa: E402

SNAP = json.loads((HERE / "blueprints/structures.json").read_text(encoding="utf-8"))
SNAKE = {"HeimdallWatchtower": "heimdall_watchtower", "BifrostGate": "bifrost_gate", "StrandedLongship": "stranded_longship",
         "NorneShrine": "norne_shrine", "ValhallaHall": "valhalla_hall", "GiantsBarrow": "giants_barrow"}
NAMES = {"HeimdallWatchtower": "Heimdall's Watchtower", "BifrostGate": "Bifrost Gate", "StrandedLongship": "Stranded Longship",
         "NorneShrine": "Norn Shrine", "ValhallaHall": "Valhalla Hall", "GiantsBarrow": "Giant's Barrow"}
VARIANTS = {"HeimdallWatchtower": 2, "BifrostGate": 2, "StrandedLongship": 2, "NorneShrine": 2, "ValhallaHall": 2, "GiantsBarrow": 1}
_SEED = [0]


def h(x, y, z):
    s = _SEED[0]
    return hole(x + 37 * s, y + 11 * s, z + 5 * s)


def mc(name, **props):
    return state("minecraft:" + name, **props)


def loot_id(sid, role):
    return f"asgard:chests/{SNAKE[sid]}_{role}"


def weathered(moss, crack):
    """stone bricks with moss and cracks by deterministic scatter (percentages)"""
    def f(x, y, z, row):
        v = h(x, y, z)
        return mc("mossy_stone_bricks") if v < moss else mc("cracked_stone_bricks") if v < moss + crack else mc("stone_bricks")
    return f


def pick(*weighted):
    """weighted block choice by scatter: pick((60, block), (40, block))"""
    def f(x, y, z, row):
        v, t = h(x, y, z), 0
        for w, b in weighted:
            t += w
            if v < t:
                return b
        return weighted[-1][1]
    return f


GOLD = pick((88, mc("gold_block")), (12, mc("polished_blackstone_bricks")))
LOG = lambda axis="y": mc("spruce_log", axis=axis)  # noqa: E731
GRASS = mc("grass_block", snowy="false")


def build(sid, variant=0):
    _SEED[0] = variant
    spec = SNAP[sid]
    bp = json.loads(json.dumps(spec["blueprint"]))
    loot = lambda role: loot_id(sid, role)  # noqa: E731
    fn = {"HeimdallWatchtower": watchtower, "BifrostGate": gate, "StrandedLongship": longship, "NorneShrine": shrine,
          "ValhallaHall": hall, "GiantsBarrow": barrow}[sid]
    return fn(bp, loot)


def watchtower(bp, loot):
    pal = {"B": weathered(14, 10), "G": GOLD, "H": mc("chiseled_stone_bricks"), "L": pick((55, GRASS), (45, mc("moss_block"))),
           "p": pick((70, mc("spruce_planks")), (30, mc("dark_oak_planks")))}
    return bpl.lathe(bp, pal, metric="square", pad=4, pillar_rows=[(8, 10)], loot=loot)


def gate(bp, loot):
    pal = {"B": weathered(10, 8), "G": GOLD, "H": mc("chiseled_stone_bricks"), "L": mc("spruce_planks"), "p": mc("spruce_planks")}
    rules = [{"rows": (0, 3), "chars": "G", "mode": "centre", "t": 1}]
    return bpl.extrude(bp, pal, 7, pad=3, rules=rules, room_wall="B", room_rows=(8, 25), open_x=[(15, 29)], loot=loot)


def longship(bp, loot):
    rows, W = bp["rows"], bp["width"]
    deck = 18
    hull = [x for r in range(deck, bp["height"]) for x in range(W) if rows[r][x] != " "]
    xa, xb, K, Bmax = min(hull), max(hull), bp["height"] - 1, 5
    x0 = min(x for x in range(W) if rows[4][x] == "L")
    mast = min(x for x in range(25, 40) if rows[15][x] == "B")

    def half(x, row):
        u = (min(max(x, xa), xb) - xa) / (xb - xa)
        e = min(u, 1 - u)
        fx = min(1.0, 0.25 + e * 3.0)
        fy = 0.55 + 0.45 * (K - max(row, deck)) / (K - deck)
        return max(1, round(Bmax * fx * fy))

    def beam(x, y, z, row):
        if row < deck:
            return LOG("x" if row == 3 else "y")
        return pick((68, mc("spruce_planks")), (32, mc("dark_oak_planks")))(x, y, z, row)

    def trim(x, y, z, row):
        if row < 16:                                   # sail stripes, alternately red and blue
            return mc("red_wool") if ((x - x0) // 4) % 2 == 0 else mc("blue_wool")
        return mc("dark_oak_planks")

    pal = {"B": beam, "G": mc("gold_block"), "H": trim, "L": mc("white_wool"), "p": mc("spruce_planks")}
    rules = [{"rows": (16, 17), "chars": "G", "mode": "sides", "t": 1},
             {"rows": (0, 15), "chars": "G", "mode": "centre", "t": 1},
             {"rows": (4, 14), "chars": "LH", "mode": "centre", "t": 0},
             {"rows": (2, 3), "chars": "B", "mode": "centre", "t": 0},
             {"rows": (0, 17), "chars": "B", "mode": "centre", "t": 1}]

    def chest_pos(k, x, row, role):
        hw = half(x, row)
        z = (-1, 1, 0)[k % 3]
        return max(-(hw - 1), min(hw - 1, z)), "south"

    S, meta = bpl.extrude(bp, pal, 2 * Bmax + 1, half=half, rules=rules, room_wall="B", room_rows=(deck, 22), clear=False,
                          loot=loot, chest_pos=chest_pos)
    f, Hz = meta["frame"], meta["Hz"]
    for row in range(3, 15):                           # the mast runs up through the sail
        S.put(mast, f.ty(row), Hz, LOG("x" if row == 3 else "y"))
    return S, meta


def shrine(bp, loot):
    rows = bp["rows"]
    pal = {"B": weathered(32, 18), "G": GOLD, "H": pick((60, mc("chiseled_stone_bricks")), (40, mc("mossy_stone_bricks"))),
           "floor": pick((45, mc("mossy_cobblestone")), (55, mc("stone_bricks"))), "L": mc("spruce_planks")}
    A = bp["ground_row"]

    def half(x, row):
        return 5 if 17 <= row <= 22 else 6 if row == 23 else 7

    rules = [{"rows": (9, 9), "chars": " .", "x": (19, 21), "mode": "core", "t": 1, "key": "floor"},
             {"rows": (10, 16), "chars": ".p", "x": (19, 21), "mode": "core", "t": 1, "key": "B"},
             {"rows": (9, 9), "chars": "G", "mode": "as", "key": "floor"},
             {"rows": (6, 8), "chars": "G", "mode": "limit", "t": 2},
             {"rows": (2, 8), "chars": "H", "mode": "colonnade", "pitch": 6}]
    S, meta = bpl.extrude(bp, pal, 15, pad=3, half=half, rules=rules, room_wall="B", room_rows=(17, 22), clear=False, loot=loot,
                          chest_pos=lambda k, x, row, role: (2, "north"))
    f, Hz = meta["frame"], meta["Hz"]
    gty = f.ty(A)
    for (x, y, z), b in list(S.blocks.items()):         # ruin: more is missing the higher it stands
        hgt = y - (gty + 1)
        if hgt >= 1 and b[0] not in ("minecraft:air", "minecraft:chest", "minecraft:gold_block", "minecraft:polished_blackstone_bricks") \
                and h(x, y, z) < 8 + 8 * hgt:
            S.remove(x, y, z)
    # a ruin does not float: drop above-ground blocks that no longer touch the ground through other blocks
    solid = {p for p, b in S.blocks.items() if b[0] != "minecraft:air" and p[1] > gty}
    seen, stack = set(), [p for p in solid if p[1] == gty + 1]
    while stack:
        p = stack.pop()
        if p in seen:
            continue
        seen.add(p)
        for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            q = (p[0] + d[0], p[1] + d[1], p[2] + d[2])
            if q in solid and q not in seen:
                stack.append(q)
    for p in solid - seen:
        S.remove(*p)
    bpl.ladder_column(S, 20, Hz - 1, f.ty(22), f.ty(9), "south")
    for row in range(17, 23):
        S.put(20, f.ty(row), Hz - 2, mc("stone_bricks"))
    return S, meta


def hall(bp, loot):
    W = bp["width"]
    cx = W // 2
    pal = {"B": weathered(8, 8), "G": GOLD, "H": mc("chiseled_stone_bricks"), "w": mc("polished_andesite"),
           "L": pick((60, mc("spruce_planks")), (40, mc("dark_oak_planks"))), "p": mc("spruce_planks")}

    def half(x, row):
        return 6 if 35 <= row <= 40 else 7 if 34 <= row <= 42 else 17

    rules = [{"rows": (27, 34), "chars": ".p ", "x": (cx - 9, cx - 7), "mode": "core", "t": 1, "key": "B"},
             {"rows": (34, 34), "chars": " ", "x": (17, 47), "mode": "as", "key": "B"},
             {"rows": (13, 13), "chars": "H", "mode": "colonnade", "pitch": 6},
             {"rows": (14, 26), "chars": "w", "mode": "colonnade", "pitch": 6},
             {"rows": (13, 26), "chars": "B", "x": (cx - 13, cx - 12), "mode": "limit", "t": 11},
             {"rows": (13, 26), "chars": "B", "x": (cx + 12, cx + 13), "mode": "limit", "t": 11},
             {"rows": (22, 26), "chars": ".", "x": (cx - 13, cx - 12), "mode": "limit", "t": 11, "gap": 1, "key": "B"},
             {"rows": (22, 26), "chars": ".", "x": (cx + 12, cx + 13), "mode": "limit", "t": 11, "gap": 1, "key": "B"},
             {"rows": (23, 26), "chars": "G", "mode": "limit", "t": 2}]

    def torch_at(x, row, hh):
        return (-9, "south") if row < 35 else None

    def chest_pos(k, x, row, role):
        if role == "cella":
            return 0, ("east" if x < cx else "west")
        return -5, "south"

    S, meta = bpl.extrude(bp, pal, 35, pad=0, half=half, rules=rules, z_inset_rows=(27, 28), room_wall="B", room_rows=(35, 42),
                          loot=loot, chest_pos=chest_pos, torch_at=torch_at)
    f, Hz = meta["frame"], meta["Hz"]
    wall = pal["B"]
    for x in range(cx - 13, cx + 14):                    # the cella's own north and south walls, each with a door
        for row in range(13, 27):
            for dz in (-11, -10, 10, 11):
                if abs(x - cx) <= 1 and row >= 22:
                    S.put(x, f.ty(row), Hz + dz, AIR)
                else:
                    S.put(x, f.ty(row), Hz + dz, wall(x, f.ty(row), Hz + dz, row))
    bpl.hollow(S, f.ty(7), f.ty(0), 1)                   # the pediment is a shell
    bpl.ladder_column(S, cx - 8, Hz - 1, f.ty(40), f.ty(27), "south")
    for row in range(35, 41):
        S.put(cx - 8, f.ty(row), Hz - 2, wall(cx - 8, f.ty(row), Hz - 2, row))
    return S, meta


def barrow(bp, loot):
    rows = bp["rows"]
    r0 = list(rows[0])
    for x in (2, 3):                                     # the top-wall gap was the Terraria shaft; here the shaft rises through the ceiling
        r0[x] = "L"
    bp["rows"][0] = "".join(r0)
    moss = pick((40, mc("deepslate_bricks")), (22, mc("mossy_stone_bricks")), (14, mc("cracked_deepslate_bricks")),
                (14, mc("blackstone")), (10, mc("moss_block")))
    hel = pick((70, mc("deepslate_bricks")), (15, mc("cracked_deepslate_bricks")), (15, mc("blackstone")))
    pal = {"L": moss, "B": hel, "G": hel, "H": mc("chiseled_deepslate"), "wall": mc("deepslate_bricks"),
           "floor": pick((75, mc("deepslate_tiles")), (25, mc("cracked_deepslate_tiles"))), "ceiling": mc("deepslate_bricks"),
           "lantern": mc("soul_lantern", hanging="true", waterlogged="false"),
           "spike": mc("pointed_dripstone", thickness="tip", vertical_direction="up", waterlogged="false")}
    ex, ez = bp["entrance"]
    return bpl.plan(bp, pal, wall_h=4, shaft=(ex, ez + 1, ex + 1, ez + 2), shaft_len=9, collar=2, loot=loot)


if __name__ == "__main__":
    for sid in SNAKE:
        S, meta = build(sid)
        print(sid, S.size, len(S.blocks), "start_height", meta["start_height"])
