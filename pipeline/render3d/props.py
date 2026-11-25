"""Prop library for reconstruction sets (docs/18).

Each prop is built from simple solids at true scale (metres), so sets stay light enough to render on the runner
but still read as real objects. A prop is reused as an element; a set (building, layout, routes) never is (G13c).

make(p, z, coll, mat) builds prop dict p on a floor at height z and returns its parent empty.
Common keys: type, at [x, y], rot (degrees about z), scale (1.0), color (palette name), id, state.
Types: painting, frame (empty frame), desk, chair, cabinet, chest, showcase, flagcase, pipe, workbench, console,
monitor, camera (CCTV), sensor, stairs, column, door, car, hatchback, van, tree, bench, fountain, bucket, sign,
crate, rack, tape (cassette deck); offshore: pontoon, legcol, brace, deckbox, derrick, helideck,
lifeboat, crane, riser, bop, wellbore, engine, separator, railing, bunk, table. Unknown types build a labelled marker box, so a set never fails on a typo.
"""
import math
import bpy

_counter = [0]


def _uid(t):
    _counter[0] += 1
    return f"{t}-{_counter[0]}"


def _link(o, coll, parent):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    coll.objects.link(o)
    o.parent = parent
    return o


def _box(coll, parent, m, loc, size, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.scale = size
    o.rotation_euler = rot
    o.data.materials.append(m)
    return _link(o, coll, parent)


def _cyl(coll, parent, m, loc, r, depth, rot=(0, 0, 0), verts=24):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, vertices=verts)
    o = bpy.context.active_object
    o.rotation_euler = rot
    o.data.materials.append(m)
    return _link(o, coll, parent)


def _sphere(coll, parent, m, loc, r):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=16, ring_count=8)
    o = bpy.context.active_object
    o.data.materials.append(m)
    return _link(o, coll, parent)


def _legs(coll, par, m, w, d, h, r=0.025):
    for sx in (-1, 1):
        for sy in (-1, 1):
            _box(coll, par, m, (sx * (w / 2 - r * 2), sy * (d / 2 - r * 2), h / 2), (r * 2, r * 2, h))


# ---------------- builders: each takes (p, coll, par, mat) in local space, origin at floor centre ----------------
def painting(p, coll, par, mat):
    """Framed canvas on a wall (or on an easel/chair when p['lean']). p: w, h, y0 (bottom height), cut (canvas gone)."""
    w, h, y0 = p.get("w", 1.0), p.get("h", 1.2), p.get("y0", 1.1)
    gold = mat("gilt", (0.55, 0.38, 0.12), 0.35, 0.0, 1.0, 0.8)
    fw = p.get("frame", 0.09)
    zc = y0 + h / 2
    for dx, dz, sx, sz in ((0, h / 2 + fw / 2, w + 2 * fw, fw), (0, -h / 2 - fw / 2, w + 2 * fw, fw),
                           (w / 2 + fw / 2, 0, fw, h), (-w / 2 - fw / 2, 0, fw, h)):
        _box(coll, par, gold, (dx, 0, zc + dz), (sx, 0.06, sz))
    if p.get("cut"):  # canvas cut from the stretcher: dark void with torn edge strips
        _box(coll, par, mat("void", (0.01, 0.01, 0.012), 0.9), (0, 0.01, zc), (w, 0.02, h))
        torn = mat("torn", (0.5, 0.42, 0.3), 0.8)
        _box(coll, par, torn, (0, 0.0, zc + h / 2 - 0.02), (w * 0.96, 0.025, 0.035))
        _box(coll, par, torn, (-w / 2 + 0.02, 0.0, zc), (0.035, 0.025, h * 0.9))
    else:
        tone = p.get("tone", (0.25, 0.17, 0.08))
        _box(coll, par, mat(f"canvas-{tuple(tone)}", tone, 0.7, p.get("glow", 0.15)), (0, 0.0, zc), (w, 0.03, h))
    if p.get("lean"):
        par.rotation_euler[0] = math.radians(-12)


def frame(p, coll, par, mat):
    p = dict(p, cut=True)
    painting(p, coll, par, mat)


