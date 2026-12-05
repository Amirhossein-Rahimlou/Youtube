"""Hardware and capability probe of the machine a worker runs on (Windows and Linux).

Uses psutil when installed (recommended), and falls back to the standard library. GPU and VRAM come from
nvidia-smi (NVIDIA). Capabilities are what is installed and usable here; secrets are reported by NAME only
(e.g. youtube_api when the three YouTube variables exist), never by value.
"""
import json
import os
import platform
import shutil
import subprocess
import urllib.request

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None


def _run(args, timeout=8):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def gpus():
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu", "--format=csv,noheader,nounits"])
    res = []
    for line in out.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 4:
            try:
                res.append({"name": parts[0], "vram_gb": round(float(parts[1]) / 1024, 1),
                            "vram_used_gb": round(float(parts[2]) / 1024, 1), "util_pct": float(parts[3])})
            except ValueError:
                pass
    return res


def ram_gb():
    if psutil:
        return round(psutil.virtual_memory().total / 2**30, 1)
    try:
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (ValueError, OSError, AttributeError):
        return 0


def hardware(work_dir="."):
    g = gpus()
    return {"cores": os.cpu_count() or 1, "ram_gb": ram_gb(), "gpu": bool(g), "gpus": [x["name"] for x in g],
            "vram_gb": max([x["vram_gb"] for x in g], default=0), "disk_gb": round(shutil.disk_usage(work_dir).total / 2**30, 1),
            "cpu": platform.processor() or platform.machine()}


def metrics(work_dir="."):
    m = {"disk_free_gb": round(shutil.disk_usage(work_dir).free / 2**30, 1)}
    if psutil:
        vm = psutil.virtual_memory()
        m.update(cpu_pct=psutil.cpu_percent(interval=0.3), ram_free_gb=round(vm.available / 2**30, 1), ram_pct=vm.percent)
    else:
        try:
            m["cpu_pct"] = round(os.getloadavg()[0] / (os.cpu_count() or 1) * 100, 1)
        except (OSError, AttributeError):
            m["cpu_pct"] = None
    g = gpus()
    if g:
        m["gpu_util_pct"] = max(x["util_pct"] for x in g)
        m["vram_free_gb"] = round(max(x["vram_gb"] - x["vram_used_gb"] for x in g), 1)
    return m


def ollama(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=3) as r:
            return [m["name"] for m in json.loads(r.read()).get("models", [])]
    except (OSError, ValueError):
        return None


def capabilities(ollama_url=None, advertise_ollama_url=None):
    have = ["python"]
    for tool, cap in (("ffmpeg", "ffmpeg"), ("node", "node"), ("npx", "npx"), ("git", "git"), ("bash", "bash"), ("blender", "blender")):
        if shutil.which(tool):
            have.append(cap)
    if os.name == "nt" and "bash" not in have and os.path.exists(r"C:\Program Files\Git\bin\bash.exe"):
        have.append("bash")
    env = os.environ
    if all(env.get(k) for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")):
        have.append("youtube_api")
    for k, cap in (("GEMINI_API_KEY", "gemini"), ("PIXABAY_API_KEY", "pixabay"), ("PEXELS_API_KEY", "pexels")):
        if env.get(k):
            have.append(cap)
    if env.get("STUDIO_NO_INTERNET") != "1":
        have.append("internet")
    caps = {"list": sorted(set(have))}
    if ollama_url:
        models = ollama(ollama_url)
        if models is not None:
            caps["list"].append("ollama")
            caps["ollama"] = {"url": advertise_ollama_url or ollama_url, "models": models}
    return caps


if __name__ == "__main__":  # worker.selftest task
    import sys
    hw, caps = hardware("."), capabilities(os.environ.get("STUDIO_OLLAMA_URL"))
    print(json.dumps({"hardware": hw, "metrics": metrics("."), "caps": caps}, indent=1))
    print(f"STUDIO_OUTPUT cores={hw['cores']}")
    print(f"STUDIO_OUTPUT caps={','.join(caps['list'])}")
    sys.exit(0)
