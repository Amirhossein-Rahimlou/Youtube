"""Download reference material (floor plans, maps, reports) for a 3D reconstruction and render PDFs to images.

Usage: python pipeline/research/refs.py <videoDir> <url> [<url> ...]
Writes <videoDir>/refs/<name>.(pdf|png|jpg) and, for every PDF page, <videoDir>/refs/<name>-p<N>.png (150 dpi).
These files are research only: they are never shown in the video unless their license allows it (gate G4).
Every 3D set cites the refs it was built from (docs/18, gate G13b).
"""
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (research downloader; reconstruction references)"}


def name_of(url):
    base = urllib.parse.unquote(Path(urllib.parse.urlparse(url).path).name) or "ref"
    return re.sub(r"[^A-Za-z0-9._-]+", "-", base)[:80]


def main():
    vdir, urls = Path(sys.argv[1]), sys.argv[2:]
    out = vdir / "refs"
    out.mkdir(parents=True, exist_ok=True)
    for url in urls:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                data = r.read()
        except Exception as e:  # keep going: one dead link must not lose the others
            print(f"FAILED {url}: {e}", flush=True)
            continue
        f = out / name_of(url)
        if data[:4] == b"%PDF" and f.suffix.lower() != ".pdf":
            f = f.with_suffix(".pdf")
        f.write_bytes(data)
        print(f"saved {f} ({len(data)} bytes)", flush=True)
        if data[:4] == b"%PDF":
            import fitz  # PyMuPDF
            doc = fitz.open(f)
            for i, page in enumerate(doc):
                png = out / f"{f.stem}-p{i + 1}.png"
                page.get_pixmap(dpi=150).save(png)
                print(f"  page {i + 1} -> {png}", flush=True)


if __name__ == "__main__":
    main()
