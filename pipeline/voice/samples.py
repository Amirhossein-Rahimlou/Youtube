"""Voice audition: the same paragraph in several free, commercially licensed voices, so the owner can pick by ear.

Usage: python pipeline/voice/samples.py <engine> <out dir> [<video dir>]
  engine kokoro      Kokoro-82M (Apache-2.0), several preset voices, CPU
  engine chatterbox  Chatterbox (MIT, Resemble AI), default voice at three expression levels, CPU (slow)
  engine chatterbox-clone  Chatterbox voice cloning: one character per reference clip in REFERENCES. The clips are
                     our own Kokoro-82M renders (Apache-2.0), so no real person's voice is copied
  engine gemini      Gemini TTS (free tier, GEMINI_API_KEY), several prebuilt voices, with a narrator style prompt
The text is the first section of the video's script.md (default: video 001, the cold open).
Each sample is written as <out dir>/<engine>-<voice>.mp3.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from generate import parse_script  # noqa: E402

REFERENCES = ["am_michael", "am_fenrir", "am_echo", "bm_george", "af_heart", "bf_emma"]
GEMINI_MODEL = "gemini-2.5-flash-preview-tts"  # the pro TTS model has no free-tier quota (429, 2026-11-18)
GEMINI_VOICES = ["Charon", "Orus", "Algenib", "Sadaltager", "Iapetus", "Fenrir", "Kore", "Gacrux"]
GEMINI_STYLE = ("Read this as the narrator of a gripping documentary: calm, confident, low and clear, "
                "with natural pauses and a hint of suspense. Do not read this instruction aloud.")
# A run can audition other voices or another delivery (Voice samples inputs `voices`, `style`).
import os as _os  # noqa: E402
if _os.environ.get("GEMINI_VOICES", "").strip():
    GEMINI_VOICES = _os.environ["GEMINI_VOICES"].split()
if _os.environ.get("GEMINI_STYLE", "").strip():
    GEMINI_STYLE = _os.environ["GEMINI_STYLE"].strip() + " Do not read this instruction aloud."
KOKORO_VOICES = ["am_michael", "am_fenrir", "am_puck", "am_echo", "bm_george", "bm_fable", "af_heart", "bf_emma"]


def text_of(vdir):
    s = parse_script((Path(vdir) / "script.md").read_text(encoding="utf-8"))
    return " ".join(i["text"] for i in s[0]["items"] if i["type"] == "say")


def to_mp3(wav, mp3):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-ar", "44100", "-ac", "1", "-b:a", "128k", str(mp3)], check=True)
    Path(wav).unlink()
    print("wrote", mp3, flush=True)


def kokoro(text, out):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    pipes = {}
    for v in KOKORO_VOICES:
        lang = "b" if v.startswith("b") else "a"
        pipe = pipes.get(lang) or pipes.setdefault(lang, KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M"))
        audio = [r.audio.numpy() for r in pipe(text, voice=v, speed=1.0)]
        wav = out / f"kokoro-{v}.wav"
        sf.write(wav, np.concatenate(audio), 24000)
        to_mp3(wav, out / f"kokoro-{v}.mp3")


def chatterbox(text, out):
    import re
    import torch
    import torchaudio as ta
    from chatterbox.tts import ChatterboxTTS
    model = ChatterboxTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")
    sents = [s for s in re.split(r"(?<=[.?!])\s+", text) if s]
    for name, ex, cfg in (("calm", 0.35, 0.5), ("story", 0.5, 0.4), ("intense", 0.7, 0.3)):
        parts = []
        for s in sents:
            parts += [model.generate(s, exaggeration=ex, cfg_weight=cfg), torch.zeros(1, int(model.sr * 0.25))]
        wav = out / f"chatterbox-{name}.wav"
        ta.save(str(wav), torch.cat(parts, dim=1), model.sr)
        to_mp3(wav, out / f"chatterbox-{name}.mp3")


def chatterbox_clone(text, out):
    import re
    import torch
    import torchaudio as ta
    from chatterbox.tts import ChatterboxTTS
    model = ChatterboxTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")
    sents = [s for s in re.split(r"(?<=[.?!])\s+", text) if s]
    for v in REFERENCES:
        src = out / f"kokoro-{v}.mp3"
        if not src.exists():
            print("skip, no reference", src, flush=True)
            continue
        ref = out / f"ref-{v}.wav"  # first 12 s of the Kokoro clip, mono 24 kHz
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-t", "12", "-ar", "24000", "-ac", "1", str(ref)], check=True)
        parts = []
        for s in sents:
            wav = model.generate(s, audio_prompt_path=str(ref), exaggeration=0.5, cfg_weight=0.4)
            parts += [wav, torch.zeros(1, int(model.sr * 0.25))]
        ref.unlink()
        wav = out / f"chatterbox-as-{v}.wav"
        ta.save(str(wav), torch.cat(parts, dim=1), model.sr)
        to_mp3(wav, out / f"chatterbox-as-{v}.mp3")


def gemini(text, out):
    import base64
    import json
    import os
    import time
    import urllib.error
    import urllib.request
    key = os.environ["GEMINI_API_KEY"].strip()  # a pasted secret often ends with a newline
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    for v in GEMINI_VOICES:
        body = {"contents": [{"parts": [{"text": GEMINI_STYLE + "\n\n" + text}]}],
                "generationConfig": {"responseModalities": ["AUDIO"],
                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v}}}}}
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
        data = None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=300) as r:
                    data = json.load(r)
                break
            except urllib.error.HTTPError as e:
                print(v, "HTTP", e.code, e.read()[:300], flush=True)
                if e.code not in (429, 500, 503):
                    break
                time.sleep(60)
            except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
                # The runner's VPN drops connections now and then (RemoteDisconnected): wait and try again.
                print(v, "network", repr(e)[:200], flush=True)
                time.sleep(30)
        if data is None:
            print("skip", v, flush=True)  # one voice failing never costs the others
            continue
        pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        raw = out / f"gemini-{v}.pcm"
        raw.write_bytes(pcm)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(raw),
                        "-ar", "44100", "-b:a", "128k", str(out / f"gemini-{v}.mp3")], check=True)
        raw.unlink()
        print("wrote", out / f"gemini-{v}.mp3", flush=True)
        time.sleep(25)  # free tier: about 3 requests a minute


if __name__ == "__main__":
    engine, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    text = text_of(sys.argv[3] if len(sys.argv) > 3 else "videos/economics/001-qvc-bankruptcy")
    (out / "text.txt").write_text(text, encoding="utf-8")
    {"kokoro": kokoro, "chatterbox": chatterbox, "chatterbox-clone": chatterbox_clone, "gemini": gemini}[engine](text, out)
