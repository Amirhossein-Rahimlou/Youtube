"""Task kinds: what a task needs and what exactly it runs. The controller builds each command from this registry
and the validated payload (run_spec) and sends it as an argument list, never a shell string; the worker agent runs
only lists that start with {py}, {py_voice} or bash.

where="worker": runs on a worker as a subprocess in its workspace (same layout as the repository).
where="controller": runs inside the controller (AI agents, planning). Their handlers are in studio/agents.

req: cpu (cores), ram_gb, vram_gb, disk_gb, gpu (bool), caps (all needed), weight (light|medium|heavy|gpu).
workspace: repository folders the controller sends as a whole before the run (an installed worker has no checkout;
        it gets the code from the runtime bundle, studio/workers/bundle.py, and each task's folders from here).
inputs: repository files the worker downloads from the controller before the run (controller-made files such as
        script.md are not in git until the owner approves them).
outputs: globs the worker uploads after success; the controller writes them back into its checkout.
keep_local: outputs that stay on the worker (big video files); later tasks of the same content stick to it.
"""
import re
from dataclasses import dataclass, field

SAFE = re.compile(r"^[A-Za-z0-9._/\- ]+$")


def safe_rel(p):
    """A repository-relative path without traversal. Raises ValueError otherwise."""
    p = str(p).replace("\\", "/").strip()
    if not p or p.startswith("/") or ".." in p.split("/") or not SAFE.match(p) or ":" in p:
        raise ValueError(f"unsafe path {p!r}")
    return p


def safe_glob(g):
    """An output glob: a safe relative path where * is allowed."""
    safe_rel(str(g).replace("*", "x"))
    return str(g).replace("\\", "/")


def safe_arg(s, pattern=r"^[A-Za-z0-9 ._,'?!&$%()\-]{1,120}$"):
    s = str(s)
    if not re.match(pattern, s):
        raise ValueError(f"unsafe argument {s!r}")
    return s


@dataclass
class Kind:
    name: str
    where: str = "worker"
    req: dict = field(default_factory=dict)
    timeout_s: int = 3600
    max_attempts: int = 3
    secrets: tuple = ()            # environment variable names the worker passes through
    inputs: object = None          # callable(payload) -> [repo paths]
    outputs: object = None         # callable(payload) -> [globs]
    keep_local: bool = False
    sticky: bool = False           # must run on the worker that holds the content's local files
    argv: object = None            # callable(payload) -> [args] (worker kinds)
    workspace: object = None       # callable(payload) -> [repo folders]
    note: str = ""


def V(p):
    return safe_rel(p["video_dir"])


def WS(p):
    return [V(p)]


YT = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")


def _yt_secrets(p):
    return YT


