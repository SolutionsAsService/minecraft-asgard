"""kinds: themed 3D builders for the structure kinds of the Terraria generator (shadwtmod.tlib.structs), on top of blueprint.py.

Each builder takes the blueprint dict, a palette and a loot function and returns (Structure, meta). The palette maps the tile characters
'B' 'G' 'H' 'L' 'p' 'w' (and a few named keys per kind) to a block state or to f(x, y, z, row); a mod's driver builds it from the structure's
tile_map (tile name -> block), so one builder serves every mod: Asgard's watchtower, Khemet's scarab tower and Olympia's lighthouse are the same
`tower` with different stone. How each kind gets its depth is the choice made once, here:

    tower / ziggurat / pyramid   lathe (square): a hollow stepped or straight tower; `hollow` leaves the big masses as shells
    gate                         extrude 7 thick, towers closed, the passage open through z
    ship                         extrude with a beam that narrows toward bow, stern and keel; sail and mast on the centre line
    shrine                       extrude 15 deep, pillars at the court edges, ruin gaps, a ladder shaft to a sunken chamber
    temple                       extrude 35 long: gabled, colonnade ring, walled cella with doors, ladder shaft to a crypt
    maze                         plan: a labyrinth as a floor plan, walls 4 tall, a ladder shaft up to the surface
    vault                        extrude 15 deep: a sealed hall with pillars, a ladder shaft up to the surface
    sphinx                       extrude with a narrower head and two paws, a hollow body, a ladder shaft to the vault below
    colossus                     extrude 11 deep: a hollow statue, ladders through the legs, a raised arm on the centre line
    obelisk_court                lathe for the stepped court and the great obelisk, four small obelisks placed by hand, a ladder shaft to the cache

The row numbers inside are those of the generator's fixed layouts for each kind (a gate is always 45 wide and so on). Stdlib only.
"""
from . import blueprint as bpl
from .structure import state, AIR, chest, hole  # noqa: F401

_SEED = [0]


def set_seed(v):
    """Vary the weathering: a different seed gives the same shape with other moss and cracks."""
    _SEED[0] = v


def scatter(x, y, z):
    s = _SEED[0]
    return hole(x + 37 * s, y + 11 * s, z + 5 * s)


def mc(name, **props):
    return state("minecraft:" + name, **props)


def mix(base, *extras):
    """base block with percentages of other blocks by deterministic scatter: mix(stone, (14, mossy), (10, cracked))"""
    def f(x, y, z, row):
        v, t = scatter(x, y, z), 0
        for pct, b in extras:
            t += pct
            if v < t:
                return b
        return base
    return f


def pick(*weighted):
    """weighted choice by scatter: pick((60, a), (40, b))"""
    def f(x, y, z, row):
        v, t = scatter(x, y, z), 0
        for w, b in weighted:
            t += w
            if v < t:
                return b
        return weighted[-1][1]
    return f


def log(axis="y"):
    return mc("spruce_log", axis=axis)


def _get(pal, key, default=None):
    return pal[key] if key in pal else default


def _at(v, x, y, z, row):
    return v(x, y, z, row) if callable(v) else v


# ---------- tower, ziggurat, pyramid ----------

def tower(bp, pal, loot, *, pillar_rows=(), shell=0, pad=4, metric="square"):
    """A square tower spun from the right half. `pillar_rows` makes an open lookout; `shell` > 0 hollows solid masses to that thickness (pyramids)."""
    S, meta = bpl.lathe(bp, pal, metric=metric, pad=pad, pillar_rows=list(pillar_rows), loot=loot)
    if shell:
        bpl.hollow(S, 0, S.size[1], shell)
    return S, meta


# ---------- gate ----------

def gate(bp, pal, loot):
    rules = [{"rows": (0, 3), "chars": "G", "mode": "centre", "t": 1}]
    return bpl.extrude(bp, pal, 7, pad=3, rules=rules, room_wall="B", room_rows=(8, 25), open_x=[(15, 29)], loot=loot)


# ---------- ship ----------

