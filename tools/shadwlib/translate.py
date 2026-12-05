"""translate: the shared machinery for a mod that translates a Terraria mod's structures (see kinds.py, blueprint.py).

A mod's tools/from_blueprint.py (the driver) exports NS, NAMES {id: (snake, display name)}, SNAKE, VARIANTS, DESC {id: (text, caption)}, SNAP (the
snapshot dict) and build(id, variant) -> (Structure, meta). This module does the rest, so the mod's scripts are a few lines each:

    snapshot(ids, terraria_repo, shadw_modding, out)     refresh tools/blueprints/structures.json from the Terraria mod (read-only)
    generate(fb, cfg, items, mod_dir)                     templates, structure / structure_set / template_pool / biome tag JSON, chest loot, lang file
    check(fb, mod_dir, argv)                              read the templates back: size, blocks, chests, loot tables; --ascii slices, --png isometric renders
    site(fb, page)                                        write the structures page section between TRANSLATED markers

`cfg[id]` = (spacing, separation, salt, biomes, step, terrain_adaptation, max_distance_from_center, spawn_overrides[, heightmap]). `items` maps a Terraria item
("mod:Name", "vanilla:Name") to a Minecraft item id or ("potion", potion id). Everything writes LF line endings. Stdlib (Pillow only for --png).
"""
import json
import sys
from pathlib import Path

from . import nbt


def _write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


# ---------- snapshot ----------

def snapshot(ids, terraria_repo, shadw_modding, out):
    sys.path.insert(0, str(Path(shadw_modding) / "adapters/terraria-tmodloader/lib"))
    from shadwtmod.tlib import structs  # noqa: E402
    specs = {s["id"]: s for s in json.loads((Path(terraria_repo) / "content/structures.json").read_text(encoding="utf-8"))}
    res = {}
    for i in ids:
        s = specs[i]
        bp = structs.build(s)
        res[i] = {"kind": s["kind"], "site": s.get("site", "surface"), "tile_map": s.get("tile_map", {}), "chest_loot": s["chest_loot"],
                  "blueprint": {k: (list(v) if isinstance(v, tuple) else v) for k, v in bp.items()
                                if k in ("width", "height", "ground_row", "rows", "chests", "entrance", "rooms")}}
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    return len(res)


# ---------- generate ----------

def _pool(entry, items):
    item = items[entry["item"]]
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


def generate(fb, cfg, items, mod_dir, lang_file):
    D = Path(mod_dir) / "src/main/resources/data" / fb.NS
    lang = {}
    for sid, c in cfg.items():
        spacing, sep, salt, biomes, step, adapt, maxd, spawns = c[:8]
        heightmap = c[8] if len(c) > 8 else "WORLD_SURFACE_WG"
        snake = fb.SNAKE[sid]
        for v in range(fb.VARIANTS[sid]):
            S, meta = fb.build(sid, v)
            (D / "structure").mkdir(parents=True, exist_ok=True)
            (D / "structure" / f"{snake}_{v}.nbt").write_bytes(S.dumps())
        _write(D / "worldgen/structure" / f"{snake}.json", {
            "type": "minecraft:jigsaw", "biomes": f"#{fb.NS}:has_structure/{snake}", "step": step, "spawn_overrides": spawns,
            "terrain_adaptation": adapt, "start_pool": f"{fb.NS}:{snake}", "size": 1, "start_height": {"absolute": meta["start_height"]},
            "project_start_to_heightmap": heightmap, "max_distance_from_center": maxd, "use_expansion_hack": False})
        _write(D / "worldgen/template_pool" / f"{snake}.json", {"fallback": "minecraft:empty", "elements": [
            {"weight": 1, "element": {"element_type": "minecraft:single_pool_element", "location": f"{fb.NS}:{snake}_{i}",
                                      "processors": "minecraft:empty", "projection": "rigid"}} for i in range(fb.VARIANTS[sid])]})
        _write(D / "worldgen/structure_set" / f"{snake}.json", {
            "structures": [{"structure": f"{fb.NS}:{snake}", "weight": 1}],
            "placement": {"type": "minecraft:random_spread", "spacing": spacing, "separation": sep, "salt": salt}})
        _write(D / "tags/worldgen/biome/has_structure" / f"{snake}.json", {"values": biomes})
        for role, entries in fb.SNAP[sid]["chest_loot"].items():
            _write(D / "loot_table/chests" / f"{snake}_{role}.json", {"type": "minecraft:chest", "pools": [_pool(e, items) for e in entries]})
        lang[f"structure.{fb.NS}.{snake}"] = fb.NAMES[sid][1]
    _write(Path(lang_file), lang)
    return list(fb.SNAKE.values())


# ---------- check ----------

