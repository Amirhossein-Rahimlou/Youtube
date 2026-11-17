"""Search adapters for every allowed asset source, with license data kept on each result.

Each adapter returns candidates:
  {key, source, media: image|video|logo|audio, url, thumb, page, title, author,
   license, license_url, attribution_required, width, height, duration}
The license policy lives in licenses.py; this module only reports what the source says.
Order of preference ("find before generate") is set by the caller, not here.
"""
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "PricedInPipeline/2.0 (https://github.com/Amirhossein-Rahimlou/Youtube; education channel asset search) python-urllib"


_last = {}


def get_bytes(url, headers=None, timeout=30, tries=5):
    """GET with per-host throttling and backoff on 429/5xx (Wikimedia rate-limits bursts)."""
    host = urllib.parse.urlparse(url).netloc
    gap = 1.2 if "wikimedia" in host else 0.25
    for k in range(tries):
        wait = _last.get(host, 0) + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and k < tries - 1:
                time.sleep(min(30, int(e.headers.get("Retry-After") or 0) or 5 * 2 ** k))
                continue
            raise
        except (TimeoutError, ConnectionError, http.client.HTTPException, urllib.error.URLError):
            if k < tries - 1:
                time.sleep(3 * (k + 1))
                continue
            raise


def get_json(url, headers=None, timeout=30):
    return json.loads(get_bytes(url, headers, timeout))


def q(params):
    return urllib.parse.urlencode(params)


def strip_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def cand(source, key, media, url, page, *, thumb=None, title="", author="", license="", license_url="",
         attribution_required=True, width=0, height=0, duration=0.0):
    return {"key": f"{source}:{key}", "source": source, "media": media, "url": url, "thumb": thumb or url,
            "page": page, "title": title, "author": author or "Unknown", "license": license,
            "license_url": license_url, "attribution_required": attribution_required,
            "width": width or 0, "height": height or 0, "duration": duration or 0.0}


# ---------------- real subjects (people, companies, places, logos, documents) ----------------

