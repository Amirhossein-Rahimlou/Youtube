"""R9 listening review of a rendered video's music (docs/10 section 5d).

Usage:
  python3 pipeline/review/music_judge.py <videoDir> <publicDir> <video.mp4>

Cuts four clips from the final mix (hook, an explanation bed, the main peak around its reveal, the outro), sends
them with the script lines to Gemini (audio understanding, free tier, GEMINI_API_KEY) and asks a strict music
supervisor for scores. The clips stay in build/review/music-*.mp3 so a person can listen to the same thing.
Owner feedback this guards (2026-11-20): video 001 opened on a playful song, video 002 used epic songs that were too
loud and did not follow what the voice was saying.
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

MODEL = os.environ.get("MUSIC_JUDGE_MODEL", "gemini-2.5-flash")
AXES = {
    "fit": "the music suits this channel and topic and the words being said (serious, not playful, not trailer-epic)",
    "balance": "the voice is always clear and on top; the music sits well under it and never competes",
    "intensity": "music energy follows the story: calm under explanation, intrigue in the hook, a lift at the reveal, a landing at the end",
    "transitions": "music changes feel motivated (pauses, turns of the story), no abrupt cuts or jarring jumps",
    "quality": "it sounds like a professional documentary mix on a big YouTube channel",
}


def clip(mp4, a, b, out):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{max(0, a):.2f}", "-t", f"{b - a:.2f}", "-i", str(mp4),
                    "-vn", "-ac", "1", "-ar", "22050", "-b:a", "64k", str(out)], check=True)


def words_between(vdir, a, b):
    tl = json.loads((vdir / "build/timeline.json").read_text())
    return " ".join(w["w"] for s in tl["sections"] for w in s.get("words", []) if a <= w["s"] < b)


def pick_clips(plan):
    mus, end = plan["music"], plan["narrationEnd"]
    out = []
    hook = next((c for c in mus if c.get("role") == "hook"), mus[0] if mus else None)
    if hook:
        out.append(("hook", 0.0, min(40.0, hook["to"] + 5)))
    beds = sorted((c for c in mus if c.get("role") == "bed"), key=lambda c: c["to"] - c["from"], reverse=True)
    if beds:
        m = (beds[0]["from"] + beds[0]["to"]) / 2
        out.append(("bed", m - 15, m + 15))
    peak = next((c for c in mus if c.get("role") == "peak"), None)
    if peak:
        d = next((x for x in plan["drops"] if peak["from"] <= x < peak["to"]), peak["from"] + 10)
        out.append(("peak", d - 18, d + 14))
    out.append(("outro", max(0.0, end - 25), min(plan["duration"], end + 10)))
    return out


def ask(parts):
    body = {"contents": [{"parts": parts}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    req = urllib.request.Request(url, json.dumps(body).encode(), {
        "Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
            return json.loads(text[text.find("{"): text.rfind("}") + 1])
        except urllib.error.HTTPError as e:
            msg = e.read()[:300]
            print("  Gemini HTTP", e.code, msg, flush=True)
            if e.code not in (429, 500, 503) or attempt == 2:
                raise
            time.sleep(60)


def judge(vdir, pub, mp4):
    vdir, pub, mp4 = Path(vdir), Path(pub), Path(mp4)
    if not os.environ.get("GEMINI_API_KEY"):
        return {"error": "GEMINI_API_KEY not set"}
    plan = json.loads((pub / "plan.json").read_text())
    rev = vdir / "build/review"
    rev.mkdir(parents=True, exist_ok=True)
    channel = vdir.parent.parent.name if vdir.parent.name == "shorts" else vdir.parent.name
    parts = [{"text": (
        f"You are the music supervisor of a large documentary YouTube channel ({channel}). Below are clips from the "
        "final mix of one video (narration + music + sound effects). For each clip you get its story role and the "
        "words spoken. Judge ONLY the music and its mix against the voice. Be strict: 10 = Netflix documentary "
        "level, 8 = a big YouTube channel, 5 = amateur, 3 = wrong. Typical failures: playful or comic songs, "
        "trailer-epic songs under a calm explanation, music too loud against the voice, music that ignores the "
        "story beat, abrupt cuts.\n\nAxes:\n" + "\n".join(f"- {k}: {v}" for k, v in AXES.items()) +
        "\n\nAnswer JSON only: {\"clips\": {\"<role>\": {\"<axis>\": int, \"note\": str}}, \"scores\": {\"<axis>\": int},"
        " \"notes\": {\"<axis>\": \"what to change, concrete\"}} where scores are your overall scores for the video.")}]
    for role, a, b in pick_clips(plan):
        f = rev / f"music-{role}.mp3"
        clip(mp4, a, b, f)
        parts.append({"text": f"\nClip '{role}' ({a:.0f}-{b:.0f} s). Words: {words_between(vdir, a, b)[:900]}"})
        parts.append({"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(f.read_bytes()).decode()}})
    try:
        res = ask(parts)
    except Exception as e:  # quota, network: the gate warns, a person listens to the clips instead
        return {"error": f"Gemini unavailable: {str(e)[:160]}"}
    scores = {k: int(res.get("scores", {}).get(k, 0)) for k in AXES}
    out = {"model": MODEL, "scores": scores, "notes": res.get("notes", {}), "clips": res.get("clips", {})}
    (rev / "music-judge.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    print(json.dumps(judge(*sys.argv[1:4]), indent=1))