KINDS = {k.name: k for k in [
    # ---- research (light, internet) ----
    Kind("research.topic", req={"weight": "light", "caps": ["python", "internet", "youtube_api"]}, timeout_s=1800, secrets=YT,
         argv=lambda p: ["{py}", "pipeline/research/research.py", "topic", safe_arg(p["slug"], r"^[a-z0-9-]{2,60}$")]
                        + [safe_arg(q) for q in p["queries"][:4]],
         outputs=lambda p: [f"research/topics/{p['slug']}/*"], note="YouTube demand/proof/gap score of one topic"),
    Kind("research.competitors", req={"weight": "light", "caps": ["python", "internet", "youtube_api"]}, timeout_s=1800, secrets=YT,
         argv=lambda p: ["{py}", "pipeline/research/research.py", "competitors"],
         outputs=lambda p: [f"research/competitors/{p['channel']}/*", "research/competitors/*.json", "research/competitors/*.md"]),
    Kind("learn.channel", req={"weight": "light", "caps": ["python", "internet", "youtube_api"]}, timeout_s=1800, secrets=YT,
         argv=lambda p: ["{py}", "pipeline/learn/learn.py", safe_arg(p["channel"], r"^[a-z0-9-]+$"), "--out", f"research/channel/{p['channel']}"],
         outputs=lambda p: [f"research/channel/{p['channel']}/*"], note="YouTube Analytics of the last videos"),
    # ---- voice (medium; Gemini TTS is a free cloud TTS, faster-whisper aligns locally) ----
    Kind("voice.generate", workspace=WS, req={"weight": "medium", "ram_gb": 4, "caps": ["python", "internet", "ffmpeg"]}, timeout_s=3600,
         secrets=("GEMINI_API_KEY", "ELEVENLABS_API_KEY"),
         inputs=lambda p: [f"{V(p)}/script.md", f"{V(p)}/sources.md"],
         argv=lambda p: ["{py_voice}", "pipeline/voice/generate.py", V(p)],
         outputs=lambda p: [f"{V(p)}/build/timeline.json", f"{V(p)}/build/captions.srt", f"{V(p)}/build/narration.mp3"]),
    # ---- assets (light, internet) ----
    Kind("assets.scout", workspace=WS, req={"weight": "light", "caps": ["python", "internet"]}, timeout_s=3600, secrets=("PIXABAY_API_KEY", "PEXELS_API_KEY"),
         inputs=lambda p: [f"{V(p)}/scout.json"],
         argv=lambda p: ["{py}", "pipeline/assets/scout.py", V(p)],
         outputs=lambda p: [f"{V(p)}/build/scout/*.json", f"{V(p)}/build/scout/*.jpg"]),
    # ---- render (heavy: node + ffmpeg + chrome; GPU helps 3D) ----
    Kind("render.video", workspace=WS, req={"weight": "heavy", "ram_gb": 8, "disk_gb": 15, "caps": ["bash", "python", "node", "ffmpeg"]},
         timeout_s=6 * 3600, max_attempts=2, secrets=("PIXABAY_API_KEY", "PEXELS_API_KEY", "GEMINI_API_KEY"), keep_local=True,
         inputs=lambda p: [f"{V(p)}/{f}" for f in ("script.md", "shots.json", "assets.json", "publish.json", "build/timeline.json",
                                                    "build/captions.srt", "build/narration.mp3")],
         argv=lambda p: ["bash", "studio/scripts/produce.sh", V(p), "short" if p.get("format") == "short" else "long",
                         str(int(p.get("budget_3d", 180)))],
         outputs=lambda p: [f"{V(p)}/build/review/*.json", f"{V(p)}/build/review/*.md", f"{V(p)}/build/review/*.jpg",
                            f"{V(p)}/build/description.txt", f"{V(p)}/build/pinned-comment.txt", f"{V(p)}/music.json"]),
    Kind("render.3d", workspace=WS, req={"weight": "gpu", "ram_gb": 8, "caps": ["bash", "blender", "node"]}, timeout_s=8 * 3600, max_attempts=2, sticky=True,
         argv=lambda p: ["bash", "pipeline/render3d/runner.sh", V(p), str(int(p.get("budget_3d", 180)))]),
    Kind("gates.final", workspace=WS, req={"weight": "light", "caps": ["python"]}, timeout_s=900,
         argv=lambda p: ["{py}", "pipeline/review/short_gates.py" if p.get("format") == "short" else "pipeline/review/gates.py", "final", V(p)],
         inputs=lambda p: [f"{V(p)}/review/visual.json"],
         outputs=lambda p: [f"{V(p)}/build/review/final.json", f"{V(p)}/build/review/final.md"]),
    # ---- publishing (private upload is reversible; public release only after the owner's approval) ----
    Kind("publish.upload_private", workspace=WS, req={"weight": "light", "caps": ["python", "internet", "youtube_api"]}, timeout_s=12 * 3600,
         max_attempts=5, secrets=YT, sticky=True,
         argv=lambda p: ["{py}", "pipeline/publish/upload.py", V(p), "{out}/" + V(p).split("/")[-1] + "/" + V(p).split("/")[-1] + ".mp4",
                         "--srt", f"{V(p)}/build/captions.srt"],
         outputs=lambda p: [f"{V(p)}/published.json"], note="resumable; upload.py keeps the session next to the file"),
    Kind("publish.golive", workspace=WS, req={"weight": "light", "caps": ["python", "internet", "youtube_api"]}, timeout_s=1800, max_attempts=2, secrets=YT,
         argv=lambda p: ["{py}", "pipeline/publish/golive.py", V(p), "--when", safe_arg(p.get("when", "auto"), r"^[A-Za-z0-9:\-TZ+]+$")],
         outputs=lambda p: [f"{V(p)}/published.json", f"{V(p)}/build/review/golive.md"]),
    # ---- worker check: proves a new PC can run tasks (probe + tools), changes nothing ----
    Kind("worker.selftest", req={"weight": "light", "caps": ["python"]}, timeout_s=300, max_attempts=1,
         argv=lambda p: ["{py}", "-m", "studio.workers.probe"]),
    # ---- controller-side (no subprocess) ----
    Kind("ai.topics", where="controller", timeout_s=3600, note="angles and titles for the best researched topics"),
    Kind("ai.script", where="controller", timeout_s=4 * 3600, max_attempts=2, note="script.md + sources.md draft for owner approval"),
    Kind("ai.short_script", where="controller", timeout_s=1800, max_attempts=2),
    Kind("ai.storyboard", where="controller", timeout_s=3600, max_attempts=2, note="scout.json needs from the visual cues"),
    Kind("qa.script", where="controller", timeout_s=1800, note="script gates Q1-Q8 (rules) + hook rubric (model)"),
    Kind("qa.video", where="controller", timeout_s=600, note="reads the gate reports, routes failures back"),
    Kind("analytics.ingest", where="controller", timeout_s=600),
    Kind("maint.backup", where="controller", timeout_s=600),
    Kind("maint.cleanup", where="controller", timeout_s=600),
]}


def run_spec(name, payload):
    """What a worker runs for a task, built and validated here on the controller from the kind and the payload.
    The worker accepts only argument lists that start with {py}, {py_voice} or bash, and safe relative paths."""
    k = get(name)
    if k.where != "worker" or not k.argv:
        raise ValueError(f"{name} does not run on a worker")
    return {"argv": [str(a) for a in k.argv(payload)],
            "workspace": [safe_rel(d) for d in (k.workspace(payload) if k.workspace else [])],
            "inputs": [safe_rel(f) for f in (k.inputs(payload) if k.inputs else [])],
            "outputs": [safe_glob(g) for g in (k.outputs(payload) if k.outputs else [])],
            "secrets": list(k.secrets)}


def get(name):
    if name not in KINDS:
        raise KeyError(f"unknown task kind {name}")
    return KINDS[name]