def desk(p, coll, par, mat):
    w, d, h = p.get("w", 1.5), p.get("d", 0.75), 0.76
    wood = mat("desk-wood", (0.12, 0.06, 0.03), 0.5)
    _box(coll, par, wood, (0, 0, h - 0.02), (w, d, 0.04))
    for sx in (-1, 1):  # pedestals with drawer lines
        _box(coll, par, wood, (sx * (w / 2 - 0.22), 0, (h - 0.04) / 2), (0.42, d - 0.04, h - 0.04))
        for k in range(3):
            _box(coll, par, mat("drawer-line", (0.04, 0.02, 0.01), 0.6), (sx * (w / 2 - 0.22), -d / 2 + 0.005, 0.15 + k * 0.22), (0.38, 0.01, 0.012))
    _box(coll, par, mat("blotter", (0.05, 0.1, 0.06), 0.8), (0, 0, h + 0.003), (w * 0.5, d * 0.5, 0.006))
    if p.get("lamp", True):
        brass = mat("brass", (0.6, 0.45, 0.15), 0.3, 0.0, 1.0, 0.9)
        _cyl(coll, par, brass, (w * 0.35, d * 0.2, h + 0.2), 0.012, 0.4)
        _cyl(coll, par, mat("lampshade", (0.1, 0.35, 0.15), 0.4, 1.5), (w * 0.35, d * 0.1, h + 0.42), 0.09, 0.08, (math.radians(80), 0, 0))


def chair(p, coll, par, mat):
    m = mat("chair", p.get("color", (0.08, 0.04, 0.02)), 0.6)
    _legs(coll, par, m, 0.46, 0.46, 0.45)
    _box(coll, par, m, (0, 0, 0.46), (0.46, 0.46, 0.04))
    _box(coll, par, m, (0, 0.21, 0.72), (0.46, 0.04, 0.5))


def cabinet(p, coll, par, mat):
    """Standing cabinet with glazed doors, or flat drawers (p['drawers'])."""
    w, d, h = p.get("w", 1.0), p.get("d", 0.45), p.get("h", 1.9)
    wood = mat("cab-wood", p.get("color", (0.1, 0.05, 0.025)), 0.45)
    _box(coll, par, wood, (0, 0, h / 2), (w, d, h))
    if p.get("drawers"):
        for k in range(p["drawers"]):
            z = 0.12 + k * (h - 0.2) / p["drawers"]
            _box(coll, par, mat("knob", (0.6, 0.45, 0.15), 0.3, 0.0, 1.0, 0.9), (0, -d / 2 - 0.01, z + 0.08), (0.08, 0.02, 0.02))
    else:
        _box(coll, par, mat("cab-glass", (0.35, 0.5, 0.65), 0.05, 0.05, 0.25), (0, -d / 2 - 0.005, h * 0.6), (w * 0.86, 0.01, h * 0.62))
    if p.get("open"):  # a door swung open
        _box(coll, par, mat("cab-glass", (0.35, 0.5, 0.65), 0.05, 0.05, 0.25), (-w / 2 - w * 0.2, -d / 2 - w * 0.35, h * 0.6), (0.02, w * 0.43, h * 0.62), (0, 0, math.radians(-50)))


def chest(p, coll, par, mat):
    w, d, h = p.get("w", 1.4), p.get("d", 0.6), p.get("h", 0.8)
    m = mat("chest", (0.09, 0.045, 0.02), 0.5)
    _box(coll, par, m, (0, 0, h / 2), (w, d, h))
    band = mat("iron", (0.05, 0.05, 0.05), 0.4, 0.0, 1.0, 0.8)
    for sx in (-0.35, 0.35):
        _box(coll, par, band, (sx * w, 0, h / 2), (0.05, d + 0.01, h + 0.01))


def showcase(p, coll, par, mat):
    """Glass vitrine on a base (objects, letters, drawings)."""
    w, d = p.get("w", 1.2), p.get("d", 0.7)
    base = mat("case-base", (0.08, 0.05, 0.03), 0.5)
    _box(coll, par, base, (0, 0, 0.45), (w, d, 0.9))
    _box(coll, par, mat("case-glass", (0.45, 0.6, 0.75), 0.03, 0.08, 0.18), (0, 0, 1.1), (w, d, 0.4))
    _box(coll, par, mat("case-velvet", (0.25, 0.03, 0.04), 0.9), (0, 0, 0.905), (w * 0.95, d * 0.95, 0.01))


