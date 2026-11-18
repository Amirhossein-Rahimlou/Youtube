"""Generate the voice-over for one video (Kokoro-82M on the runner, or ElevenLabs).

The provider comes from channels/<channel>/channel.yaml `voice.provider`:
  kokoro      free, Apache-2.0 (commercial use allowed), runs on CPU; voice.voice_name is a Kokoro voice id
              such as am_michael or bm_george; voice.speed (default 1.0). Word timings come from Kokoro itself.
  elevenlabs  needs ELEVENLABS_API_KEY; commercial only on a paid plan (voice_license: commercial).
timeline.json records the provider and the licence of THIS narration, and gate G4d reads it from there, so a
video voiced on a free ElevenLabs plan stays non-commercial even after the channel changes provider.

Usage: python3 pipeline/voice/generate.py videos/economics/001-qvc-bankruptcy [--pace-only]
--pace-only re-applies pacing to an existing build without calling ElevenLabs.

Reads <video>/script.md and channels/<channel>/channel.yaml.
Writes into <video>/build/:
  narration.mp3   full voice-over
  timeline.json   sections, cues and per-word start/end times in seconds
"""
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

MODEL_ID = "eleven_multilingual_v2"
SECTION_GAP = 0.6  # seconds of silence between sections
# Long videos must pass 8:00 so YouTube allows mid-roll ads. Short narration is slowed
# (pitch kept) up to MAX_SLOWDOWN to reach MIN_SECONDS, at no extra ElevenLabs cost.
MIN_SECONDS = 492
MAX_SLOWDOWN = 0.90
VOICE_SETTINGS = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0, "use_speaker_boost": True}


def parse_script(text):
    """Split script.md into sections of narration paragraphs and visual cues."""
    body = text.split("\n---\n", 1)[1]
    sections = []
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("## "):
            sections.append({"title": line[3:].strip(), "items": []})
        elif line.startswith("[") and line.endswith("]"):
            sections[-1]["items"].append({"type": "cue", "text": line[1:-1]})
        else:
            sections[-1]["items"].append({"type": "say", "text": line})
    return sections


def voice_cfg(video_dir):
    import yaml
    cfg = yaml.safe_load((Path("channels") / video_dir.parent.name / "channel.yaml").read_text())
    v = cfg.get("voice", {})
    return {"provider": v.get("provider", "elevenlabs"), "voice_id": v.get("voice_id"), "voice_name": v.get("voice_name"),
            "speed": float(v.get("speed", 1.0)), "lang": v.get("lang", "a"), "license": cfg.get("voice_license", "non-commercial")}


KOKORO = {}


def tts_kokoro(cfg, text, part):
    """Kokoro-82M: returns the section length and its word timings (relative to the part)."""
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    pipe = KOKORO.get(cfg["lang"]) or KOKORO.setdefault(cfg["lang"], KPipeline(lang_code=cfg["lang"], repo_id="hexgrad/Kokoro-82M"))
    audio, words, t0 = [], [], 0.0
    for r in pipe(text, voice=cfg["voice_name"], speed=cfg["speed"], split_pattern=r"\n+"):
        a = r.audio.numpy() if hasattr(r.audio, "numpy") else np.asarray(r.audio)
        for tk in (r.tokens or []):
            if tk.start_ts is None or tk.end_ts is None or not tk.text.strip():
                continue
            if words and not words[-1]["ws"] and not tk.text[0].isalnum():  # punctuation sticks to the word before
                words[-1]["w"] += tk.text
                continue
            words.append({"w": tk.text, "s": round(t0 + tk.start_ts, 3), "e": round(t0 + tk.end_ts, 3), "ws": bool(tk.whitespace)})
        audio.append(a)
        t0 += len(a) / 24000
    wav = part.with_suffix(".wav")
    sf.write(wav, np.concatenate(audio), 24000)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-ar", "44100", "-ac", "1", "-b:a", "128k", str(part)], check=True)
    # Merge tokens that Kokoro split inside a word ("U" "." "S" "."): a word ends where whitespace follows.
    merged = []
    for w in words:
        if merged and not merged[-1]["ws"]:
            merged[-1].update(w=merged[-1]["w"] + w["w"], e=w["e"], ws=w["ws"])
        else:
            merged.append(dict(w))
    return [{"w": w["w"], "s": w["s"], "e": w["e"]} for w in merged]


def tts(voice_id, text, prev_text, next_text):
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps?output_format=mp3_44100_128"
    body = json.dumps({
        "text": text,
        "model_id": MODEL_ID,
        "voice_settings": VOICE_SETTINGS,
        "previous_text": prev_text or None,
        "next_text": next_text or None,
    }).encode()
    req = urllib.request.Request(url, data=body, headers={
        "xi-api-key": os.environ["ELEVENLABS_API_KEY"],
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read())


def words_from_alignment(al, offset):
    """Group character timings into words with absolute times."""
    words, cur, start, end = [], "", None, None
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                words.append({"w": cur, "s": round(start + offset, 3), "e": round(end + offset, 3)})
            cur, start = "", None
            continue
        if start is None:
            start = s
        cur += ch
        end = e
    if cur:
        words.append({"w": cur, "s": round(start + offset, 3), "e": round(end + offset, 3)})
    return words


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "default=nw=1:nk=1", str(path)])
    return float(out)