def ship(bp, pal, loot):
    """pal: B hull, G shields and figurehead, H trim (or `trim`), L sail (or `sail`), `stripe_a`, `stripe_b`, optional `mast` f(axis)."""
    rows, W = bp["rows"], bp["width"]
    deck = 18
    hull = [x for r in range(deck, bp["height"]) for x in range(W) if rows[r][x] != " "]
    xa, xb, K, Bmax = min(hull), max(hull), bp["height"] - 1, 5
    x0 = min(x for x in range(W) if rows[4][x] == "L")
    mast = min(x for x in range(25, 40) if rows[15][x] == "B")
    mast_block = _get(pal, "mast", log)
    stripe_a, stripe_b = _get(pal, "stripe_a", mc("red_wool")), _get(pal, "stripe_b", mc("blue_wool"))
    trim = _get(pal, "trim", pal["H"])

    def half(x, row):
        u = (min(max(x, xa), xb) - xa) / (xb - xa)
        e = min(u, 1 - u)
        fx = min(1.0, 0.25 + e * 3.0)
        fy = 0.55 + 0.45 * (K - max(row, deck)) / (K - deck)
        return max(1, round(Bmax * fx * fy))

    def beam(x, y, z, row):
        if row < deck:
            return mast_block("x" if row == 3 else "y")
        return _at(pal["B"], x, y, z, row)

    def stripes(x, y, z, row):
        if row < 16:
            return stripe_a if ((x - x0) // 4) % 2 == 0 else stripe_b
        return _at(trim, x, y, z, row)

    p2 = {"B": beam, "G": pal["G"], "H": stripes, "L": _get(pal, "sail", pal.get("L")), "p": _get(pal, "p", pal["B"])}
    rules = [{"rows": (16, 17), "chars": "G", "mode": "sides", "t": 1},
             {"rows": (0, 15), "chars": "G", "mode": "centre", "t": 1},
             {"rows": (4, 14), "chars": "LH", "mode": "centre", "t": 0},
             {"rows": (2, 3), "chars": "B", "mode": "centre", "t": 0},
             {"rows": (0, 17), "chars": "B", "mode": "centre", "t": 1}]

    def chest_pos(k, x, row, role):
        hw = half(x, row)
        z = (-1, 1, 0)[k % 3]
        return max(-(hw - 1), min(hw - 1, z)), "south"

    S, meta = bpl.extrude(bp, p2, 2 * Bmax + 1, half=half, rules=rules, room_wall="B", room_rows=(deck, 22), clear=False, loot=loot, chest_pos=chest_pos)
    f, Hz = meta["frame"], meta["Hz"]
    for row in range(3, 15):                           # the mast runs up through the sail
        S.put(mast, f.ty(row), Hz, mast_block("x" if row == 3 else "y"))
    return S, meta


# ---------- ruined shrine ----------

def shrine(bp, pal, loot, *, seedless=False):
    """pal: B ruin stone, G altar, H columns, floor (the court floor), `rail` unused."""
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
    keepers = ("minecraft:air", "minecraft:chest")
    for (x, y, z), b in list(S.blocks.items()):         # ruin: more is missing the higher it stands
        hgt = y - (gty + 1)
        if hgt >= 1 and b[0] not in keepers and not _is_altar(b) and scatter(x, y, z) < 8 + 8 * hgt:
            S.remove(x, y, z)
    solid = {p for p, b in S.blocks.items() if b[0] != "minecraft:air" and p[1] > gty}      # a ruin does not float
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
        S.put(20, f.ty(row), Hz - 2, _at(pal["B"], 20, f.ty(row), Hz - 2, row))
    return S, meta


def _is_altar(b):
    return b[0] in ("minecraft:gold_block", "minecraft:polished_blackstone_bricks", "minecraft:copper_block", "minecraft:cut_copper",
                    "minecraft:oxidized_copper", "minecraft:oxidized_cut_copper", "minecraft:lapis_block", "minecraft:chiseled_sandstone",
                    "minecraft:cut_sandstone", "minecraft:smooth_sandstone")


# ---------- temple ----------

def temple(bp, pal, loot):
    """pal: B walls, G altar, H capitals and frieze, w columns, L the tympanum."""
    W = bp["width"]
    cx = W // 2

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
                    S.put(x, f.ty(row), Hz + dz, _at(wall, x, f.ty(row), Hz + dz, row))
    bpl.hollow(S, f.ty(7), f.ty(0), 1)                   # the pediment is a shell
    bpl.ladder_column(S, cx - 8, Hz - 1, f.ty(40), f.ty(27), "south")
    for row in range(35, 41):
        S.put(cx - 8, f.ty(row), Hz - 2, _at(wall, cx - 8, f.ty(row), Hz - 2, row))
    return S, meta


# ---------- maze ----------

def maze(bp, pal, loot, *, shaft_len=9, wall_h=4, boss=None):
    """pal: L, B, G, H walls, floor, ceiling, wall (the shaft's), lantern, spike. `boss`: an entity id placed in the lair."""
    rows = list(bp["rows"])
    r0 = list(rows[0])
    for x in (2, 3):                                     # the top-wall gap was the Terraria shaft; here the shaft rises through the ceiling
        r0[x] = "L"
    bp = dict(bp, rows=["".join(r0)] + rows[1:])
    ex, ez = bp["entrance"]
    S, meta = bpl.plan(bp, pal, wall_h=wall_h, shaft=(ex, ez + 1, ex + 1, ez + 2), shaft_len=shaft_len, collar=2, loot=loot)
    if boss and "minotaur_lair" in bp["rooms"]:          # the creature that waits in the lair (the room at the maze's centre)
        x0, z0, x1, z1 = bp["rooms"]["minotaur_lair"]
        S.entity((x0 + x1) // 2, 1, (z0 + z1) // 2, boss)
    return S, meta


# ---------- buried vault ----------

def vault(bp, pal, loot, *, shaft_len=16, collar=2):
    """pal: B masonry, G the lintel course, H pillars, K spikes, optional `wall` for the shaft."""
    rules = [{"rows": (3, 12), "chars": "H", "mode": "colonnade", "pitch": 6}]
    S, meta = bpl.extrude(bp, pal, 15, top=shaft_len + collar, rules=rules, room_wall="B", room_rows=(3, 12), clear=False, loot=loot,
                          chest_pos=lambda k, x, row, role: (4, "north"))
    f, Hz = meta["frame"], meta["Hz"]
    y_ground = f.ty(0) + shaft_len
    wall = _get(pal, "wall", pal["B"])
    bpl.shaft_up(S, 16, Hz - 3, 17, Hz - 2, f.ty(2), y_ground, wall, collar=collar, y_floor=f.ty(12), pier=_get(pal, "pier"))
    meta["start_height"] = -(y_ground + 1)
    meta["ground_ty"] = y_ground
    return S, meta


# ---------- sphinx ----------

def sphinx(bp, pal, loot):
    """pal: B body, G the beard and crest, H, L the headdress."""
    def half(x, row):
        if row >= 34:
            return 8
        if 38 <= row <= 41:
            return 7
        if x >= 43 and row <= 24:
            return 5
        if x >= 43:
            return 6
        return 8

    rules = [{"rows": (34, 37), "chars": ". p", "x": (24, 27), "mode": "core", "t": 1, "key": "B"},
             {"rows": (19, 24), "chars": "G", "x": (60, 66), "mode": "centre", "t": 1},
             {"rows": (0, 2), "chars": "GL", "mode": "centre", "t": 3}]

    def chest_pos(k, x, row, role):
        return (-6 if role == "sphinx" else -5), "south"

    S, meta = bpl.extrude(bp, pal, 17, half=half, rules=rules, room_wall="B", room_rows=(26, 41), loot=loot, chest_pos=chest_pos, pad=0)
    f, Hz = meta["frame"], meta["Hz"]
    bpl.ladder_column(S, 25, Hz - 1, f.ty(41), f.ty(34), "south")
    for row in range(38, 42):
        S.put(25, f.ty(row), Hz - 2, _at(pal["B"], 25, f.ty(row), Hz - 2, row))
    return S, meta


# ---------- colossus ----------

def colossus(bp, pal, loot):
    """pal: B statue stone, G bronze (the crown, torch, belt), H, L."""
    rules = [{"rows": (5, 14), "chars": "BGH", "x": (33, 40), "mode": "centre", "t": 1},
             {"rows": (0, 1), "chars": "G", "mode": "centre", "t": 0}]
    return bpl.extrude(bp, pal, 11, pad=3, rules=rules, room_wall="B", room_rows=(4, 70), loot=loot)


# ---------- obelisk court ----------

def obelisk_court(bp, pal, loot):
    """pal: B, G cap, H bands, L court floor."""
    cx, g = bp["width"] // 2, bp["ground_row"]
    rows = bp["rows"]

    def replace(dx, dz, r, row, ch):
        if row < 33 and r >= 10 and ch != " ":
            return " "                                   # the small obelisks are placed by hand below
        if 34 <= row <= 42 and ch in ".p":                # one 3 wide stair shaft instead of a ring
            return ch if (dx >= 3 and dx <= 6 and abs(dz) <= 1) else "B"
        return ch

    S, meta = bpl.lathe(bp, pal, metric="square", pad=3, loot=loot, replace=replace)
    f, c = meta["frame"], meta["centre"][0]
    xl = 5                                              # the profile column of a small obelisk (two wide, 5..6)
    for sx in (-1, 1):
        for sz in (-1, 1):
            for row in range(20, 33):
                ch = rows[row][xl]
                if ch == " ":
                    continue
                for ox in (0, 1):
                    for oz in (0, 1):
                        x, z = c + sx * 14 + ox, c + sz * 14 + oz
                        S.put(x, f.ty(row), z, _at(pal[ch if ch in "BGHL" else "B"], x, f.ty(row), z, row))
    lx, lz = c + 4, c - 1
    bpl.ladder_column(S, lx, lz, f.ty(48), f.ty(33), "south")
    for row in range(43, 49):
        S.put(lx, f.ty(row), lz - 1, _at(pal["B"], lx, f.ty(row), lz - 1, row))
    return S, meta


KINDS = {"watchtower": tower, "ziggurat": tower, "grand_pyramid": tower, "gate": gate, "longship": ship, "ruined_shrine": shrine,
         "greek_temple": temple, "labyrinth": maze, "buried_vault": vault, "sphinx": sphinx, "colossus": colossus, "obelisk_court": obelisk_court}
