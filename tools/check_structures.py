#!/usr/bin/env python3
"""Read the six translated structure templates back from data/asgard/structure/*.nbt, check them and draw them.

    PYTHONPATH=<pylibs> py -3.10 tools/check_structures.py [--ascii] [--png]

Per template: size, block count, chest count, loot tables (must exist), air pockets (air blocks the template places), and failures if there is
no chest or no air pocket. --ascii prints a horizontal slice and a side slice; --png renders an isometric picture to site/img/shots/structure-<name>.png
(needs Pillow). Exit code 1 on any failure.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shadwlib import nbt  # noqa: E402
import from_blueprint as fb  # noqa: E402

DATA = ROOT / "src/main/resources/data/asgard"
SHOTS = ROOT / "site/img/shots"

COL = {"stone_bricks": (125, 125, 125), "mossy_stone_bricks": (104, 126, 96), "cracked_stone_bricks": (112, 112, 112),
       "chiseled_stone_bricks": (140, 140, 138), "gold_block": (250, 210, 60), "polished_blackstone_bricks": (50, 46, 54),
       "spruce_planks": (114, 84, 48), "dark_oak_planks": (66, 43, 20), "spruce_log": (88, 64, 36), "white_wool": (235, 235, 235),
       "red_wool": (160, 40, 36), "blue_wool": (50, 70, 160), "grass_block": (96, 160, 56), "moss_block": (89, 109, 45),
       "polished_andesite": (140, 142, 140), "mossy_cobblestone": (95, 120, 90), "deepslate_bricks": (60, 60, 64),
       "cracked_deepslate_bricks": (56, 56, 60), "blackstone": (42, 36, 44), "chiseled_deepslate": (54, 54, 58),
       "deepslate_tiles": (52, 52, 56), "cracked_deepslate_tiles": (50, 50, 54), "chest": (170, 110, 30), "ladder": (150, 110, 60),
       "packed_ice": (140, 170, 230), "blue_ice": (100, 150, 240), "snow_block": (245, 250, 250), "tuff_bricks": (110, 112, 100), "polished_tuff": (110, 112, 104), "light_blue_wool": (90, 170, 220), "wall_torch": (255, 190, 60), "lantern": (255, 190, 60), "soul_lantern": (80, 200, 220), "pointed_dripstone": (130, 100, 80)}
GLYPH = {"stone_bricks": "#", "mossy_stone_bricks": "m", "cracked_stone_bricks": "#", "chiseled_stone_bricks": "H", "gold_block": "G",
         "polished_blackstone_bricks": "g", "spruce_planks": "=", "dark_oak_planks": "=", "spruce_log": "|", "white_wool": "w", "red_wool": "r",
         "blue_wool": "b", "grass_block": "^", "moss_block": "^", "polished_andesite": "O", "mossy_cobblestone": "m", "deepslate_bricks": "%",
         "cracked_deepslate_bricks": "%", "blackstone": "%", "chiseled_deepslate": "H", "deepslate_tiles": "%", "cracked_deepslate_tiles": "%",
         "chest": "C", "ladder": "L", "packed_ice": "i", "blue_ice": "i", "snow_block": "s", "tuff_bricks": "%", "polished_tuff": "O", "light_blue_wool": "w", "wall_torch": "t", "lantern": "t", "soul_lantern": "t", "pointed_dripstone": "v"}


def load(path):
    root = nbt.loads(path.read_bytes())
    pal = [e["Name"][1].split(":")[1] for e in root["palette"][1][1]]
    blocks = {}
    chests = []
    for b in root["blocks"][1][1]:
        x, y, z = b["pos"][1][1]
        name = pal[b["state"][1]]
        blocks[(x, y, z)] = name
        if name == "chest":
            chests.append(b["nbt"][1]["LootTable"][1])
    return tuple(root["size"][1][1]), blocks, chests


def ascii_views(size, blocks):
    sx, sy, sz = size
    out = []
    airs = {}
    for (x, y, z), n in blocks.items():
        if n == "air":
            airs[y] = airs.get(y, 0) + 1
    ymid = max(airs, key=lambda y: (airs[y], -y)) if airs else 0     # the layer with the most room: the floor plan of the inside
    out.append(f"  horizontal slice y={ymid} (x across, z down; ' ' nothing, '.' air)")
    for z in range(sz):
        out.append("  " + "".join(GLYPH.get(blocks.get((x, ymid, z), ""), "." if blocks.get((x, ymid, z)) == "air" else " ") if (x, ymid, z) in blocks else " " for x in range(sx)))
    zc = {}
    for (x, y, z), n in blocks.items():
        if n == "air":
            zc[z] = zc.get(z, 0) + 1
    zmid = max(zc, key=lambda z: (zc[z], -abs(z - sz // 2))) if zc else sz // 2
    out.append(f"  side slice z={zmid} (x across, y up)")
    for y in range(sy - 1, -1, -1):
        out.append("  " + "".join((GLYPH.get(blocks[(x, y, zmid)], "?") if blocks[(x, y, zmid)] != "air" else ".") if (x, y, zmid) in blocks else " " for x in range(sx)))
    return "\n".join(out)


def render(name, size, blocks):
    from PIL import Image, ImageDraw
    sx, sy, sz = size
    s = max(2, min(7, 900 // (sx + sz)))
    solid = {p for p, n in blocks.items() if n != "air"}
    W = (sx + sz) * s + 20
    H = (sx + sz) * s // 2 + sy * s + 20
    im = Image.new("RGB", (W, H), (24, 28, 40))
    d = ImageDraw.Draw(im)
    ox, oy = sz * s + 10, sy * s + 10
    order = sorted(solid, key=lambda p: (p[0] + p[2], p[1]))
    for (x, y, z) in order:
        top = (x, y + 1, z) not in solid
        r = (x + 1, y, z) not in solid
        f = (x, y, z + 1) not in solid
        if not (top or r or f):
            continue
        c = COL.get(blocks[(x, y, z)], (200, 0, 200))
        px, py = ox + (x - z) * s, oy + (x + z) * s // 2 - y * s
        if top:
            d.polygon([(px, py - s), (px + s, py - s // 2 - s // 2 + s // 2), (px, py), (px - s, py - s // 2)], fill=c) if False else \
                d.polygon([(px, py - s // 2 - s // 2), (px + s, py - s // 2), (px, py), (px - s, py - s // 2)], fill=tuple(min(255, int(v * 1.12)) for v in c))
        if r:
            d.polygon([(px, py), (px + s, py - s // 2), (px + s, py + s // 2), (px, py + s)], fill=tuple(int(v * 0.62) for v in c))
        if f:
            d.polygon([(px, py), (px - s, py - s // 2), (px - s, py + s // 2), (px, py + s)], fill=tuple(int(v * 0.8) for v in c))
    # crop to content
    bbox = im.getbbox()
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = SHOTS / f"structure-{name}.png"
    im.crop((max(0, bbox[0] - 8), max(0, bbox[1] - 8), min(W, bbox[2] + 8), min(H, bbox[3] + 8))).save(out)
    return out


def main():
    args = sys.argv[1:]
    bad = 0
    for sid, snake in fb.SNAKE.items():
        for v in range(fb.VARIANTS[sid]):
            path = DATA / "structure" / f"{snake}_{v}.nbt"
            size, blocks, chests = load(path)
            air = sum(1 for n in blocks.values() if n == "air")
            solid = len(blocks) - air
            miss = [lt for lt in set(chests) if not (DATA / "loot_table" / (lt.split(":")[1] + ".json")).exists()]
            ok = bool(chests) and air > 0 and not miss
            bad += not ok
            print(f"{'OK  ' if ok else 'FAIL'} {path.name}: size {size}, {solid} solid blocks, {air} air, {len(chests)} chests {sorted(set(chests))}"
                  + (f" MISSING LOOT {miss}" if miss else ""))
            if v == 0 and "--ascii" in args:
                print(ascii_views(size, blocks))
            if v == 0 and "--png" in args:
                print("   picture:", render(snake, size, blocks))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
