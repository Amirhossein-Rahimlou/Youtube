"""Build a Blender scene from a reconstruction set (docs/18).

A set is JSON in metres (+x east, +y north, z up) built from real plans and reports:
  levels[]   {id, z, h, slab, rooms[{id, label, poly[[x,y]], floor}], walls[[x1,y1,x2,y2,(t)]] (optional),
              doors[{at[x,y], w}], windows[{at[x,y], w, sill, h}]}
  exterior[] {id, footprint[[x,y]], height, windows{every, w, h, rows[z...]}} building massing seen from outside
  streets[]  {name, path[[x,y]], width}
  props[]    {type, level, at[x,y], rot, ...} from props.py (frame, painting, desk, cabinet, chair, car, ...)
  actors[]   {id, role: thief|guard|witness|police, label, keys[{t: "HH:MM[:SS]", level, at[x,y], hide}]}
             hide: true keeps the person invisible while that key holds (sitting in a car, out of sight)
  vehicles[] {id, type, keys[{t, at[x,y], rot}]}
Rooms without explicit walls get walls along their outline; shared edges are built once. Doors cut gaps.
"""
import math
import bpy
from mathutils import Vector

import props as P

PAL = {  # casefile theme (pipeline/render/src/film/tokens.ts), linear-ish values for Blender
    "night": (0.004, 0.006, 0.012), "ground": (0.045, 0.05, 0.06), "street": (0.11, 0.11, 0.12),
    "slab": (0.09, 0.1, 0.12), "floor_marble": (0.42, 0.4, 0.36), "floor_wood": (0.16, 0.09, 0.05),
    "floor_tile": (0.3, 0.2, 0.13), "floor_steel": (0.2, 0.21, 0.22), "wall": (0.55, 0.58, 0.62), "edge": (0.53, 0.59, 0.65),
    "amber": (1.0, 0.42, 0.012), "red": (0.83, 0.025, 0.045), "blue": (0.06, 0.38, 1.0),
    "white": (0.9, 0.9, 0.88), "brick": (0.25, 0.11, 0.07), "stucco": (0.5, 0.36, 0.3), "glass": (0.35, 0.5, 0.65), "manila": (0.78, 0.68, 0.48),
}
ROLE = {"thief": "red", "guard": "blue", "police": "blue", "witness": "white", "victim": "white"}


def secs(t):
    if isinstance(t, (int, float)):
        return float(t)
    p = [float(x) for x in str(t).split(":")]
    while len(p) < 3:
        p.append(0.0)
    return p[0] * 3600 + p[1] * 60 + p[2]


# ---------------- materials ----------------
_mats = {}


def mat(name, color, rough=0.6, emit=0.0, alpha=1.0, metal=0.0):
    if isinstance(color, list):  # colours from set JSON arrive as lists
        color = tuple(color)
    key = (name, color, rough, emit, alpha, metal)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    c = PAL.get(color, color) if isinstance(color, str) else color
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            m.blend_method = "BLEND"
    _mats[key] = m
    return m


def box(name, center, size, material, rot_z=0.0, coll=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    o.rotation_euler[2] = rot_z
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(material)
    if coll:
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
    return o


def poly_mesh(name, pts, z, material, coll, thick=0.0):
    verts = [(x, y, z) for x, y in pts]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], [list(range(len(verts)))])
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    o.data.materials.append(material)
    if thick:
        mod = o.modifiers.new("solid", "SOLIDIFY")
        mod.thickness = thick
        mod.offset = -1
    return o