def flagcase(p, coll, par, mat):
    """Framed silk flag on a wall with its finial; p['gone'] leaves only screws and a pale square."""
    w, h, y0 = p.get("w", 0.9), p.get("h", 0.7), p.get("y0", 1.2)
    if p.get("gone"):
        _box(coll, par, mat("ghost", (0.65, 0.62, 0.55), 0.8, 0.2), (0, 0.0, y0 + h / 2), (w, 0.01, h))
    else:
        _box(coll, par, mat("flagframe", (0.06, 0.04, 0.02), 0.4), (0, 0, y0 + h / 2), (w, 0.05, h))
        _box(coll, par, mat("flag-silk", (0.55, 0.12, 0.1), 0.7, 0.1), (0, -0.01, y0 + h / 2), (w * 0.85, 0.02, h * 0.8))
    gold = mat("gilt", (0.55, 0.38, 0.12), 0.35, 0.0, 1.0, 0.8)
    _cyl(coll, par, gold, (0, 0, y0 + h + 0.05), 0.012, 0.1)
    _sphere(coll, par, gold, (0, 0, y0 + h + 0.14), 0.05)


def pipe(p, coll, par, mat):
    L = p.get("len", 4.0)
    _cyl(coll, par, mat("pipe", (0.3, 0.3, 0.32), 0.4, 0.0, 1.0, 0.9), (0, 0, p.get("z", 1.0)), 0.06, L, (0, math.radians(90), 0), 16)


def workbench(p, coll, par, mat):
    w, d, h = p.get("w", 2.0), p.get("d", 0.7), 0.9
    m = mat("bench-wood", (0.2, 0.12, 0.06), 0.8)
    _box(coll, par, m, (0, 0, h - 0.04), (w, d, 0.08))
    _legs(coll, par, mat("bench-steel", (0.2, 0.2, 0.22), 0.5, 0.0, 1.0, 0.7), w, d, h - 0.08, 0.03)
    _box(coll, par, m, (0, 0, 0.2), (w * 0.95, d * 0.9, 0.03))
    _box(coll, par, mat("vise", (0.08, 0.15, 0.3), 0.4, 0.0, 1.0, 0.6), (w / 2 - 0.2, -d / 2 + 0.1, h + 0.08), (0.18, 0.15, 0.16))


def console(p, coll, par, mat):
    """Security desk: counter with monitors, alarm panel and printer."""
    w = p.get("w", 2.2)
    _box(coll, par, mat("console", (0.12, 0.12, 0.13), 0.5), (0, 0, 0.5), (w, 0.8, 1.0))
    for k in range(p.get("screens", 4)):
        x = -w / 2 + 0.35 + k * (w - 0.7) / max(1, p.get("screens", 4) - 1)
        monitor({"glow": p.get("glow", 1.0)}, coll, _sub(coll, par, (x, 0.1, 1.0)), mat)
    panel = mat("alarm-panel", (0.85, 0.08, 0.06), 0.3, 2.5 if p.get("alarm") else 0.6)
    _box(coll, par, panel, (w / 2 - 0.15, 0.3, 1.25), (0.25, 0.05, 0.3))


def _sub(coll, par, loc):
    e = bpy.data.objects.new(_uid("sub"), None)
    coll.objects.link(e)
    e.parent = par
    e.location = loc
    return e


def monitor(p, coll, par, mat):
    _box(coll, par, mat("crt", (0.1, 0.1, 0.1), 0.6), (0, 0, 0.18), (0.4, 0.38, 0.34))
    _box(coll, par, mat("crt-glow", (0.35, 0.6, 0.55), 0.2, 1.5 * p.get("glow", 1.0)), (0, -0.195, 0.19), (0.32, 0.01, 0.25))


def tape(p, coll, par, mat):
    _box(coll, par, mat("vcr", (0.06, 0.06, 0.07), 0.5), (0, 0, 0.05), (0.43, 0.3, 0.1))
    _box(coll, par, mat("vcr-led", (0.1, 1.0, 0.2), 0.2, 4.0), (0.15, -0.151, 0.07), (0.03, 0.005, 0.01))


