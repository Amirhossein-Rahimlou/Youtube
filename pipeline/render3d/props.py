"""Prop library for reconstruction sets (docs/18).

Each prop is built from simple solids at true scale (metres), so sets stay light enough to render on the runner
but still read as real objects. A prop is reused as an element; a set (building, layout, routes) never is (G13c).

make(p, z, coll, mat) builds prop dict p on a floor at height z and returns its parent empty.
Common keys: type, at [x, y], rot (degrees about z), scale (1.0), color (palette name), id, state.
Types: painting, frame (empty frame), desk, chair, cabinet, chest, showcase, flagcase, pipe, workbench, console,
monitor, camera (CCTV), sensor, stairs, column, door, car, hatchback, van, tree, bench, fountain, bucket, sign,
crate, rack, tape (cassette deck). Unknown types build a labelled marker box, so a set never fails on a typo.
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
