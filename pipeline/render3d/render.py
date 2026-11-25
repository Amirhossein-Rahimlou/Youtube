"""Render the 3D reconstruction shots of a video (docs/18).

Usage: python render.py <video dir> [--budget MIN] [--only ID[,ID]] [--preview] [--still]
  Reads <video dir>/shots.json (kind "scene3d") and pipeline/render/public/plan.json (resolved shot lengths, from
  prepare_film.mjs), renders each shot with Blender (bpy module) and writes
    pipeline/render/public/3d/<hash>.mp4   the shot, exact frame count of the cut plus a 12 frame tail
    pipeline/render/public/3d/index.json   {shot id: {video, anchors, frames, done}}, read by prepare_film.mjs
  Frames go to a cache (YT_3D_CACHE, default C:\\yt-cache\\3d on Windows, build/3d-cache elsewhere) keyed by a hash of
  the set, the shot spec, the frame count and this code, so a re-run only renders what changed. Rendering resumes at
  the first missing frame. --budget stops after MIN minutes (exit code 3, index marks the shot not done); run again
  to continue. Long renders can be split over several runs and days this way.
  --preview renders 960x540 with few samples; --still renders the middle frame only (look development).

Shot props (scene3d): set (path in the video folder), story [t0, t1] ("HH:MM:SS", story time shown over the shot),
look {xray, cut, levels, highlight, exterior, ghost_exterior}, cam {from {pos, at}, to {pos, at}, lens, fstop, orbit},
labels [{text, sub, actor | room | at [x, y, z]}], engine eevee|cycles, samples.
"""
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent.parent
PUB = ROOT / "pipeline" / "render" / "public"
FPS = 30
TAIL = 12  # extra frames so a dissolve into the next shot never runs out of picture
CODE = "".join((HERE / f).read_text(encoding="utf-8") for f in ("scene.py", "props.py", "render.py", "nav.py", "characters.py"))


def cache_root():
    if os.environ.get("YT_3D_CACHE"):
        return Path(os.environ["YT_3D_CACHE"])
    return Path("C:/yt-cache/3d") if os.name == "nt" else ROOT / "build" / "3d-cache"


def shot_key(setj, spec, frames, mode):
    h = hashlib.sha1()
    for part in (json.dumps(setj, sort_keys=True), json.dumps(spec, sort_keys=True), str(frames), mode, CODE):
        h.update(part.encode())
    return h.hexdigest()[:16]


def setup_render(engine, samples, preview, out_pattern):
    import bpy
    sc = bpy.context.scene
    r = sc.render
    r.resolution_x, r.resolution_y = (960, 540) if preview else (1920, 1080)
    r.resolution_percentage = 100
    r.fps = FPS
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.filepath = out_pattern
    r.use_overwrite = False  # resume: frames already on disk are skipped
    r.use_placeholder = True
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    r.use_motion_blur = True  # film look: a 180-degree shutter, so walking legs and fast camera moves blur naturally
    r.motion_blur_shutter = 0.5
    if engine == "cycles":
        import addon_utils
        addon_utils.enable("cycles")
        r.engine = "CYCLES"
        sc.cycles.samples = 24 if preview else samples or 192
        sc.cycles.use_denoising = True
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
                try:
                    prefs.compute_device_type = kind
                    prefs.get_devices()
                    if any(d.type == kind for d in prefs.devices):
                        for d in prefs.devices:
                            d.use = True
                        sc.cycles.device = "GPU"
                        break
                except Exception:
                    continue
        except Exception:
            pass
    else:
        r.engine = "BLENDER_EEVEE"
        e = sc.eevee
        e.taa_render_samples = 16 if preview else samples or 64
        for k, v in (("use_raytracing", True), ("use_shadows", True), ("use_fast_gi", True), ("use_volumetric_shadows", True)):
            try:
                setattr(e, k, v)
            except Exception:
                pass
    glare(sc)