def main():
    video_dir = Path(sys.argv[1])
    if "--pace-only" in sys.argv:
        pace(video_dir / "build")
        return
    build = video_dir / "build"
    build.mkdir(exist_ok=True)
    sections = parse_script((video_dir / "script.md").read_text())
    cfg = voice_cfg(video_dir)
    voice_id = cfg["voice_id"] if cfg["provider"] == "elevenlabs" else cfg["voice_name"]
    texts = [" ".join(i["text"] for i in s["items"] if i["type"] == "say") for s in sections]
    total_chars = sum(len(t) for t in texts)
    print(f"{len(sections)} sections, {total_chars} characters, {cfg['provider']} voice {voice_id}")

    tmp = Path(tempfile.mkdtemp())
    silence = tmp / "gap.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", str(SECTION_GAP), "-b:a", "128k", str(silence)], check=True)
    parts, offset, timeline = [], 0.0, []
    for i, (sec, text) in enumerate(zip(sections, texts)):
        part = tmp / f"s{i:02d}.mp3"
        if cfg["provider"] == "kokoro":
            words = [{"w": w["w"], "s": round(w["s"] + offset, 3), "e": round(w["e"] + offset, 3)} for w in tts_kokoro(cfg, text, part)]
        else:
            res = tts(voice_id, text, texts[i - 1] if i else "", texts[i + 1] if i + 1 < len(texts) else "")
            part.write_bytes(base64.b64decode(res["audio_base64"]))
            words = words_from_alignment(res["alignment"], offset)
        dur = duration(part)
        timeline.append({"title": sec["title"], "start": round(offset, 3), "end": round(offset + dur, 3),
                         "items": sec["items"], "words": words})
        print(f"  {sec['title']}: {dur:.1f}s")
        parts += [part, silence]
        offset += dur + SECTION_GAP

    listfile = tmp / "list.txt"
    listfile.write_text("".join(f"file '{p}'\n" for p in parts[:-1]))
    out = build / "narration.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listfile),
                    "-c:a", "libmp3lame", "-b:a", "128k", str(out)], check=True)
    total = duration(out)
    lic = "commercial" if cfg["provider"] == "kokoro" else cfg["license"]  # Kokoro-82M is Apache-2.0
    data = {"duration": round(total, 3), "provider": cfg["provider"], "model": "Kokoro-82M" if cfg["provider"] == "kokoro" else MODEL_ID,
            "voice_id": voice_id, "voice_license": lic, "tempo": 1.0, "sections": timeline}
    (build / "timeline.json").write_text(json.dumps(data, indent=1))
    pace(build)


def pace(build):
    """Slow the narration so the video passes MIN_SECONDS; rescale every timing. Idempotent."""
    tl_path = build / "timeline.json"
    data = json.loads(tl_path.read_text())
    raw = data["duration"] * data.get("tempo", 1.0)  # duration at normal speed
    tempo = 1.0
    if raw < MIN_SECONDS:
        tempo = max(MAX_SLOWDOWN, raw / MIN_SECONDS)
    if abs(tempo - data.get("tempo", 1.0)) > 1e-4:
        mp3 = build / "narration.mp3"
        src = build / "narration.raw.mp3"
        if not src.exists():
            mp3.rename(src)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-filter:a", f"atempo={tempo:.4f}",
                        "-c:a", "libmp3lame", "-b:a", "128k", str(mp3)], check=True)
        k = data.get("tempo", 1.0) / tempo
        for sec in data["sections"]:
            sec["start"] = round(sec["start"] * k, 3)
            sec["end"] = round(sec["end"] * k, 3)
            for w in sec["words"]:
                w["s"] = round(w["s"] * k, 3)
                w["e"] = round(w["e"] * k, 3)
        data["tempo"] = round(tempo, 4)
        data["duration"] = round(duration(mp3), 3)
        tl_path.write_text(json.dumps(data, indent=1))
    write_srt(build / "captions.srt", [w for sec in data["sections"] for w in sec["words"]])
    print(f"Done: {data['duration'] / 60:.2f} min at tempo {data.get('tempo', 1.0)}")


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(path, words, per_line=8):
    """Caption file for YouTube: lines of up to 8 words, split early at sentence ends."""
    lines, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= per_line or w["w"].endswith((".", "?", "!")):
            lines.append(cur)
            cur = []
    if cur:
        lines.append(cur)
    out = []
    for i, ln in enumerate(lines, 1):
        out.append(f"{i}\n{srt_time(ln[0]['s'])} --> {srt_time(ln[-1]['e'])}\n{' '.join(x['w'] for x in ln)}\n")
    path.write_text("\n".join(out))


if __name__ == "__main__":
    main()
