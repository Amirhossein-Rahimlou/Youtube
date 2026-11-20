"""Apply channel SEO settings (description, keywords, country, banner, playlists).

Usage: python3 pipeline/channel/apply_channel_seo.py channels/economics/seo.yaml [--dry-run]
Needs YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN.
The refresh token must include the youtube.force-ssl scope (see docs/02).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import yaml

API = "https://www.googleapis.com/youtube/v3"
WRITE_SCOPES = {
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
}


def http(method, url, body=None, headers=None, raw=None):
    headers = dict(headers or {})
    data = raw
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    # Image uploads (banner, watermark) go over the runner's slow home uplink:
    # give them a long timeout and retry dropped writes.
    timeout = 600 if data and len(data) > 100_000 else 60
    for attempt in range(4):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read()
                return json.loads(text) if text else {}
        except urllib.error.HTTPError as e:
            sys.exit(f"{method} {url.split('?')[0]} failed: {e.code} {e.read().decode()[:500]}")
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            if attempt == 3:
                raise
            print(f"{method} {url.split('?')[0]}: {e}; retry {attempt + 1}/3", flush=True)
            time.sleep(30 * (attempt + 1))


def access_token():
    body = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"].strip(),
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"].strip(),
        "grant_type": "refresh_token",
    }).encode()
    tok = http("POST", "https://oauth2.googleapis.com/token", raw=body,
               headers={"Content-Type": "application/x-www-form-urlencoded"})
    scopes = set(tok.get("scope", "").split())
    if not scopes & WRITE_SCOPES:
        sys.exit("Refresh token lacks youtube.force-ssl scope. "
                 "Create a new refresh token with docs/02 step 8, then update the "
                 "YOUTUBE_REFRESH_TOKEN secret.")
    return tok["access_token"]


def keyword_string(words):
    parts = [f'"{w}"' if " " in w else w for w in words]
    text = " ".join(parts)
    if len(text) > 500:
        sys.exit(f"Keywords are {len(text)} chars; limit is 500.")
    return text


def main():
    cfg_path = sys.argv[1]
    dry = "--dry-run" in sys.argv
    cfg = yaml.safe_load(open(cfg_path))
    if len(cfg["description"]) > 1000:
        sys.exit(f"Description is {len(cfg['description'])} chars; limit is 1000.")
    keywords = keyword_string(cfg["keywords"])
    print(f"Description: {len(cfg['description'])} chars. Keywords: {len(keywords)} chars.")
    if dry:
        print("Dry run: config is valid. Nothing changed.")
        return

    h = {"Authorization": f"Bearer {access_token()}"}

    ch = http("GET", f"{API}/channels?part=brandingSettings&mine=true", headers=h)["items"][0]
    branding = ch.get("brandingSettings", {})
    channel = branding.setdefault("channel", {})
    channel.update({
        "description": cfg["description"],
        "keywords": keywords,
        "country": cfg["country"],
        "defaultLanguage": cfg["default_language"],
    })

    banner = cfg.get("banner")
    if banner and os.path.exists(banner):
        with open(banner, "rb") as f:
            up = http("POST", "https://www.googleapis.com/upload/youtube/v3/channelBanners/insert",
                      raw=f.read(), headers={**h, "Content-Type": "image/png"})
        branding.setdefault("image", {})["bannerExternalUrl"] = up["url"]
        print("Banner uploaded.")

    http("PUT", f"{API}/channels?part=brandingSettings", headers=h,
         body={"id": ch["id"], "brandingSettings": branding})
    print(f"Channel {ch['id']}: description, keywords, country, language set.")

    if "made_for_kids" in cfg:
        status = http("GET", f"{API}/channels?part=status&mine=true", headers=h)["items"][0]["status"]
        status["selfDeclaredMadeForKids"] = bool(cfg["made_for_kids"])
        http("PUT", f"{API}/channels?part=status", headers=h, body={"id": ch["id"], "status": status})
        print(f"Made for kids: {cfg['made_for_kids']}")

    wm = cfg.get("watermark")
    if wm and os.path.exists(wm):
        boundary = "pricedinwatermark"
        meta = json.dumps({"timing": {"type": "offsetFromStart", "offsetMs": 0}, "position": {"type": "corner", "cornerPosition": "topRight"}})
        with open(wm, "rb") as f:
            img = f.read()
        raw = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
               f"--{boundary}\r\nContent-Type: image/png\r\n\r\n").encode() + img + f"\r\n--{boundary}--".encode()
        http("POST", f"https://www.googleapis.com/upload/youtube/v3/watermarks/set?channelId={ch['id']}&uploadType=multipart",
             raw=raw, headers={**h, "Content-Type": f"multipart/related; boundary={boundary}"})
        print("Watermark set (subscribe button on every video).")

    existing = {}
    page = ""
    while True:
        res = http("GET", f"{API}/playlists?part=snippet,status&mine=true&maxResults=50{page}", headers=h)
        for p in res.get("items", []):
            existing[p["snippet"]["title"]] = p
        if "nextPageToken" not in res:
            break
        page = f"&pageToken={res['nextPageToken']}"

    for pl in cfg.get("playlists", []):
        snippet = {"title": pl["title"], "description": pl["description"],
                   "defaultLanguage": cfg["default_language"]}
        body = {"snippet": snippet, "status": {"privacyStatus": "public"}}
        if pl["title"] in existing:
            body["id"] = existing[pl["title"]]["id"]
            http("PUT", f"{API}/playlists?part=snippet,status", headers=h, body=body)
            print(f"Playlist updated: {pl['title']}")
        else:
            new = http("POST", f"{API}/playlists?part=snippet,status", headers=h, body=body)
            print(f"Playlist created: {pl['title']} id={new['id']}")


if __name__ == "__main__":
    main()
