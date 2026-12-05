"""blueprint: turn a 2D side-view blueprint into a 3D Minecraft structure template.

A blueprint is the dict the Terraria structure generator (shadwtmod.tlib.structs.build) returns: `width`, `height`, `ground_row`
(the first row at or below ground level; row 0 is the TOP), `rows` (one string per row, one character per tile), `chests`
[(x, y, role)] (x, y is the top-left tile of a 2 by 2 chest), `entrance`. Tile characters:

    ' ' untouched     '.' air with a back wall     'w' air with a column wall     'B' 'G' 'H' 'L' the structure's four solid tiles
    'p' platform     'T' torch     'K' spikes     'C' + 'c' chest (C is the top-left)     'R' rope

A silhouette has no depth, so each converter below invents it in one fixed, stated way. Pick the one that matches the kind of building:

    lathe    spin the right half of the silhouette round the centre column. A hollow tower becomes a hollow square (or round) tower
             with floors; a rope becomes a ladder on the wall, a platform a floor with a hatch, a gap on the left a door, a torch a
             wall torch. For towers, ziggurats, colossi, shrines on a round plan.
    extrude  pull the silhouette sideways along z. A gate gets its thickness, a hull its beam (give `half` a tapering function), a hall
             its length. Per-tile `rules` change how a tile extrudes: only along the sides (pillars), only on the centre line (a mast
             or a sail), limited to a depth (a room's own walls), or hollowed (a shaft). For gates, ships, halls, walls.
    plan     read the rows as a floor plan seen from above (rows are z) and raise the walls: a maze or a labyrinth, with a shaft up to
             the surface.

The block for each tile char comes from a palette dict: a block state, or a function f(x, y, z, row) -> block state, so the weathering
(`hole`) and stripes can depend on the place. Everything is deterministic. The functions return (Structure, meta); meta["start_height"]
is the value for a jigsaw structure's `start_height: {"absolute": ...}` so the ground row of the blueprint lies on the ground.
Stdlib only.
"""
import math
from collections import Counter

from .structure import Structure, state, AIR, chest, hole  # noqa: F401  (re-exported for callers)

SOLID = "BGHL"
AIRISH = ".wTRKCc"


# ---------- small block helpers ----------

def wall_torch(facing):
    """A wall torch; `facing` is the direction it points away from its wall."""
    return state("minecraft:wall_torch", facing=facing)


def ladder(facing):
    """A ladder; `facing` is the side you climb it from (it hangs on the block behind)."""
    return state("minecraft:ladder", facing=facing, waterlogged="false")


def toward(dx, dz):
    """The compass facing that points from (dx, dz) toward the centre (0, 0)."""
    if abs(dz) >= abs(dx):
        return "north" if dz > 0 else "south"
    return "west" if dx > 0 else "east"


def _blk(pal, key, x, y, z, row):
    v = pal[key]
    return v(x, y, z, row) if callable(v) else v


class Frame:
    """Maps blueprint rows to template y: row 0 is the top, `pad` extra rows are added below as a foundation skirt."""

    def __init__(self, bp, pad=0, top=0):
        self.bp, self.W, self.H, self.g = bp, bp["width"], bp["height"], bp["ground_row"]
        self.rows, self.pad, self.top = bp["rows"], pad, top
        self.height = self.H + pad + top

    def ch(self, x, row):
        if 0 <= row < self.H and 0 <= x < self.W and x < len(self.rows[row]):
            return self.rows[row][x]
        return " "

    def ty(self, row):
        return self.pad + self.H - 1 - row

    @property
    def start_height(self):
        """jigsaw start_height so that the blueprint's ground row is the ground: the template's lowest layer is this far below the first air block."""
        return -(self.ty(self.g) + 1)

    def extent(self):
        xs = [x for r in self.rows for x, c in enumerate(r) if c != " "]
        return (min(xs), max(xs)) if xs else (0, self.W - 1)


def hollow(S, y0, y1, keep=1):
    """Empty the inside of a solid mass between layers y0..y1: keep only voxels within `keep` blocks of an open face (a roof or gable that is a shell)."""
    solid = S.blocks                      # read only until the removals below, so no copy of a big structure
    gone = []
    for (x, y, z) in solid:
        if not (y0 <= y <= y1):
            continue
        inside = True
        for k in range(1, keep + 1):
            for d in ((k, 0, 0), (-k, 0, 0), (0, k, 0), (0, -k, 0), (0, 0, k), (0, 0, -k)):
                n = (x + d[0], y + d[1], z + d[2])
                if n not in solid or S.blocks[n][0] == "minecraft:air":
                    inside = False
                    break
            if not inside:
                break
        if inside:
            gone.append((x, y, z))
    for p in gone:
        S.remove(*p)
    return len(gone)