def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def grid_mat(step):
    """Ground with a faint blueprint grid every `step` metres: gives scale and the 'case file model' look."""
    m = bpy.data.materials.new("ground-grid")
    m.use_nodes = True
    nt = m.node_tree
    n, ln = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*PAL["ground"], 1)
    b.inputs["Roughness"].default_value = 0.85
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    ln.new(tc.outputs["Object"], sep.inputs[0])
    lines = []
    for axis in ("X", "Y"):
        d = n.new("ShaderNodeMath"); d.operation = "DIVIDE"; d.inputs[1].default_value = step
        fr = n.new("ShaderNodeMath"); fr.operation = "PINGPONG"; fr.inputs[1].default_value = 0.5
        lt = n.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = 0.0035
        ln.new(sep.outputs[axis], d.inputs[0]); ln.new(d.outputs[0], fr.inputs[0]); ln.new(fr.outputs[0], lt.inputs[0])
        lines.append(lt)
    mx = n.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    ln.new(lines[0].outputs[0], mx.inputs[0]); ln.new(lines[1].outputs[0], mx.inputs[1])
    k = n.new("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = 0.18
    ln.new(mx.outputs[0], k.inputs[0])
    b.inputs["Emission Color"].default_value = (*PAL["edge"], 1)
    ln.new(k.outputs[0], b.inputs["Emission Strength"])
    return m


# ---------------- walls ----------------
from nav import wall_segments, openings_on  # one copy of the wall geometry, shared with the route finder


def build_walls(level, coll, wall_mat, edge_mat, cut=None):
    z0, h = level["z"], level["h"]
    hh = min(h, cut) if cut else h  # cutaway: walls cut at `cut` metres so the camera sees in
    for i, seg in enumerate(wall_segments(level)):
        x1, y1, x2, y2, t = seg
        L, ops = openings_on(seg, level.get("doors", []) + level.get("windows", []))
        ang = math.atan2(y2 - y1, x2 - x1)
        ux, uy = math.cos(ang), math.sin(ang)

        def piece(a, b, zb, zt, tag):
            if b - a < 0.02 or zt - zb < 0.02:
                return
            m = (a + b) / 2
            box(f"{level['id']}-w{i}-{tag}", (x1 + ux * m, y1 + uy * m, z0 + (zb + zt) / 2), (b - a, t, zt - zb), wall_mat, ang, coll)
        cur = 0.0
        for k, (a, b, o) in enumerate(ops):
            piece(cur, a, 0, hh, f"s{k}")
            if "sill" in o:  # window: wall below and above
                piece(a, b, 0, min(hh, o["sill"]), f"b{k}")
                piece(a, b, min(hh, o["sill"] + o.get("h", 1.5)), hh, f"a{k}")
            else:  # door: lintel above 2.6 m
                piece(a, b, min(hh, o.get("h", 2.6)), hh, f"l{k}")
            cur = b
        piece(cur, L, 0, hh, "e")
        # glowing top edge: reads as an architectural model line at night
        box(f"{level['id']}-e{i}", ((x1 + x2) / 2, (y1 + y2) / 2, z0 + hh), (L, 0.06, 0.03), edge_mat, ang, coll)


# ---------------- build ----------------
def build(setj, look):
    """look: {xray: bool, cut: metres or None, levels: [ids shown] or None, highlight: [room ids]}"""
    sc = bpy.context.scene
    world = bpy.data.worlds.new("night")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.012, 0.018, 0.035, 1)  # cool night ambient so unlit faces still read
    bg.inputs["Strength"].default_value = look.get("ambient", 0.9)
    root = collection("set")
    sea = setj.get("sea")
    if sea:  # open water instead of a ground grid: a dark glossy surface and a sea floor far below (offshore sets)
        size = sea.get("size", [2000, 2000])
        gnd = box("sea", (0, 0, sea.get("z", 0.0) - 0.05), (size + [0.1]),
                  mat("sea", (0.01, 0.03, 0.05), 0.08, 0.0, look.get("sea_alpha", 0.92)), coll=root)
        if look.get("underwater"):
            gnd.hide_render = True
        box("seafloor", (0, 0, sea.get("floor", -120.0) - 0.5), (size[0] / 4, size[1] / 4, 1.0), mat("seabed", (0.09, 0.08, 0.06), 0.95), coll=root)
    else:
        gnd = box("ground", (0, 0, -0.06), (setj.get("ground", {}).get("size", [900, 900]) + [0.1]), grid_mat(setj.get("ground", {}).get("grid", 5.0)), coll=root)
    if any(lv.get("z", 0) < 0 for lv in setj.get("levels", []) if lv["id"] in (look.get("levels") or [])):
        gnd.hide_render = True  # a basement is in the shot: the ground would hide it
    for s in setj.get("streets", []):
        pts = s["path"]
        for i in range(len(pts) - 1):
            (ax, ay), (bx, by) = pts[i], pts[i + 1]
            L = math.hypot(bx - ax, by - ay)
            ang = math.atan2(by - ay, bx - ax)
            box(f"street-{i}", ((ax + bx) / 2, (ay + by) / 2, -0.005), (L, s.get("width", 9), 0.02), mat("street", "street", 0.8), ang, root)
            for k in range(int(L // 6)):  # centre line dashes
                d = 3 + k * 6
                box(f"dash-{i}-{k}", (ax + math.cos(ang) * d, ay + math.sin(ang) * d, 0.01), (2.2, 0.15, 0.01), mat("dash", "manila", 0.5, 0.3), ang, root)
    hl = set(look.get("highlight", []))
    show = look.get("levels")
    xray = look.get("xray", True)
    wall_m = mat("wall", "wall", 0.4, 0.0, 0.22 if xray else 1.0)
    edge_m = mat("edge", "edge", 0.3, 1.1)
    for e in setj.get("exterior", []):
        if look.get("exterior", True) is False:
            continue
        c = collection(f"ext-{e['id']}", root)
        bm = mat("ext", e.get("color", "brick"), 0.85, 0.0, 0.35 if look.get("ghost_exterior") else 1.0)
        ghost = look.get("ghost_exterior")
        poly_mesh(f"{e['id']}-roof", e["footprint"], e["height"], mat("roof", "slab", 0.7, 0.0, 0.25 if ghost else 1.0), c, 0.3)
        if e.get("skylight"):  # glass roof over a courtyard, faintly lit from inside
            poly_mesh(f"{e['id']}-skylight", e["skylight"], e["height"] + 0.35, mat("skylight", (0.5, 0.65, 0.8), 0.05, 0.25, 0.35), c, 0.05)
        lv = {"id": e["id"], "z": 0, "h": e["height"], "rooms": [{"id": e["id"], "poly": e["footprint"], "wall": 0.5}],
              "windows": e.get("window_list", []), "doors": e.get("doors", [])}  # facade doors cut the outer wall
        build_walls(lv, c, bm, mat("ext-edge", "edge", 0.3, 0.6))
        w = e.get("windows")
        if w:  # lit window grid
            pts = e["footprint"]
            for i in range(len(pts)):
                (ax, ay), (bx, by) = pts[i], pts[(i + 1) % len(pts)]
                L = math.hypot(bx - ax, by - ay)
                ang = math.atan2(by - ay, bx - ax)
                nx, ny = math.sin(ang), -math.cos(ang)
                for k in range(1, int(L // w["every"])):
                    d = k * w["every"]
                    for zz in w["rows"]:
                        lit = (i * 31 + k * 17 + int(zz * 10)) % 100 < w.get("lit", 4)  # % of windows lit (deterministic)
                        box(f"win-{i}-{k}-{zz}", (ax + math.cos(ang) * d + nx * 0.27, ay + math.sin(ang) * d + ny * 0.27, zz),
                            (w["w"], 0.05, w["h"]), mat("winlit" if lit else "win", "amber" if lit else "glass", 0.2, 3.0 if lit else 0.05), ang, c)
    for lv in setj.get("levels", []):
        if show and lv["id"] not in show:
            continue
        c = collection(f"lvl-{lv['id']}", root)
        for r in lv.get("rooms", []):
            if r.get("nofloor"):  # open to the floor below (a courtyard seen from upstairs)
                continue
            on = r["id"] in hl
            # a room where the story is: its floor glows softly (motion-sensor amber), the walls stay readable
            fm = mat(f"fl-{r.get('floor', 'marble')}-{on}", (0.42, 0.2, 0.05) if on else f"floor_{r.get('floor', 'marble')}", 0.35, 0.12 if on else 0.0)
            poly_mesh(f"{lv['id']}-{r['id']}-floor", r["poly"], lv["z"], fm, c, lv.get("slab", 0.25))
        build_walls(lv, c, wall_m, edge_m, look.get("cut"))
    for p in setj.get("props", []):
        lv = next((l for l in setj["levels"] if l["id"] == p.get("level")), {"z": 0, "id": None})
        if show and p.get("level") and p["level"] not in show:
            continue
        P.make(p, lv["z"], root, mat)
    lights(setj, hl, root)
    return root


def lights(setj, hl, coll):
    sun = bpy.data.lights.new("moon", "SUN")
    sun.energy = 0.6
    sun.color = (0.6, 0.72, 1.0)
    so = bpy.data.objects.new("moon", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(35))
    coll.objects.link(so)
    rim = bpy.data.lights.new("rim", "AREA")  # cold rim from behind the set: separates walls from the night
    rim.energy = 6000
    rim.size = 40
    rim.color = (0.45, 0.6, 1.0)
    ro = bpy.data.objects.new("rim", rim)
    ro.location = (30, 80, 40)
    ro.rotation_euler = (math.radians(-55), 0, math.radians(160))
    coll.objects.link(ro)
    for lv in setj.get("levels", []):
        for r in lv.get("rooms", []):
            if r["id"] in hl:
                xs, ys = [p[0] for p in r["poly"]], [p[1] for p in r["poly"]]
                l = bpy.data.lights.new(f"hl-{r['id']}", "POINT")
                l.energy = 500
                l.color = PAL["amber"]
                l.shadow_soft_size = 1.5
                o = bpy.data.objects.new(l.name, l)
                o.location = (sum(xs) / len(xs), sum(ys) / len(ys), lv["z"] + lv["h"] * 0.8)
                coll.objects.link(o)
    zl = {l["id"]: l.get("z", 0.0) for l in setj.get("levels", [])}
    for k, pr in enumerate(setj.get("practicals", [])):
        # motivated light: every light in the frame has a visible source (floodlight, console, lamp), as in film
        l = bpy.data.lights.new(f"practical-{k}", pr.get("kind", "POINT"))
        l.energy = pr.get("energy", 800)
        l.color = tuple(pr.get("color", (1.0, 0.8, 0.55)))
        l.shadow_soft_size = pr.get("soft", 0.6)
        if pr.get("kind") == "SPOT":
            l.spot_size = math.radians(pr.get("cone", 70))
            l.spot_blend = 0.5
        if pr.get("kind") == "AREA":
            l.size = pr.get("size", 2.0)
        o = bpy.data.objects.new(l.name, l)
        a = pr["at"]
        o.location = (a[0], a[1], zl.get(pr.get("level"), 0.0) + a[2])
        if pr.get("aim"):  # point a spot or area light down at a spot
            d = [pr["aim"][i] - o.location[i] for i in range(3)]
            o.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), -d[2]), 0, math.atan2(d[1], d[0]) - math.pi / 2)
        coll.objects.link(o)
        if pr.get("bulb", True):  # the visible source itself
            box(f"bulb-{k}", o.location, (0.35, 0.35, 0.2), mat("bulb", tuple(pr.get("color", (1.0, 0.8, 0.55))), 0.3, 12.0), coll=coll)
    haze = setj.get("haze")
    if haze:  # thin atmosphere: light shafts from floodlights, depth fades into the night
        w = bpy.context.scene.world
        vol = w.node_tree.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Density"].default_value = haze.get("density", 0.004)
        vol.inputs["Color"].default_value = (*haze.get("color", (0.6, 0.7, 0.85)), 1)
        w.node_tree.links.new(vol.outputs[0], w.node_tree.nodes["World Output"].inputs["Volume"])
    for s in setj.get("streetlights", []):  # [x, y, arm direction in degrees (default 90 = +y)]
        arm = math.radians(s[2] if len(s) > 2 else 90)
        hx, hy = s[0] + 1.6 * math.cos(arm), s[1] + 1.6 * math.sin(arm)
        l = bpy.data.lights.new("streetlight", "SPOT")
        l.energy = 5000
        l.color = (1.0, 0.72, 0.42)
        l.spot_size = math.radians(100)
        l.spot_blend = 0.6
        o = bpy.data.objects.new("streetlight", l)
        o.location = (hx, hy, 6.6)
        coll.objects.link(o)
        pole = mat("pole", "slab", 0.5)
        box("pole", (s[0], s[1], 3.45), (0.16, 0.16, 6.9), pole, coll=coll)
        box("arm", ((s[0] + hx) / 2, (s[1] + hy) / 2, 6.9), (1.7, 0.08, 0.08), pole, arm, coll)
        box("lamp-head", (hx, hy, 6.85), (0.6, 0.3, 0.1), mat("lamp", (1.0, 0.72, 0.42), 0.3, 8.0), arm, coll)


# ---------------- scene effects (look.fx; sources from the set's "fx") ----------------
def _vol_mat(name, color, density, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (*color, 1)
    v.inputs["Density"].default_value = density
    if emit:
        v.inputs["Emission Strength"].default_value = emit
        v.inputs["Emission Color"].default_value = (*color, 1)
    nt.links.new(v.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    return m


def apply_fx(setj, look, coll, frames, fps=30):
    """Story effects for one shot: fire, alarm, gas, mud, dark, slick (docs/23). Places come from setj["fx"]."""
    fx = look.get("fx")
    if not fx:
        return
    src = setj.get("fx", {})
    zl = {l["id"]: l.get("z", 0.0) for l in setj.get("levels", [])}
    z0 = lambda e: zl.get(e.get("level"), 0.0) + e["at"][2]
    if fx in ("dark", "fire", "alarm"):  # the power fails after the blast: practicals drop to emergency light
        cut = 0.06 if fx in ("dark", "fire") else 0.5
        for o in coll.all_objects:
            if o.name.startswith("practical-") and o.type == "LIGHT":
                o.data.energy *= cut
    if fx == "fire":
        flame = mat("flame", (1.0, 0.42, 0.08), 0.5, 40.0)
        smoke = _vol_mat("smoke", (0.05, 0.045, 0.04), 0.06)
        for i, e in enumerate(src.get("fire", [])):
            x, y, z, r, h = e["at"][0], e["at"][1], z0(e), e.get("r", 3.0), e.get("h", 8.0)
            for k in range(5):  # a cluster of flame tongues, each breathing on its own phase
                bpy.ops.mesh.primitive_cone_add(radius1=r * (0.5 + 0.12 * k), depth=h * (0.6 + 0.1 * k),
                                                location=(x + math.cos(k * 1.3) * r * 0.5, y + math.sin(k * 1.3) * r * 0.5, z + h * 0.3))
                t = bpy.context.active_object
                t.data.materials.append(flame)
                for c in t.users_collection:
                    c.objects.unlink(t)
                coll.objects.link(t)
                for f in range(0, frames, 3):
                    t.scale = (1, 1, 0.8 + 0.35 * math.sin(f * 0.45 + k * 1.7) ** 2)
                    t.keyframe_insert("scale", frame=f + 1)
            l = bpy.data.lights.new(f"firelight-{i}", "POINT")
            l.color = (1.0, 0.45, 0.12)
            l.shadow_soft_size = r
            lo = bpy.data.objects.new(l.name, l)
            lo.location = (x, y, z + h * 0.6)
            coll.objects.link(lo)
            for f in range(0, frames, 2):  # flicker
                l.energy = e.get("energy", 400000) * (0.75 + 0.25 * math.sin(f * 0.9 + i) * math.sin(f * 0.37 + 2 * i))
                l.keyframe_insert("energy", frame=f + 1)
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z + h + e.get("smoke", 30) / 2))
            sm = bpy.context.active_object
            sm.scale = (r * 5, r * 5, e.get("smoke", 30))
            sm.data.materials.append(smoke)
            for c in sm.users_collection:
                c.objects.unlink(sm)
            coll.objects.link(sm)
    if fx == "alarm":
        for i, e in enumerate(src.get("alarm", [])):
            l = bpy.data.lights.new(f"alarmlight-{i}", "POINT")
            l.color = (1.0, 0.08, 0.04)
            lo = bpy.data.objects.new(l.name, l)
            lo.location = (e["at"][0], e["at"][1], z0(e))
            coll.objects.link(lo)
            for f in range(0, frames, 3):  # slow beacon pulse, about 1 Hz
                l.energy = e.get("energy", 300) * (0.15 + 0.85 * max(0.0, math.sin(f / fps * 2 * math.pi)))
                l.keyframe_insert("energy", frame=f + 1)
    if fx == "gas":  # the gas: a low amber shimmer, faintly glowing so it reads in the dark
        gas = _vol_mat("gas", (0.95, 0.62, 0.2), 0.035, 0.6)
        for i, e in enumerate(src.get("gas", [])):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(e["at"][0], e["at"][1], z0(e)))
            g = bpy.context.active_object
            g.scale = tuple(e.get("size", [20, 20, 2]))
            g.data.materials.append(gas)
            for c in g.users_collection:
                c.objects.unlink(g)
            coll.objects.link(g)
            for f in (0, frames - 1):  # it creeps outward through the shot
                g.scale = tuple(v * (0.8 if f == 0 else 1.15) for v in e.get("size", [20, 20, 2]))
                g.keyframe_insert("scale", frame=f + 1)
    if fx == "mud":  # mud blasting up out of the drill floor and through the derrick
        mud = mat("mud", (0.42, 0.3, 0.17), 0.15)  # wet drilling mud, light enough to read at night
        for i, e in enumerate(src.get("mud", [])):
            for k in range(7):
                bpy.ops.mesh.primitive_cylinder_add(radius=0.6 + 0.25 * k, depth=1.0, location=(e["at"][0], e["at"][1], z0(e)), vertices=16)
                c3 = bpy.context.active_object
                c3.data.materials.append(mud)
                for c in c3.users_collection:
                    c.objects.unlink(c3)
                coll.objects.link(c3)
                top = e.get("h", 60.0) * (1 - 0.12 * k)
                for f in range(0, frames, 4):
                    u = min(1.0, (f / fps) / 1.2)  # reaches full height in 1.2 s
                    c3.scale = (1, 1, max(0.01, top * u))
                    c3.location = (e["at"][0], e["at"][1], z0(e) + top * u / 2)
                    c3.keyframe_insert("scale", frame=f + 1)
                    c3.keyframe_insert("location", frame=f + 1)
            for j, (dz, en) in enumerate(((1.5, 60000), (e.get("h", 60.0) * 0.45, 90000))):
                # the floor's sodium floods catch the column: a warm key low and one halfway up
                l = bpy.data.lights.new(f"mudlight-{i}-{j}", "POINT")
                l.color = (1.0, 0.72, 0.4)
                l.energy = en
                l.shadow_soft_size = 3.0
                lo = bpy.data.objects.new(l.name, l)
                lo.location = (e["at"][0] - 6, e["at"][1] - 6, z0(e) + dz)
                coll.objects.link(lo)
    if fx == "slick":
        sl = mat("slick", (0.006, 0.005, 0.004), 0.05)
        for e in src.get("slick", []):
            bpy.ops.mesh.primitive_cylinder_add(radius=1.0, depth=0.05, location=(e["at"][0], e["at"][1], 0.02), vertices=48)
            o = bpy.context.active_object
            o.data.materials.append(sl)
            for c in o.users_collection:
                c.objects.unlink(o)
            coll.objects.link(o)
            for f, r in ((0, e.get("r0", 60)), (frames - 1, e.get("r1", 400))):
                o.scale = (r, r * 0.7, 1)
                o.keyframe_insert("scale", frame=f + 1)