def camera(p, coll, par, mat):
    """Wall CCTV camera; red tally light glows when p['live']."""
    z = p.get("z", 3.2)
    _box(coll, par, mat("cctv", (0.75, 0.75, 0.72), 0.4), (0, -0.15, z), (0.12, 0.32, 0.12), (math.radians(-20), 0, 0))
    _box(coll, par, mat("cctv-arm", (0.2, 0.2, 0.2), 0.5), (0, 0, z + 0.05), (0.04, 0.12, 0.04))
    _sphere(coll, par, mat("tally", (1.0, 0.05, 0.03), 0.2, 6.0 if p.get("live", True) else 0.2), (0.05, -0.3, z + 0.06), 0.015)


def sensor(p, coll, par, mat):
    """Passive infrared motion detector high on a wall; p['tripped'] glows red, p['smashed'] tilts it."""
    z = p.get("z", 2.8)
    o = _box(coll, par, mat("pir", (0.9, 0.9, 0.86), 0.5), (0, -0.05, z), (0.1, 0.08, 0.14))
    _sphere(coll, par, mat("pir-led", (1.0, 0.05, 0.03) if p.get("tripped") else (0.1, 0.9, 0.2), 0.2, 5.0), (0, -0.1, z - 0.04), 0.012)
    if p.get("smashed"):
        o.rotation_euler = (math.radians(35), math.radians(20), 0)
        o.location.z -= 0.15


def stairs(p, coll, par, mat):
    """Straight flight rising along +y. p: w, run (horizontal length), rise (height), steps."""
    w, run, rise = p.get("w", 1.4), p.get("run", 4.5), p.get("rise", 4.5)
    n = p.get("steps", max(8, int(rise / 0.18)))
    m = mat("stair", (0.4, 0.38, 0.35), 0.5)
    for k in range(n):
        hk = rise * (k + 1) / n  # solid step block from the floor up to this tread
        _box(coll, par, m, (0, -run / 2 + run * (k + 0.5) / n, hk / 2), (w, run / n, hk))
    rail = mat("rail", (0.2, 0.18, 0.15), 0.4, 0.0, 1.0, 0.8)
    L = math.hypot(run, rise)
    for sx in (-1, 1):
        _cyl(coll, par, rail, (sx * w / 2, 0, rise / 2 + 0.9), 0.025, L, (-math.atan2(run, rise), 0, 0))


def column(p, coll, par, mat):
    h = p.get("h", 4.0)
    m = mat("stone", (0.5, 0.47, 0.42), 0.6)
    _cyl(coll, par, m, (0, 0, h / 2), p.get("r", 0.18), h)
    _box(coll, par, m, (0, 0, h - 0.08), (0.5, 0.5, 0.16))
    _box(coll, par, m, (0, 0, 0.08), (0.45, 0.45, 0.16))


def door(p, coll, par, mat):
    """A door leaf; p['open'] in degrees swings it. p['glow'] lights the frame (an entry point)."""
    w, h = p.get("w", 1.0), p.get("h", 2.3)
    hinge = _sub(coll, par, (-w / 2, 0, 0))
    hinge.rotation_euler[2] = math.radians(p.get("open", 0))
    _box(coll, hinge, mat("door", p.get("color", (0.15, 0.08, 0.04)), 0.5), (w / 2, 0, h / 2), (w, 0.06, h))
    if p.get("glow"):
        g = mat("door-glow", "amber", 0.3, 4.0)
        for dx, sz in ((-w / 2, h), (w / 2, h)):
            _box(coll, par, g, (dx, 0, h / 2), (0.04, 0.1, sz))
        _box(coll, par, g, (0, 0, h), (w, 0.1, 0.04))


def _car(p, coll, par, mat, length, width, cab_len, cab_off, height, color):
    body = mat(f"car-{color}", color, 0.25, 0.0, 1.0, 0.6)
    _box(coll, par, body, (0, 0, 0.55), (length, width, 0.55))
    _box(coll, par, body, (cab_off, 0, 1.05), (cab_len, width * 0.9, height))
    glass = mat("car-glass", (0.05, 0.07, 0.09), 0.05, 0.0, 1.0, 0.2)
    _box(coll, par, glass, (cab_off, 0, 1.07), (cab_len * 1.01, width * 0.92, height * 0.7))
    tyre = mat("tyre", (0.02, 0.02, 0.02), 0.9)
    for sx in (-1, 1):
        for sy in (-1, 1):
            _cyl(coll, par, tyre, (sx * length * 0.33, sy * width / 2, 0.32), 0.32, 0.22, (math.radians(90), 0, 0))
    head = mat("headlight", (1.0, 0.95, 0.8), 0.2, 6.0 if p.get("lights") else 0.1)
    tail = mat("taillight", (1.0, 0.03, 0.02), 0.2, 4.0 if p.get("lights") else 0.2)
    for sy in (-1, 1):
        _box(coll, par, head, (length / 2, sy * width * 0.35, 0.62), (0.03, 0.22, 0.1))
        _box(coll, par, tail, (-length / 2, sy * width * 0.38, 0.68), (0.03, 0.16, 0.08))