def glare(sc):
    """Soft bloom on the emissive lines and lights (compositor glare), the 'night model' look of the channel."""
    import bpy
    try:
        tree = bpy.data.node_groups.new("comp", "CompositorNodeTree")
        sc.compositing_node_group = tree
        n = tree.nodes
        rl = n.new("CompositorNodeRLayers")
        g = n.new("CompositorNodeGlare")
        out = n.new("NodeGroupOutput")
        tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        for k, v in (("glare_type", "BLOOM"), ("quality", "HIGH")):  # Blender 4.x node properties
            try:
                setattr(g, k, v)
            except Exception:
                pass
        for name, v in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", 0.8), ("Strength", 0.35), ("Size", 0.6)):  # 5.x sockets
            if name in g.inputs:
                g.inputs[name].default_value = v
        tree.links.new(rl.outputs["Image"], g.inputs["Image"])
        tree.links.new(g.outputs["Image"], out.inputs[0])
    except Exception as ex:
        print("glare off:", ex, flush=True)


def anchors(setj, spec, frames, scene_mod):
    """2D pixel position of each label per frame (Remotion draws the text, so it stays sharp and on-brand)."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    sc = bpy.context.scene
    cam = sc.camera
    W, H = 1920, 1080
    levels = {l["id"]: l for l in setj.get("levels", [])}
    out = []
    for lab in spec.get("labels", []):
        pts = []
        obj = bpy.data.objects.get(f"actor-{lab['actor']}") if lab.get("actor") else None
        fixed = None
        if lab.get("room"):
            for lv in setj.get("levels", []):
                for r in lv.get("rooms", []):
                    if r["id"] == lab["room"]:
                        xs, ys = [p[0] for p in r["poly"]], [p[1] for p in r["poly"]]
                        fixed = Vector((sum(xs) / len(xs), sum(ys) / len(ys), lv["z"] + lab.get("lift", 0.4)))
        elif lab.get("at"):
            a = lab["at"]
            z = a[2] if len(a) > 2 else levels.get(lab.get("level"), {}).get("z", 0) + 0.5
            fixed = Vector((a[0], a[1], z))
        for f in range(1, frames + 1):
            sc.frame_set(f)
            p = (obj.matrix_world.translation + Vector((0, 0, 2.15))) if obj else fixed
            if p is None:
                pts.append(None)
                continue
            v = world_to_camera_view(sc, cam, p)
            vis = v.z > 0 and -0.05 <= v.x <= 1.05 and -0.05 <= v.y <= 1.05
            pts.append([round(v.x * W, 1), round((1 - v.y) * H, 1), 1 if vis else 0])
        role = lab.get("role") or next((x.get("role", "") for x in setj.get("actors", []) if x["id"] == lab.get("actor")), "")
        out.append({"text": lab.get("text", ""), "sub": lab.get("sub", ""), "role": role, "pts": pts})
    return out


def render_shot(vdir, sid, spec, frames, args, deadline):
    import bpy
    setp = Path(vdir) / spec["set"]
    setj = json.loads(setp.read_text(encoding="utf-8"))
    mode = "preview" if args["preview"] else "still" if args["still"] else "final"
    key = shot_key(setj, {k: v for k, v in spec.items() if k not in ("tag", "kicker", "title", "credit")}, frames, mode)
    cdir = cache_root() / key
    (cdir / "frames").mkdir(parents=True, exist_ok=True)
    mp4 = PUB / "3d" / f"{key}.mp4"
    entry = {"video": f"3d/{key}.mp4", "anchors": f"3d/{key}.json", "frames": frames, "done": False, "key": key}
    if mp4.exists() and (PUB / "3d" / f"{key}.json").exists():
        entry["done"] = True
        print(f"{sid}: cached {key}", flush=True)
        return entry

    import scene as S
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S._mats.clear()
    S._LIB = None  # the factory reset dropped the imported characters
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, frames
    root = S.build(setj, spec.get("look", {}))
    t0, t1 = (S.secs(x) for x in spec.get("story", ["00:00", "00:00"]))
    S.animate_actors(setj, root, t0, t1, frames)
    S.animate_vehicles(setj, root, t0, t1, frames)
    S.apply_fx(setj, spec.get("look", {}), root, frames)
    S.camera(spec["cam"], frames)
    setup_render(spec.get("engine", "eevee"), spec.get("samples"), args["preview"] or args["still"], str(cdir / "frames" / "####"))

    if args["still"]:
        f = frames // 2 + 1
        sc.frame_set(f)
        sc.render.filepath = str(cdir / f"still-{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        PUB.joinpath("3d").mkdir(parents=True, exist_ok=True)
        shutil.copy(cdir / f"still-{f:04d}.png", PUB / "3d" / f"{sid}-still.png")
        print(f"{sid}: still -> public/3d/{sid}-still.png", flush=True)
        return entry

    have = lambda: sorted(int(p.stem) for p in (cdir / "frames").glob("*.png") if p.stat().st_size > 0)
    start = time.time()
    stuck = 0
    while True:
        # A cancelled run leaves empty placeholder files; with use_overwrite off Blender would skip them forever.
        for p in (cdir / "frames").glob("*.png"):
            if p.stat().st_size == 0:
                p.unlink()
        done = set(have())
        todo = [f for f in range(1, frames + 1) if f not in done]
        if not todo:
            break
        if time.time() > deadline:
            print(f"{sid}: budget used, {len(done)}/{frames} frames on disk; run again to continue", flush=True)
            return entry
        a = todo[0]
        b = a  # render the next run of missing frames, at most 30 at a time, then check the budget again
        while b + 1 in todo and b - a < 29:
            b += 1
        sc.frame_start, sc.frame_end = a, b
        bpy.ops.render.render(animation=True)
        sc.frame_start, sc.frame_end = 1, frames
        el = time.time() - start
        n = len(have())
        stuck = 0 if n > len(done) else stuck + 1
        if stuck >= 3:
            sys.exit(f"{sid}: frames {a}-{b} render nothing after 3 tries; stopping instead of looping")
        print(f"{sid}: {n}/{frames} frames, {el / max(1, n - len(done)) if n > len(done) else 0:.1f} s/frame this run", flush=True)

    json.dump({"w": 1920, "h": 1080, "fps": FPS, "frames": frames, "labels": anchors(setj, spec, frames, S)},
              open(cdir / "anchors.json", "w"))
    PUB.joinpath("3d").mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", str(cdir / "frames" / "%04d.png"),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", "-vf", "scale=1920:1080",
                    str(mp4)], check=True)
    shutil.copy(cdir / "anchors.json", PUB / "3d" / f"{key}.json")
    entry["done"] = True
    print(f"{sid}: done -> {entry['video']}", flush=True)
    return entry


def main():
    vdir = Path(sys.argv[1])
    a = sys.argv[2:]
    args = {"preview": "--preview" in a, "still": "--still" in a,
            "budget": float(a[a.index("--budget") + 1]) if "--budget" in a else 1e9,
            "only": set(a[a.index("--only") + 1].split(",")) if "--only" in a else None}
    deadline = time.time() + args["budget"] * 60
    edit = json.loads((vdir / "shots.json").read_text(encoding="utf-8"))
    planp = PUB / "plan.json"
    plan = {s["id"]: s for s in json.loads(planp.read_text(encoding="utf-8"))["shots"]} if planp.exists() else {}
    idxp = PUB / "3d" / "index.json"
    index = json.loads(idxp.read_text(encoding="utf-8")) if idxp.exists() else {}
    pending = 0
    for i, s in enumerate(edit["shots"]):
        if s.get("kind") != "scene3d":
            continue
        sid = s.get("id") or f"s{i + 1:03d}"
        if args["only"] and sid not in args["only"]:
            continue
        ps = plan.get(sid)
        secs = (ps["to"] - ps["from"]) if ps else s["props"].get("dur", 6)
        frames = int(math.ceil(secs * FPS)) + TAIL
        e = render_shot(vdir, sid, s["props"], frames, args, deadline)
        if not args["still"]:
            index[sid] = e
            idxp.parent.mkdir(parents=True, exist_ok=True)
            idxp.write_text(json.dumps(index, indent=1), encoding="utf-8")
        pending += 0 if e["done"] or args["still"] else 1
    print(f"3d: {pending} shot(s) not finished", flush=True)
    sys.exit(3 if pending else 0)


if __name__ == "__main__":
    main()