def ladder_column(S, x, z, y0, y1, facing):
    """A ladder from layer y0 up to y1 at (x, z); `facing` is the side you climb from (the block behind it must be solid)."""
    for y in range(y0, y1 + 1):
        S.put(x, y, z, ladder(facing))


# ---------- lathe ----------

def lathe(bp, pal, *, metric="square", pad=4, top=0, clear=True, pillar_rows=(), keep=None, ruin=None, loot=None, door_width=3, replace=None):
    """Spin the right half of the silhouette round the centre column.

    metric        "square" (Chebyshev: a square tower) or "round" (a round tower)
    pad           foundation skirt rows below the blueprint (copies of its bottom row), so it does not float on a slope
    clear         put air where the blueprint is untouched above ground (trees and hills inside the footprint go away)
    pillar_rows   [(row0, row1)] rows where the wall tile is only posts at the corners and the middle of each side (an open lookout)
    keep, ruin    optional filters: keep(dx, dz, r, row, ch) -> bool drops a voxel; ruin(x, y, z, row, ch) -> bool replaces it with air
    replace       replace(dx, dz, r, row, ch) -> a different tile char for this voxel (move a ring-shaped gap to one side, or drop a ring with ' ')
    loot          function role -> loot table id for the chests
    Rope 'R' becomes a ladder against the inner wall (on the side opposite to a door), 'p' a full floor with a hatch round the ladder,
    a left-hand gap in the wall a 3 wide door, 'T' a wall torch, a chest a chest standing on the floor.
    """
    f = Frame(bp, pad, top)
    W, H, g = f.W, f.H, f.g
    cx = W // 2
    R = max(cx, W - 1 - cx)
    n = 2 * R + 1
    S = Structure(n, f.height, n)
    c = R

    def rad(dx, dz):
        return max(abs(dx), abs(dz)) if metric == "square" else int(round(math.hypot(dx, dz)))

    def post(dx, dz, r):
        return (abs(dx) == r and abs(dz) in (0, r)) or (abs(dz) == r and abs(dx) in (0, r))

    for row in range(H):
        y = f.ty(row)
        pr = any(a <= row <= b for a, b in pillar_rows)
        for dz in range(-R, R + 1):
            for dx in range(-R, R + 1):
                r = rad(dx, dz)
                if r > R:
                    continue
                ch = f.ch(cx + r, row)
                if replace:
                    ch = replace(dx, dz, r, row, ch)
                x, z = c + dx, c + dz
                if ch == " ":
                    if clear and row < g:
                        S.put(x, y, z, AIR)
                    continue
                if ch in AIRISH:
                    S.put(x, y, z, AIR)
                    continue
                if (pr and ch in SOLID and r > 0 and not post(dx, dz, r)) or (keep and not keep(dx, dz, r, row, ch)):
                    S.put(x, y, z, AIR)
                    continue
                if ruin and ruin(x, y, z, row, ch):
                    S.put(x, y, z, AIR)
                    continue
                S.put(x, y, z, _blk(pal, ch if ch != "p" else "p", x, y, z, row))
    for k in range(1, pad + 1):                                     # the skirt under the foundation
        y = f.ty(H - 1) - k
        for dz in range(-R, R + 1):
            for dx in range(-R, R + 1):
                r = rad(dx, dz)
                ch = f.ch(cx + r, H - 1) if r <= R else " "
                if ch in SOLID:
                    S.put(c + dx, y, c + dz, _blk(pal, ch, c + dx, y, c + dz, H - 1 + k))

    def inner(row):
        r = 0
        while cx + r < W and f.ch(cx + r, row) in AIRISH:
            r += 1
        return r - 1 if r > 0 else None

    # doors: a gap on the left half where the right half is wall
    door_side = 0
    for row in range(H):
        for r in range(1, R + 1):
            if f.ch(cx - r, row) in ".w" and f.ch(cx + r, row) in SOLID:
                door_side = -1
                for dz in range(-(door_width // 2), door_width // 2 + 1):
                    S.put(c - r, f.ty(row), c + dz, AIR)

    # ladders: every rope column, against the inner wall on the side away from the door
    ropes = [(x, row) for row in range(H) for x in range(W) if f.ch(x, row) == "R"]
    if ropes:
        col = Counter(x for x, _ in ropes).most_common(1)[0][0]
        rrows = sorted(row for x, row in ropes if x == col)
        sign = (1 if door_side < 0 else (-1 if col < cx else 1))
        inners = Counter(i for i in (inner(r) for r in rrows) if i)
        ref = inners.most_common(1)[0][0] if inners else 0
        face = "west" if sign > 0 else "east"
        for row in range(rrows[0], rrows[-1] + 1 if ref else rrows[0]):
            y = f.ty(row)
            lx = c + sign * ref
            for k in (0, 1):                                        # the hatch through a floor: two deep, three wide
                for dz in (-1, 0, 1):
                    xx = lx - sign * k
                    cur = S.blocks.get((xx, y, c + dz))
                    if cur is not None and cur != AIR and f.ch(cx + abs(xx - c), row) not in "BGHL":
                        S.put(xx, y, c + dz, AIR)
            S.put(lx, y, c, ladder(face))

    # torches on the wall, a chest on the floor
    for row in range(H):
        for x in range(W):
            if f.ch(x, row) == "T":
                i = inner(row)
                if not i:
                    i = Counter(v for v in (inner(rr) for rr in range(H)) if v).most_common(1)[0][0]
                if x > cx:
                    S.put(c + i, f.ty(row), c + 2, wall_torch("west"))
                elif x < cx:
                    S.put(c - i, f.ty(row), c + 2, wall_torch("east"))
                else:
                    S.put(c + 2, f.ty(row), c - i, wall_torch("south"))
    for k, (x, row, role) in enumerate(bp["chests"]):
        dx, dz = x - cx, 1 + (k % 2)
        y = f.ty(row + 1)
        for ddx, ddz in sorted(((a, b) for a in range(-6, 7) for b in range(-6, 7)), key=lambda t: abs(t[0]) + abs(t[1])):   # the nearest free cell
            px, pz = c + dx + ddx, c + dz + ddz
            here, below = S.blocks.get((px, y, pz)), S.blocks.get((px, y - 1, pz))
            if here == AIR and below is not None and below != AIR:
                S.put(px, y, pz, *chest(toward(dx + ddx, dz + ddz), loot(role) if loot else "minecraft:chests/simple_dungeon"))
                break
    return S, {"start_height": f.start_height, "ground_ty": f.ty(g), "size": S.size, "centre": (c, c), "frame": f}


# ---------- extrude ----------

def extrude(bp, pal, depth, *, pad=0, top=0, half=None, rules=(), room_wall=None, room_rows=None, open_x=(), clear=True,
            z_inset_rows=None, loot=None, chest_pos=None, torch_at=None, solid_floor_rows=None):
    """Pull the silhouette along z, `depth` blocks (odd) thick, centred on z = depth // 2.

    half(x, row)      the half thickness at that tile (default depth // 2): taper a hull or narrow a shaft
    z_inset_rows      (row0, row1): these rows (a stepped base) are narrower in z by the amount they are narrower in x
    rules             [{"rows": (r0, r1), "chars": "H", "x": (x0, x1) or None, "mode": ..., "key": palette key, "t": n, "gap": n, "pitch": n}]
                      first matching rule wins. modes: skip | as (palette `key`, full depth) | limit (blocks gap < |dz| <= t) |
                      centre (|dz| <= t) | sides (the outer t layers) | core (air |dz| <= t, `key` beyond: a shaft) |
                      colonnade (2 by 2 pillars at both z ends; the first and last group of the row also every `pitch` along z)
    room_wall         palette key: air tiles in `room_rows` get this block at |dz| = half (closed rooms) unless x lies in an `open_x` range
    torch_at          f(x, row, half) -> (dz, facing) or None: where a torch goes; default: on the room wall, alternating sides
    chest_pos         f(i, x, row, role) -> (dz, facing); default the middle, facing south
    A rope becomes a ladder on the north wall of a closed room, a torch a wall torch on a room wall.
    """
    f = Frame(bp, pad, top)
    W, H, g = f.W, f.H, f.g
    Hz = depth // 2
    S = Structure(W, f.height, 2 * Hz + 1)
    xlo, xhi = f.extent()
    rl = [dict(r) for r in rules]
    for r in rl:
        r.setdefault("mode", "as")
        r.setdefault("x", None)

    def first_x(row):
        return next((x for x in range(W) if f.ch(x, row) != " "), 0)

    def hz(x, row):
        v = half(x, row) if half else Hz
        if z_inset_rows and z_inset_rows[0] <= row <= z_inset_rows[1]:
            v = min(v, Hz - (first_x(row) - first_x(z_inset_rows[1] + 1)))
        return max(v, 0)

    def find(x, row, ch):
        for i, r in enumerate(rl):
            if r["rows"][0] <= row <= r["rows"][1] and ch in r["chars"] and (r["x"] is None or r["x"][0] <= x <= r["x"][1]):
                return i, r
        return None, None

    groups = {}

    def group_of(i, row):
        if (i, row) not in groups:
            xs = [x for x in range(W) if find(x, row, f.ch(x, row))[0] == i]
            gs = []
            for x in xs:
                if gs and gs[-1][1] == x - 1:
                    gs[-1][1] = x
                else:
                    gs.append([x, x])
            groups[(i, row)] = gs
        return groups[(i, row)]

    def put(x, y, dz, block):
        S.put(x, y, Hz + dz, block)

    for row in range(H):
        y = f.ty(row)
        for x in range(W):
            ch = f.ch(x, row)
            hh = hz(x, row)
            i, rule = find(x, row, ch)
            if rule:
                mode, key, t = rule["mode"], rule.get("key", ch), rule.get("t", 0)
                if mode == "skip":
                    continue
                for dz in range(-hh, hh + 1):
                    a = abs(dz)
                    if mode == "as":
                        put(x, y, dz, _blk(pal, key, x, y, Hz + dz, row))
                    elif mode == "limit":
                        if rule.get("gap", -1) < a <= t:
                            put(x, y, dz, _blk(pal, key, x, y, Hz + dz, row))
                    elif mode == "centre":
                        if a <= t:
                            put(x, y, dz, _blk(pal, key, x, y, Hz + dz, row))
                    elif mode == "sides":
                        if a > hh - t:
                            put(x, y, dz, _blk(pal, key, x, y, Hz + dz, row))
                    elif mode == "core":
                        put(x, y, dz, AIR if a <= t else _blk(pal, key, x, y, Hz + dz, row))
                    elif mode == "colonnade":
                        gs = group_of(i, row)
                        outer = bool(gs) and (gs[0][0] <= x <= gs[0][1] or gs[-1][0] <= x <= gs[-1][1])
                        zs = {hh, hh - 1, -hh, -hh + 1}
                        if outer:
                            p = rule.get("pitch", 6)
                            for zc in range(-hh + p, hh - p + 1, p):
                                zs |= {zc, zc + 1}
                        put(x, y, dz, _blk(pal, key, x, y, Hz + dz, row) if dz in zs else AIR)
                continue
            if ch == " ":
                if clear and row < g and xlo <= x <= xhi:
                    for dz in range(-Hz, Hz + 1):
                        put(x, y, dz, AIR)
            elif ch in AIRISH:
                walled = bool(room_wall) and room_rows and room_rows[0] <= row <= room_rows[1] and not any(a <= x <= b for a, b in open_x)
                for dz in range(-hh, hh + 1):
                    if walled and abs(dz) == hh:
                        put(x, y, dz, _blk(pal, room_wall, x, y, Hz + dz, row))
                    else:
                        put(x, y, dz, AIR)
            else:
                key = ch
                for dz in range(-hh, hh + 1):
                    put(x, y, dz, _blk(pal, key, x, y, Hz + dz, row))

    def walled_at(x, row):
        return bool(room_wall) and room_rows and room_rows[0] <= row <= room_rows[1] and not any(a <= x <= b for a, b in open_x)

    nt = 0
    for row in range(H):
        for x in range(W):
            ch = f.ch(x, row)
            if ch == "T":
                hh = hz(x, row)
                spot = torch_at(x, row, hh) if torch_at else None
                if spot is None and walled_at(x, row):
                    side = 1 if nt % 2 == 0 else -1
                    spot = (side * (hh - 1), "north" if side > 0 else "south")
                nt += 1
                if spot:
                    put(x, f.ty(row), spot[0], wall_torch(spot[1]))
            elif ch == "R" and walled_at(x, row):
                put(x, f.ty(row), -(hz(x, row) - 1), ladder("south"))
    if "K" in pal:                                                    # spikes: three wide across the room's middle
        for row in range(H):
            for x in range(W):
                if f.ch(x, row) == "K":
                    for dz in (-1, 0, 1):
                        put(x, f.ty(row), dz, _blk(pal, "K", x, f.ty(row), Hz + dz, row))
    for k, (x, row, role) in enumerate(bp["chests"]):
        dz, face = chest_pos(k, x, row, role) if chest_pos else (0, "south")
        S.put(x, f.ty(row + 1), Hz + dz, *chest(face, loot(role) if loot else "minecraft:chests/simple_dungeon"))
    return S, {"start_height": f.start_height, "ground_ty": f.ty(g), "size": S.size, "frame": f, "Hz": Hz}


def shaft_up(S, x0, z0, x1, z1, y_air, y_ground, wall, collar=2, y_floor=None, pier=None, row_of=lambda y: 0):
    """A ladder shaft from a room up to the surface: air in x0..x1, z0..z1 from y_air to y_ground, ringed by `wall` from y_air up
    to y_ground + collar (the collar is the masonry standing above ground), a ladder on the x0 side from y_floor, and a backing pier (block
    function or state) under y_air so the ladder has something to hang on. `wall` is a palette-style function f(x, y, z, row) or a state."""
    blk = (lambda x, y, z: wall(x, y, z, row_of(y))) if callable(wall) else (lambda x, y, z: wall)
    for y in range(y_air, y_ground + collar + 1):
        for z in range(z0 - 1, z1 + 2):
            for x in range(x0 - 1, x1 + 2):
                edge = x in (x0 - 1, x1 + 1) or z in (z0 - 1, z1 + 1)
                if edge:
                    S.put(x, y, z, blk(x, y, z))
                else:
                    S.put(x, y, z, AIR if y <= y_ground else AIR)
    if y_floor is not None:
        for y in range(y_floor, y_ground + 1):
            for z in range(z0, z1 + 1):
                if y < y_air:
                    S.put(x0 - 1, y, z, pier(x0 - 1, y, z, row_of(y)) if callable(pier) else (pier or blk(x0 - 1, y, z)))
                S.put(x0, y, z, ladder("east"))


# ---------- plan ----------

def plan(bp, pal, *, wall_h=4, shaft=None, shaft_len=8, loot=None, collar=2):
    """Read the rows as a floor plan from above (column x, row z) and raise it: `L`, `H`, `B`, `G` tiles are walls `wall_h` tall, '.' and
    'p' openings are floor, a chest `C` a chest, `T` a hanging lantern, `K` a stalagmite trap. A floor and a ceiling close the whole plan.
    shaft = (x0, z0, x1, z1): a ladder shaft from the ceiling up `shaft_len` layers to the surface, ringed by wall, with a short `collar`
    of masonry standing above the ground. Palette keys: floor, ceiling, wall (and the tile chars), lantern, spike.
    """
    W, D = bp["width"], bp["height"]
    top = wall_h + 2 + (shaft_len if shaft else 0)
    S = Structure(W, top + (collar if shaft else 0), D)
    ceil_y = wall_h + 1
    ground_ty = top - 1
    for z in range(D):
        for x in range(W):
            ch = bp["rows"][z][x] if x < len(bp["rows"][z]) else " "
            S.put(x, 0, z, _blk(pal, "floor", x, 0, z, z))
            S.put(x, ceil_y, z, _blk(pal, "ceiling", x, ceil_y, z, z))
            for y in range(1, wall_h + 1):
                if ch in SOLID:
                    S.put(x, y, z, _blk(pal, ch, x, y, z, z))
                else:
                    S.put(x, y, z, AIR)
            if ch == "K":
                S.put(x, 1, z, _blk(pal, "spike", x, 1, z, z))
            elif ch == "T":
                S.put(x, wall_h, z, _blk(pal, "lantern", x, wall_h, z, z))
    for k, (x, z, role) in enumerate(bp["chests"]):
        S.put(x, 1, z, *chest("south", loot(role) if loot else "minecraft:chests/simple_dungeon"))
    if shaft:
        x0, z0, x1, z1 = shaft
        for y in range(ceil_y, top + (collar or 0)):
            for z in range(z0 - 1, z1 + 2):
                for x in range(x0 - 1, x1 + 2):
                    edge = x in (x0 - 1, x1 + 1) or z in (z0 - 1, z1 + 1)
                    if y > ground_ty and not edge:
                        S.put(x, y, z, AIR)
                        continue
                    S.put(x, y, z, _blk(pal, "wall", x, y, z, z) if edge else AIR)
        for y in range(1, ground_ty + 1):                           # the ladder starts on the cell floor, on a backing pier below the ceiling
            for z in range(z0, z1 + 1):
                if y < ceil_y:
                    S.put(x0 - 1, y, z, _blk(pal, "wall", x0 - 1, y, z, z))
                S.put(x0, y, z, ladder("east"))
    return S, {"start_height": -(ground_ty + 1), "ground_ty": ground_ty, "size": S.size}