def commons(query, media="image", limit=20):
    """Wikimedia Commons. media: image (photos), logo (drawings/SVG), video."""
    ftype = {"image": "bitmap", "logo": "drawing", "video": "video"}[media]
    data = get_json("https://commons.wikimedia.org/w/api.php?" + q({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": limit,
        "gsrsearch": f"{query} filetype:{ftype}", "prop": "imageinfo",
        "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 1920}))
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        val = lambda k: strip_html((meta.get(k) or {}).get("value", ""))
        lic = val("LicenseShortName")
        out.append(cand("commons", p["pageid"], media, info.get("thumburl") if media != "video" else info.get("url"),
                        info.get("descriptionurl", ""), thumb=info.get("thumburl") or info.get("url"),
                        title=p.get("title", "").replace("File:", ""), author=val("Artist"), license=lic,
                        license_url=val("LicenseUrl"),
                        attribution_required=val("AttributionRequired").lower() != "false",
                        width=info.get("width"), height=info.get("height"), duration=float(info.get("duration") or 0)))
    return out


def openverse(query, media="image", limit=20):
    data = get_json("https://api.openverse.org/v1/images/?" + q({
        "q": query, "license_type": "commercial,modification", "page_size": limit}))
    out = []
    for r in data.get("results", []):
        lic = (r.get("license") or "").lower()
        name = "CC0" if lic == "cc0" else ("Public Domain Mark" if lic == "pdm" else f"CC {lic.upper()} {r.get('license_version') or ''}".strip())
        out.append(cand("openverse", r["id"], media, r["url"], r.get("foreign_landing_url", ""), thumb=r.get("thumbnail") or r["url"],
                        title=r.get("title", ""), author=r.get("creator", ""), license=name, license_url=r.get("license_url", ""),
                        attribution_required=lic not in ("cc0", "pdm"), width=r.get("width"), height=r.get("height")))
    return out


def loc(query, media="image", limit=20):
    """Library of Congress photos. Kept only when rights say no known restrictions / public domain."""
    data = get_json("https://www.loc.gov/photos/?" + q({"q": query, "fo": "json", "c": limit}), timeout=90)
    out = []
    for r in data.get("results", []):
        rights = " ".join(r.get("rights_advisory", []) if isinstance(r.get("rights_advisory"), list) else [str(r.get("rights_advisory") or "")])
        if not re.search(r"no known restrictions|public domain", rights, re.I):
            continue
        imgs = [u for u in r.get("image_url", []) if u.endswith(".jpg")]
        if not imgs:
            continue
        big = re.sub(r"#.*$", "", imgs[-1])
        out.append(cand("loc", r.get("id", big).rstrip("/").split("/")[-1], media, big, r.get("id", ""), thumb=re.sub(r"#.*$", "", imgs[0]),
                        title=r.get("title", ""), author="Library of Congress", license="No known restrictions (LOC)",
                        license_url="https://www.loc.gov/legal/", attribution_required=False))
    return out


def archive_video(query, media="video", limit=10):
    """Internet Archive moving images, public domain only."""
    s = get_json("https://archive.org/advancedsearch.php?" + q({
        "q": f"({query}) AND mediatype:movies AND licenseurl:*publicdomain*", "fl[]": "identifier", "rows": limit, "output": "json"}))
    out = []
    for doc in (s.get("response") or {}).get("docs", []):
        ident = doc["identifier"]
        try:
            meta = get_json(f"https://archive.org/metadata/{ident}")
        except Exception:
            continue
        files = [f for f in meta.get("files", []) if f.get("name", "").lower().endswith(".mp4") and int(f.get("size", 0) or 0) < 800_000_000]
        if not files:
            continue
        f = max(files, key=lambda f: int(f.get("height", 0) or 0))
        url = f"https://archive.org/download/{ident}/{urllib.parse.quote(f['name'])}"
        out.append(cand("archive", ident, "video", url, f"https://archive.org/details/{ident}",
                        thumb=f"https://archive.org/services/img/{ident}", title=(meta.get("metadata") or {}).get("title", ident),
                        author="Internet Archive", license="Public Domain", license_url=(meta.get("metadata") or {}).get("licenseurl", ""),
                        attribution_required=False, width=int(f.get("width", 0) or 0), height=int(f.get("height", 0) or 0),
                        duration=float(f.get("length", 0) or 0)))
    return out


def nasa(query, media="image", limit=15):
    data = get_json("https://images-api.nasa.gov/search?" + q({"q": query, "media_type": "image"}))
    out = []
    for it in (data.get("collection") or {}).get("items", [])[:limit]:
        d = (it.get("data") or [{}])[0]
        nid = d.get("nasa_id")
        if not nid:
            continue
        e = urllib.parse.quote(nid)
        out.append(cand("nasa", nid, "image", f"https://images-assets.nasa.gov/image/{e}/{e}~large.jpg",
                        f"https://images.nasa.gov/details/{nid}", thumb=f"https://images-assets.nasa.gov/image/{e}/{e}~thumb.jpg",
                        title=d.get("title", ""), author="NASA", license="Public Domain (NASA)",
                        license_url="https://www.nasa.gov/nasa-brand-center/images-and-media/", attribution_required=False))
    return out


# ---------------- stock (generic context shots) ----------------

def pixabay(query, media="video", limit=20):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    if media == "video":
        data = get_json("https://pixabay.com/api/videos/?" + q({"key": key, "q": query[:100], "per_page": limit, "safesearch": "true"}))
        out = []
        for h in data.get("hits", []):
            v = h.get("videos", {})
            f = v.get("large") if (v.get("large") or {}).get("width", 0) >= 1920 else v.get("medium")
            if not f or not f.get("url"):
                continue
            out.append(cand("pixabay", h["id"], "video", f["url"], h.get("pageURL", ""), thumb=(v.get("small") or {}).get("thumbnail") or f.get("thumbnail"),
                            title=h.get("tags", ""), author=h.get("user", ""), license="Pixabay Content License",
                            license_url="https://pixabay.com/service/license-summary/", attribution_required=False,
                            width=f.get("width"), height=f.get("height"), duration=h.get("duration", 0)))
        return out
    data = get_json("https://pixabay.com/api/?" + q({"key": key, "q": query[:100], "image_type": "photo", "min_width": 1600, "per_page": limit, "safesearch": "true"}))
    return [cand("pixabay", f"img{h['id']}", "image", h["largeImageURL"], h.get("pageURL", ""), thumb=h.get("webformatURL"),
                 title=h.get("tags", ""), author=h.get("user", ""), license="Pixabay Content License",
                 license_url="https://pixabay.com/service/license-summary/", attribution_required=False,
                 width=h.get("imageWidth"), height=h.get("imageHeight")) for h in data.get("hits", [])]


def pexels(query, media="video", limit=20):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    if media == "video":
        data = get_json("https://api.pexels.com/videos/search?" + q({"query": query, "orientation": "landscape", "per_page": limit}), {"Authorization": key})
        out = []
        for v in data.get("videos", []):
            files = sorted([f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 1920], key=lambda f: f["width"])
            if not files:
                continue
            out.append(cand("pexels", v["id"], "video", files[0]["link"], v.get("url", ""), thumb=v.get("image"),
                            author=(v.get("user") or {}).get("name", ""), license="Pexels License", license_url="https://www.pexels.com/license/",
                            attribution_required=False, width=files[0]["width"], height=files[0]["height"], duration=v.get("duration", 0)))
        return out
    data = get_json("https://api.pexels.com/v1/search?" + q({"query": query, "orientation": "landscape", "per_page": limit}), {"Authorization": key})
    return [cand("pexels", f"img{p['id']}", "image", p["src"]["large2x"], p.get("url", ""), thumb=p["src"]["medium"],
                 title=p.get("alt", ""), author=p.get("photographer", ""), license="Pexels License",
                 license_url="https://www.pexels.com/license/", attribution_required=False,
                 width=p.get("width"), height=p.get("height")) for p in data.get("photos", [])]


# media -> adapters, in "real subject first" order.
ADAPTERS = {
    "image": [commons, openverse, loc, nasa, pixabay, pexels],
    "logo": [commons],
    "video": [pixabay, pexels],  # archive_video only when a need asks for it (sources: ["archive_video"])
}
BY_NAME = {f.__name__: f for f in [commons, openverse, loc, archive_video, nasa, pixabay, pexels]}