def car(p, coll, par, mat):
    _car(p, coll, par, mat, 4.6, 1.8, 2.3, -0.1, 0.5, p.get("color", (0.12, 0.12, 0.14)))


def hatchback(p, coll, par, mat):
    _car(p, coll, par, mat, 4.0, 1.7, 2.4, -0.55, 0.55, p.get("color", (0.18, 0.05, 0.05)))


def van(p, coll, par, mat):
    _car(p, coll, par, mat, 5.2, 2.0, 3.8, -0.6, 1.1, p.get("color", (0.6, 0.6, 0.62)))


def tree(p, coll, par, mat):
    h = p.get("h", 7.0)
    _cyl(coll, par, mat("bark", (0.06, 0.04, 0.03), 0.9), (0, 0, h * 0.3), 0.18, h * 0.6, (0, 0, 0), 10)
    _sphere(coll, par, mat("leaves", (0.02, 0.06, 0.03), 0.9), (0, 0, h * 0.72), h * 0.28)


def bench(p, coll, par, mat):
    m = mat("bench", (0.15, 0.1, 0.06), 0.7)
    _box(coll, par, m, (0, 0, 0.45), (1.6, 0.45, 0.05))
    _box(coll, par, m, (0, 0.2, 0.7), (1.6, 0.05, 0.4))
    _legs(coll, par, mat("iron", (0.05, 0.05, 0.05), 0.4, 0.0, 1.0, 0.8), 1.5, 0.4, 0.43)


def fountain(p, coll, par, mat):
    r = p.get("r", 1.5)
    st = mat("stone", (0.5, 0.47, 0.42), 0.6)
    _cyl(coll, par, st, (0, 0, 0.25), r, 0.5, (0, 0, 0), 40)
    _cyl(coll, par, mat("water", (0.05, 0.12, 0.18), 0.02, 0.1), (0, 0, 0.47), r * 0.92, 0.04, (0, 0, 0), 40)
    _cyl(coll, par, st, (0, 0, 0.9), 0.15, 1.0)


def bucket(p, coll, par, mat):
    _cyl(coll, par, mat("fire-bucket", (0.75, 0.05, 0.04), 0.4), (0, 0, 0.17), 0.15, 0.34)
    _cyl(coll, par, mat("sand", (0.6, 0.5, 0.32), 0.9), (0, 0, 0.33), 0.14, 0.02)


def sign(p, coll, par, mat):
    _box(coll, par, mat("sign", p.get("color", (0.85, 0.85, 0.8)), 0.4, p.get("glow", 0.3)), (0, 0, p.get("z", 2.2)), (p.get("w", 1.2), 0.05, p.get("h", 0.4)))


def crate(p, coll, par, mat):
    s = p.get("s", 0.6)
    _box(coll, par, mat("crate", (0.35, 0.24, 0.12), 0.8), (0, 0, s / 2), (s, s, s))


def rack(p, coll, par, mat):
    w, h = p.get("w", 1.8), p.get("h", 2.0)
    steel = mat("rack", (0.3, 0.32, 0.35), 0.4, 0.0, 1.0, 0.7)
    _legs(coll, par, steel, w, 0.5, h, 0.02)
    for k in range(4):
        _box(coll, par, steel, (0, 0, 0.1 + k * (h - 0.2) / 3), (w, 0.5, 0.02))


def marker(p, coll, par, mat):
    _box(coll, par, mat("marker", "amber", 0.3, 2.0), (0, 0, 0.3), (0.4, 0.4, 0.6))


# ---------------- offshore rig elements (002 Deepwater Horizon; reusable for any platform or ship story) ----------------
def _steel(mat, tone=(0.32, 0.34, 0.36)):
    return mat("steel", tone, 0.45, 0.0, 1.0, 0.75)