COL = {"stone_bricks": (125, 125, 125), "mossy_stone_bricks": (104, 126, 96), "cracked_stone_bricks": (112, 112, 112),
       "chiseled_stone_bricks": (140, 140, 138), "gold_block": (250, 210, 60), "polished_blackstone_bricks": (50, 46, 54),
       "spruce_planks": (114, 84, 48), "dark_oak_planks": (66, 43, 20), "oak_planks": (160, 130, 80), "spruce_log": (88, 64, 36),
       "white_wool": (235, 235, 235), "red_wool": (160, 40, 36), "blue_wool": (50, 70, 160), "light_blue_wool": (90, 170, 220),
       "grass_block": (96, 160, 56), "moss_block": (89, 109, 45), "polished_andesite": (140, 142, 140), "mossy_cobblestone": (95, 120, 90),
       "deepslate_bricks": (60, 60, 64), "cracked_deepslate_bricks": (56, 56, 60), "blackstone": (42, 36, 44), "chiseled_deepslate": (54, 54, 58),
       "deepslate_tiles": (52, 52, 56), "cracked_deepslate_tiles": (50, 50, 54), "chest": (170, 110, 30), "ladder": (150, 110, 60),
       "wall_torch": (255, 190, 60), "lantern": (255, 190, 60), "soul_lantern": (80, 200, 220), "pointed_dripstone": (130, 100, 80),
       "packed_ice": (140, 170, 230), "blue_ice": (100, 150, 240), "snow_block": (245, 250, 250), "tuff_bricks": (110, 112, 100),
       "polished_tuff": (110, 112, 104), "sandstone": (222, 208, 160), "cut_sandstone": (226, 212, 166), "chiseled_sandstone": (218, 204, 156),
       "smooth_sandstone": (228, 214, 170), "sandstone_bricks": (214, 198, 150), "red_sandstone": (180, 98, 40), "cut_red_sandstone": (184, 102, 44),
       "terracotta": (152, 94, 68), "orange_terracotta": (162, 84, 38), "yellow_terracotta": (186, 133, 36), "lapis_block": (30, 67, 140),
       "mud_bricks": (137, 104, 79), "granite": (149, 103, 85), "polished_granite": (154, 107, 89), "copper_block": (192, 107, 79),
       "cut_copper": (192, 107, 79), "oxidized_cut_copper": (82, 162, 132), "oxidized_copper": (82, 162, 132), "gold": (250, 210, 60),
       "sand": (219, 207, 163), "cobweb": (230, 230, 230), "quartz_block": (235, 229, 222), "quartz_pillar": (235, 230, 224)}
GLYPH_DEFAULT = "#"


def _glyph(name):
    return {"gold_block": "G", "chest": "C", "ladder": "L", "wall_torch": "t", "lantern": "t", "soul_lantern": "t", "pointed_dripstone": "v",
            "chiseled_stone_bricks": "H", "spruce_log": "|"}.get(name, "=" if name.endswith("planks") else "^" if name in ("grass_block", "moss_block")
                                                                 else "w" if name.endswith("wool") else "i" if "ice" in name else GLYPH_DEFAULT)


def load(path):
    root = nbt.loads(path.read_bytes())
    pal = [e["Name"][1].split(":")[1] for e in root["palette"][1][1]]
    blocks, chests = {}, []
    for b in root["blocks"][1][1]:
        x, y, z = b["pos"][1][1]
        name = pal[b["state"][1]]
        blocks[(x, y, z)] = name
        if name == "chest":
            chests.append(b["nbt"][1]["LootTable"][1])
    ents = [e["nbt"][1]["id"][1] for e in root["entities"][1][1]]
    return tuple(root["size"][1][1]), blocks, chests, ents


