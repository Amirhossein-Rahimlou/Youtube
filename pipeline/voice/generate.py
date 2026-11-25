"""Generate the voice-over for one video (Gemini TTS, Kokoro-82M on the runner, or ElevenLabs).

The provider comes from channels/<channel>/channel.yaml `voice.provider`:
  gemini      Gemini TTS (needs GEMINI_API_KEY; free tier about 15 requests a day, one request per section).
              voice.voice_name is a prebuilt voice such as Kore; voice.style is the delivery instruction.
              Gemini returns no timings, so faster-whisper transcribes each section and the script words are
              aligned to the transcript. Anything spoken before the first script word (a read-aloud
              instruction) is cut off.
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
import urllib.error
import urllib.request
from pathlib import Path

MODEL_ID = "eleven_multilingual_v2"
SECTION_GAP = 0.6  # seconds of silence between sections
# Long videos must pass 8:00 so YouTube allows mid-roll ads. Short narration is slowed
# (pitch kept) up to MAX_SLOWDOWN to reach MIN_SECONDS, at no extra ElevenLabs cost.
MIN_SECONDS = 492
MAX_SLOWDOWN = 0.90
VOICE_SETTINGS = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0, "use_speaker_boost": True}



def channel_of(vdir):
    """videos/<channel>/<id> or, for a Short, videos/<channel>/shorts/<id> (docs/22)."""
    vdir = Path(vdir).resolve()
    return vdir.parent.parent.name if vdir.parent.name == "shorts" else vdir.parent.name

def parse_script(text):
    """Split script.md into sections of narration paragraphs and visual cues."""
    # Header ends at the first "---" line; a script without one starts at its first "## " section.
    body = text.split("\n---\n", 1)[1] if "\n---\n" in text else text[text.find("\n## "):]
    # Cues may wrap over several lines ([... \n ...]): join each into one line. HTML comments are script markers
    # for the retention gates (<!-- stakes -->, <!-- open: id -->, docs/23) and are never read aloud.
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"\[[^\]]*\]", lambda m: " ".join(m.group(0).split()), body)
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
            # Inline [pause] before a reveal (docs/10 section 3) is never read aloud: an ellipsis makes the voice
            # stop, and the music drop comes from `reveal: true` in shots.json.
            line = re.sub(r"\s*\[pause\]\s*", "... ", line).strip()
            sections[-1]["items"].append({"type": "say", "text": line})
    return sections


def voice_cfg(video_dir):
    import yaml
    cfg = yaml.safe_load((Path("channels") / channel_of(video_dir) / "channel.yaml").read_text())
    v = cfg.get("voice", {})
    return {"provider": v.get("provider", "elevenlabs"), "voice_id": v.get("voice_id"), "voice_name": v.get("voice_name"),
            "speed": float(v.get("speed", 1.0)), "lang": v.get("lang", "a"), "license": cfg.get("voice_license", "non-commercial"),
            "model": v.get("model", "gemini-2.5-flash-preview-tts"),
            "style": short_style(video_dir) or v.get("style", "Say in a calm, confident documentary narrator voice, clear and steady, with natural pauses")}


def short_style(video_dir):
    """A Short keeps the channel's voice but may read tighter (channels/<channel>/shorts.yaml voice.style, docs/22)."""
    import yaml
    if Path(video_dir).resolve().parent.name != "shorts":
        return None
    sy = Path("channels") / channel_of(video_dir) / "shorts.yaml"
    return ((yaml.safe_load(sy.read_text()) or {}).get("voice") or {}).get("style") if sy.exists() else None


WHISPER = {}


def gemini_audio(cfg, text, wav):
    """One Gemini TTS request; writes 24 kHz mono WAV. Retries on rate limits (free tier) and dropped connections."""
    import time
    import http.client
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['model']}:generateContent"
    body = {"contents": [{"parts": [{"text": f"{cfg['style']}:\n\n{text}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": cfg["voice_name"]}}}}}
    req = urllib.request.Request(url, json.dumps(body).encode(), {
        "Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            msg = e.read()[:400]
            print("  Gemini HTTP", e.code, msg, flush=True)
            if e.code not in (429, 500, 503) or attempt == 4 or b"PerDay" in msg:
                raise
            time.sleep(65)
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError, http.client.HTTPException, json.JSONDecodeError) as e:
            # Long sections sometimes end with "Remote end closed connection" or a cut-off body (IncompleteRead); retry.
            print("  Gemini network error:", repr(e)[:200], flush=True)
            if attempt == 4:
                raise
            time.sleep(30 * (attempt + 1))
    pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    raw = wav.with_suffix(".pcm")
    raw.write_bytes(pcm)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(raw), str(wav)], check=True)
    raw.unlink()
    time.sleep(21)  # free tier: about 3 requests a minute


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def align(script_words, heard):
    """Give every script word a time from the whisper words (difflib match; gaps interpolated)."""
    import difflib
    a = [norm(w) for w in script_words]
    b = [norm(h["w"]) for h in heard]
    times = [None] * len(a)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            times[blk.a + k] = (heard[blk.b + k]["s"], heard[blk.b + k]["e"])
    known = [i for i, t in enumerate(times) if t]
    if not known:
        raise SystemExit("alignment failed: no script word heard")
    for i in range(len(a)):
        if times[i]:
            continue
        lo = max([k for k in known if k < i], default=None)
        hi = min([k for k in known if k > i], default=None)
        if lo is None:  # unheard words before the first match: spread by length between the start and that match
            t1 = times[hi][0]
            t0 = max(0.0, t1 - 0.4 * hi)
            lens = [len(w) + 2 for w in a[:hi]]
            c0 = sum(lens[:i]) / sum(lens)
            s0 = t0 + (t1 - t0) * c0
            times[i] = (s0, s0 + (t1 - t0) * lens[i] / sum(lens))
            continue
        s = times[lo][1] if lo is not None else times[hi][0]
        e = times[hi][0] if hi is not None else times[lo][1]
        n0 = lo if lo is not None else i - 1
        n1 = hi if hi is not None else i + 1
        frac0, frac1 = (i - n0) / (n1 - n0), (i - n0 + 1) / (n1 - n0)
        times[i] = (s + (e - s) * frac0 if lo is not None else s, s + (e - s) * min(frac1, 1.0))
    return [{"w": w, "s": round(t[0], 3), "e": round(max(t[1], t[0] + 0.05), 3)} for w, t in zip(script_words, times)]