def _paint(mat, name, rgb):
    return mat(name, rgb, 0.55)


def pontoon(p, coll, par, mat):
    """Submerged hull running along +x. p: len, w, h (z is its bottom). Rounded ends."""
    L, w, h = p.get("len", 112.0), p.get("w", 16.0), p.get("h", 8.0)
    m = _paint(mat, "hull", p.get("color", (0.45, 0.12, 0.06)))
    _box(coll, par, m, (0, 0, h / 2), (L - w, w, h))
    for sx in (-1, 1):
        _cyl(coll, par, m, (sx * (L - w) / 2, 0, h / 2), w / 2, h, verts=32)


def legcol(p, coll, par, mat):
    """Buoyancy column joining pontoon and deck box. p: w (square, chamfered), h. Painted waterline band."""
    w, h = p.get("w", 12.0), p.get("h", 30.0)
    m = _paint(mat, "column", p.get("color", (0.62, 0.6, 0.55)))
    band = _paint(mat, "waterline", (0.45, 0.12, 0.06))
    _box(coll, par, m, (0, 0, h / 2), (w, w, h), (0, 0, 0))
    _box(coll, par, m, (0, 0, h / 2), (w * 0.82, w * 0.82, h), (0, 0, math.radians(45)))
    if p.get("waterline") is not None:
        _box(coll, par, band, (0, 0, p["waterline"]), (w * 1.01, w * 1.01, 3.0))


def brace(p, coll, par, mat):
    """Tubular cross-brace from a=[x,y,z] to b (relative to the prop's at and floor). r radius."""
    a, b = p["a"], p["b"]
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    rot = (0, math.acos(dz / L), math.atan2(dy, dx))
    _cyl(coll, par, _steel(mat), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2), p.get("r", 0.9), L, rot, 16)


def deckbox(p, coll, par, mat):
    """Main deck structure (box girder deck). p: len, w, h. Top face at h."""
    L, w, h = p.get("len", 112.0), p.get("w", 78.0), p.get("h", 8.0)
    _box(coll, par, _paint(mat, "deckbox", (0.55, 0.55, 0.52)), (0, 0, h / 2), (L, w, h))
    _box(coll, par, _paint(mat, "deckplate", (0.2, 0.21, 0.22)), (0, 0, h + 0.02), (L - 0.4, w - 0.4, 0.04))