def ascii_views(size, blocks):
    sx, sy, sz = size
    airs = {}
    for (x, y, z), n in blocks.items():
        if n == "air":
            airs[y] = airs.get(y, 0) + 1
    ymid = max(airs, key=lambda y: (airs[y], -y)) if airs else 0
    out = [f"  horizontal slice y={ymid} (x across, z down; ' ' nothing, '.' air)"]
    for z in range(sz):
        out.append("  " + "".join((_glyph(blocks[(x, ymid, z)]) if blocks[(x, ymid, z)] != "air" else ".") if (x, ymid, z) in blocks else " " for x in range(sx)))
    zc = {}
    for (x, y, z), n in blocks.items():
        if n == "air":
            zc[z] = zc.get(z, 0) + 1
    zmid = max(zc, key=lambda z: (zc[z], -abs(z - sz // 2))) if zc else sz // 2
    out.append(f"  side slice z={zmid} (x across, y up)")
    for y in range(sy - 1, -1, -1):
        out.append("  " + "".join((_glyph(blocks[(x, y, zmid)]) if blocks[(x, y, zmid)] != "air" else ".") if (x, y, zmid) in blocks else " " for x in range(sx)))
    return "\n".join(out)


def render(out, size, blocks, colors):
    from PIL import Image, ImageDraw
    sx, sy, sz = size
    s = max(1, min(7, 900 // (sx + sz)))
    solid = {p for p, n in blocks.items() if n != "air"}
    W = (sx + sz) * s + 20
    H = (sx + sz) * s // 2 + sy * s + 20
    im = Image.new("RGB", (W, H), (24, 28, 40))
    d = ImageDraw.Draw(im)
    ox, oy = sz * s + 10, sy * s + 10
    for (x, y, z) in sorted(solid, key=lambda p: (p[0] + p[2], p[1])):
        top, r, f = (x, y + 1, z) not in solid, (x + 1, y, z) not in solid, (x, y, z + 1) not in solid
        if not (top or r or f):
            continue
        c = colors.get(blocks[(x, y, z)], (200, 0, 200))
        px, py = ox + (x - z) * s, oy + (x + z) * s // 2 - y * s
        if top:
            d.polygon([(px, py - s), (px + s, py - s // 2), (px, py), (px - s, py - s // 2)], fill=tuple(min(255, int(v * 1.12)) for v in c))
        if r:
            d.polygon([(px, py), (px + s, py - s // 2), (px + s, py + s // 2), (px, py + s)], fill=tuple(int(v * 0.62) for v in c))
        if f:
            d.polygon([(px, py), (px - s, py - s // 2), (px - s, py + s // 2), (px, py + s)], fill=tuple(int(v * 0.8) for v in c))
    bbox = im.getbbox()
    out.parent.mkdir(parents=True, exist_ok=True)
    im.crop((max(0, bbox[0] - 8), max(0, bbox[1] - 8), min(W, bbox[2] + 8), min(H, bbox[3] + 8))).save(out)
    return out


def check(fb, mod_dir, argv, colors=None):
    mod_dir = Path(mod_dir)
    data = mod_dir / "src/main/resources/data" / fb.NS
    colors = dict(COL, **(colors or {}))
    bad = 0
    for sid, snake in fb.SNAKE.items():
        for v in range(fb.VARIANTS[sid]):
            path = data / "structure" / f"{snake}_{v}.nbt"
            size, blocks, chests, ents = load(path)
            air = sum(1 for n in blocks.values() if n == "air")
            miss = [lt for lt in set(chests) if not (data / "loot_table" / (lt.split(":")[1] + ".json")).exists()]
            ok = bool(chests) and air > 0 and not miss
            bad += not ok
            print(f"{'OK  ' if ok else 'FAIL'} {path.name}: size {size}, {len(blocks) - air} solid blocks, {air} air, {len(chests)} chests {sorted(set(chests))}"
                  + (f", entities {ents}" if ents else "") + (f" MISSING LOOT {miss}" if miss else ""))
            if v == 0 and "--ascii" in argv:
                print(ascii_views(size, blocks))
            if v == 0 and "--png" in argv:
                print("   picture:", render(mod_dir / f"site/img/shots/structure-{snake}.png", size, blocks, colors))
            unknown = {n for n in blocks.values() if n not in colors and n != "air"}
            if unknown and v == 0:
                print("   (no render colour for", sorted(unknown), ")")
    return 1 if bad else 0


# ---------- site ----------

A, B = "<!-- TRANSLATED:start -->", "<!-- TRANSLATED:end -->"


def _esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;")


def site(fb, page, title, intro, before, sec_class="struct", heading="h3"):
    """Write the section into `page` between the markers; the first time, put it before the `before` text (e.g. '  <h2>Advancements</h2>')."""
    h = [A, f"  <h2>{_esc(title)}</h2>", f"  <p>{intro}</p>"]
    for sid, (snake, name) in fb.NAMES.items():
        d, c = fb.DESC[sid]
        h.append(f'  <section class="{sec_class}" id="{snake}"><{heading}>{_esc(name)}</{heading}><p>{_esc(d)}</p><div class="shots"><figure class="shot"><img src="img/shots/structure-{snake}.png" '
                 f'alt="{_esc(name)}, an isometric render of the template." loading="lazy"><figcaption>{_esc(c)}</figcaption></figure></div></section>')
    h.append('  <p class="meta">Status: these are generated, linted and read back from their template files; they have not yet been loaded in a server or seen in the game. '
             'Placement in a fresh world is untested.</p>')
    h.append(B)
    sec = "\n".join(h)
    p = Path(page)
    s = p.read_bytes().decode("utf-8")
    if A in s:
        i, j = s.index(A), s.index(B) + len(B)
        s = s[:i] + sec + s[j:]
    else:
        i = s.index(before)
        s = s[:i] + sec + "\n" + s[i:]
    p.write_bytes(s.encode("utf-8"))
