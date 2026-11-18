"""Voice audition: the same paragraph in several free, commercially licensed voices, so the owner can pick by ear.

Usage: python pipeline/voice/samples.py <engine> <out dir> [<video dir>]
  engine kokoro      Kokoro-82M (Apache-2.0), several preset voices, CPU
  engine chatterbox  Chatterbox (MIT, Resemble AI), default voice at three expression levels, CPU (slow)
The text is the first section of the video's script.md (default: video 001, the cold open).
Each sample is written as <out dir>/<engine>-<voice>.mp3.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from generate import parse_script  # noqa: E402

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


if __name__ == "__main__":
    engine, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    text = text_of(sys.argv[3] if len(sys.argv) > 3 else "videos/economics/001-qvc-bankruptcy")
    (out / "text.txt").write_text(text, encoding="utf-8")
    {"kokoro": kokoro, "chatterbox": chatterbox}[engine](text, out)