def tts_gemini(cfg, text, part, retry=True):
    from faster_whisper import WhisperModel
    import hashlib
    import shutil
    wav = part.with_suffix(".wav")
    # Cache each section's audio on the runner, so a failed or repeated run never spends the daily quota twice.
    cache = Path(os.environ.get("VOICE_CACHE", "C:/yt-cache/voice"))
    key = hashlib.sha1(json.dumps([cfg["model"], cfg["voice_name"], cfg["style"], text]).encode()).hexdigest()[:16]
    hit = cache / f"gemini-{key}.wav"
    if hit.exists():
        shutil.copy(hit, wav)
        print("  cached", hit.name, flush=True)
    else:
        gemini_audio(cfg, text, wav)
        cache.mkdir(parents=True, exist_ok=True)
        shutil.copy(wav, hit)
    model = WHISPER.get("m") or WHISPER.setdefault("m", WhisperModel("small.en", device="cpu", compute_type="int8"))
    # Pass samples, not the file: faster-whisper's own decoder breaks on newer PyAV ("metadata_errors").
    import numpy as np
    import wave as wavemod
    with wavemod.open(str(wav), "rb") as wf:
        sr, ch = wf.getframerate(), wf.getnchannels()
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        pcm = pcm.reshape(-1, ch).mean(axis=1)
    if sr != 16000:
        pcm = np.interp(np.arange(0, len(pcm), sr / 16000), np.arange(len(pcm)), pcm).astype(np.float32)
    # No initial_prompt: with the section text as the prompt, whisper skipped the opening sentences (video 002).
    segs, _ = model.transcribe(pcm, word_timestamps=True, language="en", condition_on_previous_text=False, vad_filter=False)
    heard = [{"w": w.word.strip(), "s": w.start, "e": w.end} for sg in segs for w in (sg.words or [])]
    words = align(text.split(), heard)
    import difflib
    hit = sum(b.size for b in difflib.SequenceMatcher(None, [norm(w) for w in text.split()], [norm(h["w"]) for h in heard], autojunk=False).get_matching_blocks())
    print(f"  heard {hit} of {len(text.split())} script words", flush=True)
    # Gemini sometimes stops reading early (004 Part 3: 155 words in 33.5 s, 70 heard). A section that is far too
    # short for its words, or mostly unheard, is dropped from the cache and generated once more; then the run stops.
    n, secs = len(text.split()), len(pcm) / 16000
    if hit < 0.6 * n or secs < n / 3.6:
        hit_file = cache / f"gemini-{key}.wav"
        hit_file.unlink(missing_ok=True)
        if retry:
            print(f"  cut-off voice ({secs:.1f} s for {n} words, {hit} heard): generating this section again", flush=True)
            return tts_gemini(cfg, text, part, retry=False)
        raise SystemExit(f"voice cut off twice ({secs:.1f} s for {n} words): run again after the quota resets")
    # Cut anything spoken before the first script word (the model sometimes reads the instruction).
    cut = max(0.0, words[0]["s"] - 0.15) if words[0]["s"] > 1.5 else 0.0
    if cut:
        print(f"  cut {cut:.1f}s of extra speech at the start", flush=True)
        words = [{"w": w["w"], "s": round(w["s"] - cut, 3), "e": round(w["e"] - cut, 3)} for w in words]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{cut:.3f}", "-i", str(wav), "-ar", "44100", "-ac", "1",
                    "-b:a", "128k", str(part)], check=True)
    wav.unlink()
    return words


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
        if cfg["provider"] == "gemini":
            words = [{"w": w["w"], "s": round(w["s"] + offset, 3), "e": round(w["e"] + offset, 3)} for w in tts_gemini(cfg, text, part)]
        elif cfg["provider"] == "kokoro":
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
    # Kokoro-82M is Apache-2.0; Gemini API output belongs to the caller (Gemini API terms), SynthID watermarked.
    lic = "commercial" if cfg["provider"] in ("kokoro", "gemini") else cfg["license"]
    model = {"kokoro": "Kokoro-82M", "gemini": cfg["model"]}.get(cfg["provider"], MODEL_ID)
    data = {"duration": round(total, 3), "provider": cfg["provider"], "model": model,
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
