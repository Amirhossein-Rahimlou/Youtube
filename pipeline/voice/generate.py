"""Generate the voice-over for one video with ElevenLabs.

Usage: python3 pipeline/voice/generate.py videos/economics/001-qvc-bankruptcy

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


def read_voice_id(video_dir):
    channel = video_dir.parent.name
    cfg = Path("channels") / channel / "channel.yaml"
    m = re.search(r"^\s*voice_id:\s*(\S+)", cfg.read_text(), re.M)
    return m.group(1)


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
    build = video_dir / "build"
    build.mkdir(exist_ok=True)
    sections = parse_script((video_dir / "script.md").read_text())
    voice_id = read_voice_id(video_dir)
    texts = [" ".join(i["text"] for i in s["items"] if i["type"] == "say") for s in sections]
    total_chars = sum(len(t) for t in texts)
    print(f"{len(sections)} sections, {total_chars} characters, voice {voice_id}")

    tmp = Path(tempfile.mkdtemp())
    silence = tmp / "gap.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", str(SECTION_GAP), "-b:a", "128k", str(silence)], check=True)
    parts, offset, timeline = [], 0.0, []
    for i, (sec, text) in enumerate(zip(sections, texts)):
        res = tts(voice_id, text, texts[i - 1] if i else "", texts[i + 1] if i + 1 < len(texts) else "")
        part = tmp / f"s{i:02d}.mp3"
        part.write_bytes(base64.b64decode(res["audio_base64"]))
        dur = duration(part)
        words = words_from_alignment(res["alignment"], offset)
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
    (build / "timeline.json").write_text(json.dumps(
        {"duration": round(total, 3), "model": MODEL_ID, "voice_id": voice_id, "sections": timeline}, indent=1))
    write_srt(build / "captions.srt", [w for sec in timeline for w in sec["words"]])
    print(f"Done: {out} {total / 60:.2f} min")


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
