"""Procedural textures for the design system (no third-party asset needed): newsprint paper and film grain.
Usage: python3 make_textures.py public/tex
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

out = Path(sys.argv[1] if len(sys.argv) > 1 else "public/tex")
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)

# Paper: low-frequency blotches + fibres + fine tooth, as a multiply layer (white = no change).
W, H = 1920, 1080
low = Image.fromarray((rng.random((H // 40, W // 40)) * 255).astype("uint8")).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(30))
low = np.asarray(low, dtype=np.float32) / 255
fib = rng.random((H, W)).astype(np.float32)
fib = np.asarray(Image.fromarray((fib * 255).astype("uint8")).filter(ImageFilter.BoxBlur(1)).resize((W // 3, H)).resize((W, H)), dtype=np.float32) / 255
tooth = rng.random((H, W)).astype(np.float32)
v = 1 - (0.07 * low + 0.05 * fib + 0.05 * tooth)
v = np.clip(v, 0, 1)
rgb = np.stack([v, v * 0.985, v * 0.955], -1)
Image.fromarray((rgb * 255).astype("uint8")).save(out / "paper.jpg", quality=88)

# Grain: 6 frames of mid-grey noise for an overlay blend.
for k in range(6):
    n = rng.normal(128, 38, (H // 2, W // 2)).clip(0, 255).astype("uint8")
    Image.fromarray(n).resize((W, H), Image.NEAREST).save(out / f"grain{k}.png", optimize=True)
print("textures in", out)