# ---------------- actors and vehicles ----------------
def place_at(keys, levels, t):
    """Position at story time t (seconds) from keys [{t, level, at}] (linear, held at the ends)."""
    ks = sorted(keys, key=lambda k: secs(k["t"]))
    z = lambda k: next((l["z"] for l in levels if l["id"] == k.get("level")), 0.0)
    if t <= secs(ks[0]["t"]):
        k = ks[0]
        return Vector((k["at"][0], k["at"][1], z(k))), 0.0, k
    for a, b in zip(ks, ks[1:]):
        ta, tb = secs(a["t"]), secs(b["t"])
        if ta <= t <= tb:
            u = (t - ta) / max(1e-6, tb - ta)
            pa = Vector((a["at"][0], a["at"][1], z(a)))
            pb = Vector((b["at"][0], b["at"][1], z(b)))
            moving = (pb - pa).length > 0.05
            return pa.lerp(pb, u), math.atan2(pb.y - pa.y, pb.x - pa.x) if moving else None, (b if moving else a)
    k = ks[-1]
    return Vector((k["at"][0], k["at"][1], z(k))), None, k


def actor(a, coll):
    col = ROLE.get(a.get("role"), "white")
    body = mat(f"actor-{col}", col, 0.4, 1.6)
    ring = mat(f"ring-{col}", col, 0.3, 4.0)
    parent = bpy.data.objects.new(f"actor-{a['id']}", None)
    coll.objects.link(parent)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=1.05, location=(0, 0, 0.95))
    torso = bpy.context.active_object
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(0, 0, 1.68))
    head = bpy.context.active_object
    bpy.ops.mesh.primitive_torus_add(major_radius=0.45, minor_radius=0.03, location=(0, 0, 0.03))
    halo = bpy.context.active_object
    for o, m in ((torso, body), (head, body), (halo, ring)):
        o.data.materials.append(m)
        o.parent = parent
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
    for side in (-1, 1):  # legs: simple stride animation by rotation
        bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.45, location=(0, side * 0.1, 0.22))
        leg = bpy.context.active_object
        leg.data.materials.append(body)
        leg.parent = parent
        leg.name = f"leg{side}-{a['id']}"
        for c in leg.users_collection:
            c.objects.unlink(leg)
        coll.objects.link(leg)
    return parent


