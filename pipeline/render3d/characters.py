"""Animated people for 3D reconstructions (owner feedback 2026-11-25: the 001 figures were static mannequins that
slid through furniture; he wants people who walk, run, sit and react like an animated documentary).

Source: Quaternius "Universal Animation Library" 1 and 2, Standard versions (CC0 1.0, opengameart.org): one
humanoid character on a universal rig plus walk, jog, sprint, idle, sit, crouch, crawl, push, fall/death and more.
Copying a proven, free, commercially usable library instead of animating by hand (owner rule: copy what works).

  python pipeline/render3d/characters.py fetch <dir>     # on the runner: download + unpack, write <dir>/lock.json
  (in Blender) lib = characters.Library(<dir>); rig = lib.person(actor, coll); lib.animate(...)

How a person moves (scene.py calls this): the route comes from nav.py (around walls and furniture). The body is
moved along the route by its root; the legs play an in-place cycle whose playback speed is set from the measured
stride of that cycle, so feet do not slide. Standing keys play the key's action (`do`: idle, sit, talk, phone, type,
crouch, crawl, fall, lie, push, point, look); moving keys pick walk, jog or run from the speed on screen.
"""
import json
import math
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

PAGES = ["https://opengameart.org/content/universal-animation-library",
         "https://opengameart.org/content/universal-animation-library-2"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MinuteZero/1.0"

# Semantic clip -> name keywords, best first (matched case-insensitively against the imported action names).
CLIPS = {
    "idle": ["idle_loop", "idle"], "walk": ["walk_loop", "walk_fwd", "walk"], "jog": ["jog_fwd", "jog"],
    "run": ["sprint", "run"], "sit": ["sitting_idle", "sit_idle", "sitting", "sit"], "crouch": ["crouch_idle", "crouch"],
    "crawl": ["crawl"], "fall": ["death", "fall", "die"], "lie": ["dead", "lying", "death"], "push": ["push"],
    "talk": ["talk", "convers"], "phone": ["phone", "call"], "type": ["typing", "type", "interact"],
    "point": ["point"], "look": ["look_around", "look"], "jump": ["jump"], "swim": ["swim"], "climb": ["climb", "ladder"],
}
STRIDE_DEFAULT = {"walk": 1.4, "jog": 3.0, "run": 5.2}  # m/s, used when a cycle cannot be measured
ROLE_RGB = {"thief": (0.55, 0.06, 0.05), "guard": (0.08, 0.16, 0.45), "police": (0.05, 0.1, 0.35),
            "witness": (0.6, 0.6, 0.58), "victim": (0.6, 0.6, 0.58), "crew": (0.75, 0.32, 0.05),
            "driller": (0.75, 0.32, 0.05), "officer": (0.08, 0.16, 0.45), "visitor": (0.85, 0.85, 0.82),
            "rescuer": (0.9, 0.55, 0.05)}


def fetch(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    got = []
    for page in PAGES:
        html = urllib.request.urlopen(urllib.request.Request(page, headers={"User-Agent": UA}), timeout=60).read().decode("utf8", "ignore")
        lic = "CC0" in html
        hrefs = re.findall(r'href="((?:https://opengameart\.org)?/sites/default/files/[^"]+\.zip)"', html)
        for href in sorted({("https://opengameart.org" + h) if h.startswith("/") else h for h in hrefs}):
            name = href.rsplit("/", 1)[1]
            z = dest / name
            if not z.exists():
                print(f"download {href}", flush=True)
                z.write_bytes(urllib.request.urlopen(urllib.request.Request(href, headers={"User-Agent": UA}), timeout=600).read())
            out = dest / z.stem
            if not out.exists():
                zipfile.ZipFile(z).extractall(out)
            got.append({"page": page, "zip": href, "license": "CC0 1.0" if lic else "check", "dir": z.stem})
    if not got:
        sys.exit("no character archives found on the opengameart pages")
    glbs = sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.suffix.lower() in (".glb", ".gltf"))
    if not glbs:
        sys.exit(f"the archives in {dest} hold no .glb/.gltf files (only FBX?); convert them or pick another pack")
    (dest / "lock.json").write_text(json.dumps({"packs": got, "glb": glbs}, indent=1))
    print(f"{len(got)} packs, {len(glbs)} glb files", flush=True)
    for g in glbs:
        print("  ", g)


class Library:
    """Imports the character and every animation once per Blender session."""

    def __init__(self, root):
        import bpy
        self.bpy = bpy
        self.root = Path(root)
        lock = json.loads((self.root / "lock.json").read_text())
        glbs = [self.root / g for g in lock["glb"]]
        # Prefer in-place cycles: the route moves the body, the clip moves the legs.
        glbs.sort(key=lambda p: ("root" in p.name.lower() and "no" not in p.name.lower(), p.name))
        before = set(bpy.data.objects)
        self.base_arm, self.base_meshes = None, []
        for g in glbs:
            prev = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(g))
            new = [o for o in bpy.data.objects if o not in prev]
            for act in bpy.data.actions:  # the clips outlive the objects they came with
                act.use_fake_user = True
            arms = [o for o in new if o.type == "ARMATURE"]
            meshes = [o for o in new if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
            if self.base_arm is None and arms and meshes:
                self.base_arm, self.base_meshes = arms[0], meshes
                new = [o for o in new if o not in arms[:1] and o not in meshes]
            for o in new:  # keep only the actions of the extra files (and drop bone-shape helpers)
                bpy.data.objects.remove(o, do_unlink=True)
        if self.base_arm is None:
            raise SystemExit(f"no rigged character found in {self.root}")
        for o in [self.base_arm] + self.base_meshes:  # the template stays out of the render
            o.hide_render = o.hide_viewport = True
        self.actions = {a.name.lower(): a for a in bpy.data.actions}
        self.pick = {k: self._find(v) for k, v in CLIPS.items()}
        if not (self.pick["walk"] and self.pick["idle"]):
            raise SystemExit(f"character library in {self.root} has no walk/idle cycle; actions: {sorted(self.actions)[:40]}")
        self.speed = {k: self._stride(self.pick[k]) or STRIDE_DEFAULT[k] for k in STRIDE_DEFAULT if self.pick.get(k)}
        print("character clips:", {k: (a.name if a else None) for k, a in self.pick.items()}, "speeds:", self.speed, flush=True)
        _ = before

    def _find(self, keys):
        names = sorted(self.actions)
        for k in keys:
            hit = [n for n in names if k in n and "root" not in n] or [n for n in names if k in n]
            if hit:
                return self.actions[min(hit, key=len)]
        return None

    def _stride(self, act):
        """Measured ground speed of an in-place cycle: a planted foot travels back one step per step."""
        if act is None:
            return None
        bpy = self.bpy
        arm = self.base_arm
        foot = next((b for b in arm.pose.bones if re.search(r"foot", b.name, re.I) and re.search(r"(^|[._ ])l($|[._ ])|left", b.name, re.I)), None)
        if foot is None:
            return None
        arm.animation_data_create()
        arm.animation_data.action = act
        f0, f1 = (int(x) for x in act.frame_range)
        sc = bpy.context.scene
        ys = []
        for f in range(f0, f1 + 1):
            sc.frame_set(f)
            ys.append((arm.matrix_world @ foot.head).y)
        arm.animation_data.action = None
        span = max(ys) - min(ys) if ys else 0
        dur = (f1 - f0) / (sc.render.fps or 30)
        return round(2 * span / dur, 2) if span > 0.05 and dur > 0 else None

    def person(self, a, coll):
        """A copy of the character for actor a, tinted by role, with a hard hat when the set asks for one."""
        bpy = self.bpy
        root = bpy.data.objects.new(f"actor-{a['id']}", None)
        coll.objects.link(root)
        arm = self.base_arm.copy()
        arm.data = self.base_arm.data.copy()
        arm.animation_data_clear()
        arm.hide_render = arm.hide_viewport = False
        arm.parent = root
        arm.location = (0, 0, 0)
        coll.objects.link(arm)
        rgb = a.get("color") or ROLE_RGB.get(a.get("role"), (0.5, 0.5, 0.5))
        for m in self.base_meshes:
            o = m.copy()
            o.data = m.data.copy()
            o.hide_render = o.hide_viewport = False
            o.parent = arm
            o.matrix_parent_inverse = m.matrix_parent_inverse.copy()
            for mod in o.modifiers:
                if mod.type == "ARMATURE":
                    mod.object = arm
            for i, slot in enumerate(o.material_slots):  # outfit colour per role; skin-like slots keep their tone
                if slot.material and not re.search(r"skin|face|eye|hair", slot.material.name, re.I):
                    mm = slot.material.copy()
                    bsdf = mm.node_tree.nodes.get("Principled BSDF") if mm.use_nodes else None
                    if bsdf:
                        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
                    o.material_slots[i].material = mm
            coll.objects.link(o)
        if a.get("hardhat", True):
            head = next((b for b in arm.data.bones if re.search(r"head", b.name, re.I)), None)
            if head:
                bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(0, 0, 0))
                hat = bpy.context.active_object
                hat.scale = (1, 1.12, 0.62)
                m = bpy.data.materials.new("hardhat")
                m.use_nodes = True
                m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*(a.get("hat") or (0.95, 0.95, 0.92)), 1)
                hat.data.materials.append(m)
                for c in hat.users_collection:
                    c.objects.unlink(hat)
                coll.objects.link(hat)
                hat.parent, hat.parent_type, hat.parent_bone = arm, "BONE", head.name
                hat.location = (0, head.length * 0.9, 0)
        return root, arm

    def animate(self, a, root, arm, track, place, story0, story1, frames, fps=30):
        """Key the body along its route and lay the clips on the legs as NLA strips matched to the speed."""
        rate = (story1 - story0) / (frames / fps) if frames else 1.0  # story seconds per screen second
        states, heading = [], None
        for f in range(frames):
            t = story0 + (story1 - story0) * f / max(1, frames - 1)
            x, y, _lvl, hd, sp, k = place(track, t)
            z = a.get("_z", {}).get(_lvl, 0.0)
            root.location = (x, y, z)
            if hd is not None:  # turn smoothly toward the walking direction (at most 6 rad per screen second)
                target = hd + math.pi / 2  # glTF characters face -Y; route headings are from +X
                if heading is None:
                    heading = target
                d = (target - heading + math.pi) % (2 * math.pi) - math.pi
                heading += max(-6 / fps, min(6 / fps, d))
            elif k.get("face") is not None:
                heading = math.radians(k["face"]) + math.pi / 2
            if heading is not None:
                root.rotation_euler[2] = heading
            s = 0.0 if k.get("hide") else 1.0
            root.scale = (s, s, s)
            for prop in ("location", "rotation_euler", "scale"):
                root.keyframe_insert(prop, frame=f + 1)
            v = sp * rate
            if v > 0.15:
                clip = "walk" if v < 2.2 else "jog" if v < 4.0 else "run"
            else:
                clip = k.get("do", "idle")
            if not self.pick.get(clip):
                clip = "walk" if v > 0.15 else "idle"
            states.append((clip, v))
        arm.animation_data_create()
        tracks = [arm.animation_data.nla_tracks.new(), arm.animation_data.nla_tracks.new()]
        f, n = 0, 0
        while f < len(states):
            clip = states[f][0]
            g = f
            while g + 1 < len(states) and states[g + 1][0] == clip:
                g += 1
            act = self.pick[clip]
            vs = [v for c, v in states[f:g + 1]]
            scale = 1.0
            if clip in self.speed:  # stride match: faster walking plays the cycle faster, so feet stay planted
                scale = max(0.6, min(1.6, self.speed[clip] / max(0.2, sum(vs) / len(vs))))
            # standing clips (idle, sit, talk...) always play at natural speed, even when story time is compressed
            st = tracks[n % 2].strips.new(f"{clip}-{f}", f + 1, act)
            st.scale = scale
            alen = (act.frame_range[1] - act.frame_range[0]) * scale
            st.repeat = max(1.0, (g - f + 1 + 4) / max(1.0, alen))
            st.blend_in = st.blend_out = min(4.0, (g - f + 1) / 3)
            st.extrapolation = "NOTHING"
            n += 1
            f = g + 1


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        fetch(sys.argv[2])