def derrick(p, coll, par, mat):
    """Lattice derrick tower on the drill floor. p: base (square side), top, h. Crown block and lights."""
    base, top, h = p.get("base", 12.0), p.get("top", 4.0), p.get("h", 74.0)
    m = _steel(mat, (0.75, 0.72, 0.62))
    n = int(h // 6)
    for sx in (-1, 1):
        for sy in (-1, 1):  # four corner legs leaning in
            a = (sx * base / 2, sy * base / 2, 0)
            b = (sx * top / 2, sy * top / 2, h)
            brace({"a": a, "b": b, "r": 0.35}, coll, par, mat)
    for k in range(1, n + 1):
        z = h * k / (n + 1)
        half = (base + (top - base) * k / (n + 1)) / 2
        for ang in range(4):  # horizontal ring + one diagonal per face
            c, s_ = math.cos(ang * math.pi / 2), math.sin(ang * math.pi / 2)
            _box(coll, par, m, (c * half, s_ * half, z), (0.25 if c else half * 2, half * 2 if c else 0.25, 0.25))
            if k < n:
                z2 = h * (k + 1) / (n + 1)
                half2 = (base + (top - base) * (k + 1) / (n + 1)) / 2
                if c:
                    brace({"a": (c * half, -half, z), "b": (c * half2, half2, z2), "r": 0.12}, coll, par, mat)
                else:
                    brace({"a": (-half, s_ * half, z), "b": (half2, s_ * half2, z2), "r": 0.12}, coll, par, mat)
    _box(coll, par, m, (0, 0, h + 1.5), (top + 1, top + 1, 3.0))
    lamp = mat("derricklamp", (1.0, 0.85, 0.6), 0.3, p.get("glow", 6.0))
    for k in range(3):
        _sphere(coll, par, lamp, (base / 2 - 1, base / 2 - 1, 15 + k * 18), 0.35)


def helideck(p, coll, par, mat):
    """Octagonal helicopter deck on a frame. p: r (radius), z (height above its floor)."""
    r, z = p.get("r", 13.0), p.get("z", 6.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=r, depth=0.4, location=(0, 0, z))
    o = bpy.context.active_object
    o.data.materials.append(mat("helipad", (0.12, 0.3, 0.14), 0.7))
    _link(o, coll, par)
    _cyl(coll, par, mat("helimark", (0.9, 0.85, 0.2), 0.5, 0.4), (0, 0, z + 0.22), r * 0.55, 0.04)
    _cyl(coll, par, mat("helipad", (0.12, 0.3, 0.14), 0.7), (0, 0, z + 0.24), r * 0.5, 0.05)
    for k in range(8):
        a = k * math.pi / 4
        brace({"a": (math.cos(a) * r * 0.8, math.sin(a) * r * 0.8, 0), "b": (math.cos(a) * r * 0.9, math.sin(a) * r * 0.9, z), "r": 0.2}, coll, par, mat)


def lifeboat(p, coll, par, mat):
    """Enclosed orange lifeboat in its davit. p: len. Faces +x. 'lowered' metres below its davit (animate via lift)."""
    L = p.get("len", 8.5)
    orange = mat("lifeboat", (0.95, 0.35, 0.03), 0.5)
    o = _cyl(coll, par, orange, (0, 0, 1.4), 1.4, L, (0, math.pi / 2, 0), 24)
    o.scale = (1.0, 1.0, 1.0)
    for sx in (-1, 1):
        _sphere(coll, par, orange, (sx * L / 2, 0, 1.4), 1.4)
    _box(coll, par, mat("hullwhite", (0.85, 0.85, 0.82), 0.5), (0, 0, 0.5), (L, 2.6, 1.0))
    st = _steel(mat)
    for sx in (-1, 1):  # davit arms
        _box(coll, par, st, (sx * L * 0.35, -1.6, 3.4), (0.4, 0.4, 3.2))


def crane(p, coll, par, mat):
    """Pedestal crane. p: h (pedestal), boom (length), angle (degrees up), rot points the boom."""
    h, boom, ang = p.get("h", 14.0), p.get("boom", 40.0), math.radians(p.get("angle", 30))
    yel = mat("craneyellow", (0.85, 0.62, 0.05), 0.5)
    _cyl(coll, par, yel, (0, 0, h / 2), 1.6, h)
    _box(coll, par, yel, (0, 0, h + 1.5), (5.0, 4.0, 3.0))
    brace({"a": (1.5, 0, h + 1), "b": (1.5 + math.cos(ang) * boom, 0, h + 1 + math.sin(ang) * boom), "r": 0.6}, coll, par, mat)


def riser(p, coll, par, mat):
    """Vertical pipe from z0 up to z1 (relative to its floor). r radius. Optional 'broken' end."""
    z0, z1 = p.get("z0", -100.0), p.get("z1", 0.0)
    _cyl(coll, par, _steel(mat, (0.55, 0.52, 0.45)), (0, 0, (z0 + z1) / 2), p.get("r", 0.27), z1 - z0, verts=16)
    for k in range(int((z1 - z0) // 25)):  # buoyancy modules
        _cyl(coll, par, mat("buoy", (0.85, 0.8, 0.7), 0.6), (0, 0, z0 + 12 + k * 25), p.get("r", 0.27) * 2.6, 9.0, verts=16)


def bop(p, coll, par, mat):
    """Blowout preventer stack on the sea floor (about 15 m tall): frame, ram blocks, yellow control pods."""
    h = p.get("h", 15.0)
    st = _steel(mat, (0.35, 0.36, 0.38))
    for sx in (-1, 1):
        for sy in (-1, 1):
            _box(coll, par, st, (sx * 2.6, sy * 2.6, h / 2), (0.35, 0.35, h))
    _cyl(coll, par, st, (0, 0, h / 2), 1.0, h, verts=24)
    for k, z in enumerate((2.5, 4.5, 6.5, 8.5)):
        rid = f"ram{k}"
        _box(coll, par, mat(rid, (0.25, 0.27, 0.3) if not p.get("rams_hot") else (0.9, 0.3, 0.05), 0.45, 0, 1.0, 0.6), (0, 0, z), (5.2, 1.6, 1.3))
    for sx in (-1, 1):
        _box(coll, par, mat("pod", (0.95, 0.75, 0.05), 0.5), (sx * 3.2, 0, h * 0.75), (1.0, 1.8, 2.6))


def wellbore(p, coll, par, mat):
    """Cross-section of the well below the sea floor: casing rings to depth, cement band at the bottom. z0 = bottom."""
    z0 = p.get("z0", -120.0)
    _cyl(coll, par, mat("casing", (0.6, 0.6, 0.62), 0.3, 0.6, 0.5), (0, 0, z0 / 2), 0.35, -z0, verts=16)
    _cyl(coll, par, mat("cement", (0.75, 0.72, 0.62), 0.8, 0.2), (0, 0, z0 + 4), 0.6, 8.0, verts=16)
    _cyl(coll, par, mat("reservoir", (0.18, 0.12, 0.05), 0.9, 0.3, 0.6), (0, 0, z0 - 3), 12.0, 6.0, verts=32)


def engine(p, coll, par, mat):
    """Large marine diesel generator set (about 12 m long). Faces +x."""
    st = _steel(mat, (0.3, 0.42, 0.45))
    _box(coll, par, st, (0, 0, 1.6), (9.0, 2.4, 3.2))
    _box(coll, par, _steel(mat, (0.5, 0.5, 0.5)), (6.0, 0, 1.4), (3.0, 2.6, 2.8))
    for k in range(9):
        _cyl(coll, par, st, (-4 + k, 0, 3.4), 0.25, 0.5, verts=12)
    _cyl(coll, par, _steel(mat, (0.2, 0.2, 0.2)), (-4.0, 0, 5.5), 0.45, 4.0, verts=16)


def separator(p, coll, par, mat):
    """Mud-gas separator: tall vertical vessel with a vent line up the derrick side."""
    h = p.get("h", 6.0)
    _cyl(coll, par, _steel(mat, (0.55, 0.5, 0.4)), (0, 0, h / 2), 0.9, h)
    _cyl(coll, par, _steel(mat), (0, 0, h + 8), 0.15, 16.0, verts=12)


def railing(p, coll, par, mat):
    """Deck edge rail along +x. p: len."""
    L = p.get("len", 10.0)
    m = mat("rail-yellow", (0.85, 0.65, 0.05), 0.5)
    for z in (0.55, 1.05):
        _box(coll, par, m, (0, 0, z), (L, 0.05, 0.05))
    for k in range(int(L // 2) + 1):
        _box(coll, par, m, (-L / 2 + k * 2, 0, 0.55), (0.05, 0.05, 1.1))


def bunk(p, coll, par, mat):
    """Cabin bunk bed (two berths)."""
    w = mat("bunkframe", (0.4, 0.42, 0.45), 0.5)
    for z in (0.45, 1.45):
        _box(coll, par, w, (0, 0, z), (2.0, 0.9, 0.15))
        _box(coll, par, mat("blanket", (0.2, 0.3, 0.45), 0.9), (0, 0, z + 0.12), (1.9, 0.85, 0.1))
    _legs(coll, par, w, 2.0, 0.9, 1.9)


def table(p, coll, par, mat):
    """Mess or cinema table. p: w, d."""
    w, d = p.get("w", 2.4), p.get("d", 0.9)
    m = mat("tabletop", (0.5, 0.45, 0.38), 0.5)
    _box(coll, par, m, (0, 0, 0.74), (w, d, 0.05))
    _legs(coll, par, m, w, d, 0.72)


BUILDERS = {k: v for k, v in globals().items() if callable(v) and not k.startswith("_") and k not in ("make",)}


def make(p, z, coll, mat):
    """Build prop p on a floor at height z. Returns the parent empty (animate it for moving props)."""
    t = p.get("type", "marker")
    par = bpy.data.objects.new(p.get("id") or _uid(t), None)
    coll.objects.link(par)
    BUILDERS.get(t, marker)(p, coll, par, mat)
    par.location = (p["at"][0], p["at"][1], z + p.get("lift", 0.0))
    par.rotation_euler[2] += math.radians(p.get("rot", 0))
    s = p.get("scale", 1.0)
    par.scale = (s, s, s)
    return par