_LIB = None


def char_library():
    """Animated people library (characters.py), loaded once per Blender session. Missing library = hard stop."""
    global _LIB
    if _LIB is None:
        import os
        from pathlib import Path
        import characters as C
        root = Path(os.environ.get("CHAR_LIB") or ("C:/yt-cache/chars" if os.name == "nt" else "build/chars"))
        if not (root / "lock.json").exists():
            raise SystemExit(f"no character library at {root}: run python pipeline/render3d/characters.py fetch {root}")
        _LIB = C.Library(root)
    return _LIB


def animate_actors(setj, coll, story0, story1, frames, fps=30):
    """People walk routes from nav.py (around walls and furniture). Sets default to animated rigs; only old sets
    marked "people": "mannequin" keep the simple figures. Trails are off unless the set asks ("trails": true)."""
    import nav
    levels = setj.get("levels", [])
    zmap = {l["id"]: l.get("z", 0.0) for l in levels}
    rigs = setj.get("people", "rig") != "mannequin"
    lib = char_library() if rigs and setj.get("actors") else None
    floors, trails = {}, []
    for a in setj.get("actors", []):
        track = nav.actor_track(setj, a, floors)
        if lib:
            root, arm = lib.person(a, coll)
            lib.animate(dict(a, _z=zmap), root, arm, track, nav.place, story0, story1, frames, fps)
            continue
        o = actor(a, coll)
        pts = []
        for f in range(frames):
            t = story0 + (story1 - story0) * f / max(1, frames - 1)
            x, y, lv, heading, _sp, k = nav.place(track, t)
            p = Vector((x, y, zmap.get(lv, 0.0)))
            o.location = p
            if heading is not None:
                o.rotation_euler[2] = heading
            s = 0.0 if k.get("hide") else 1.0  # "hide": inside a car or out of sight at this time
            o.scale = (s, s, s)
            o.keyframe_insert("location", frame=f + 1)
            o.keyframe_insert("rotation_euler", frame=f + 1)
            o.keyframe_insert("scale", frame=f + 1)
            if s:  # no trail while hidden (driving in the car)
                pts.append(p.copy())
        trails.append((a, pts))
    if not setj.get("trails", not rigs):
        return
    for a, pts in trails:  # glowing trail of where they walked during this shot
        if len(pts) < 2 or (pts[-1] - pts[0]).length < 0.2:
            continue
        cu = bpy.data.curves.new(f"trail-{a['id']}", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = 0.05
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            sp.points[i].co = (p.x, p.y, p.z + 0.04, 1)
        tr = bpy.data.objects.new(cu.name, cu)
        coll.objects.link(tr)
        tr.data.materials.append(mat(f"trail-{a['role']}", ROLE.get(a.get("role"), "white"), 0.3, 3.0))
        cu.bevel_factor_mapping_end = "SPLINE"
        cu.bevel_factor_end = 0.0
        cu.keyframe_insert("bevel_factor_end", frame=1)
        cu.bevel_factor_end = 1.0
        cu.keyframe_insert("bevel_factor_end", frame=frames)


def animate_vehicles(setj, coll, story0, story1, frames):
    for v in setj.get("vehicles", []):
        o = P.make({"type": v.get("type", "car"), "at": v["keys"][0]["at"], "rot": v["keys"][0].get("rot", 0)}, 0, coll, mat)
        ks = sorted(v["keys"], key=lambda k: secs(k["t"]))
        for f in range(frames):
            t = story0 + (story1 - story0) * f / max(1, frames - 1)
            p = ks[0] if t <= secs(ks[0]["t"]) else ks[-1]
            for a, b in zip(ks, ks[1:]):
                if secs(a["t"]) <= t <= secs(b["t"]):
                    u = (t - secs(a["t"])) / max(1e-6, secs(b["t"]) - secs(a["t"]))
                    p = {"at": [a["at"][0] + (b["at"][0] - a["at"][0]) * u, a["at"][1] + (b["at"][1] - a["at"][1]) * u],
                         "rot": a.get("rot", 0) + (b.get("rot", 0) - a.get("rot", 0)) * u}
            o.location = (p["at"][0], p["at"][1], 0)
            o.rotation_euler[2] = math.radians(p.get("rot", 0))
            o.keyframe_insert("location", frame=f + 1)
            o.keyframe_insert("rotation_euler", frame=f + 1)


# ---------------- camera ----------------
def ease(u):
    return u * u * (3 - 2 * u)


def camera(cam, frames):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.lens = cam.get("lens", 32)
    co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co)
    sc.camera = co
    tgt = bpy.data.objects.new("cam-target", None)
    sc.collection.objects.link(tgt)
    tr = co.constraints.new("TRACK_TO")
    tr.target = tgt
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    cd.dof.use_dof = cam.get("dof", True)
    cd.dof.focus_object = tgt
    cd.dof.aperture_fstop = cam.get("fstop", 5.6)
    orbit = cam.get("orbit")
    a = cam.get("from")
    b = cam.get("to", a)
    for f in range(frames):
        u = ease(f / max(1, frames - 1))
        if orbit:
            ang = math.radians(orbit["deg"][0] + (orbit["deg"][1] - orbit["deg"][0]) * u)
            c = orbit["center"]
            pos = (c[0] + orbit["radius"] * math.cos(ang), c[1] + orbit["radius"] * math.sin(ang), orbit["height"])
            at = c
        else:
            pos = [a["pos"][i] + (b["pos"][i] - a["pos"][i]) * u for i in range(3)]
            at = [a["at"][i] + (b["at"][i] - a["at"][i]) * u for i in range(3)]
        co.location = pos
        tgt.location = at
        co.keyframe_insert("location", frame=f + 1)
        tgt.keyframe_insert("location", frame=f + 1)
    return co
