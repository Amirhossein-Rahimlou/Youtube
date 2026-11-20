"""Verify every pipeline secret works. Prints results, never secret values."""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def check_elevenlabs():
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        return "ELEVENLABS_API_KEY missing"
    h = {"xi-api-key": key}
    user = http("https://api.elevenlabs.io/v1/user", headers=h)
    sub = user.get("subscription", {})
    print(f"ElevenLabs OK. Tier: {sub.get('tier')}. "
          f"Characters used: {sub.get('character_count')}/{sub.get('character_limit')}")
    voices = http("https://api.elevenlabs.io/v1/voices", headers=h)["voices"]
    for v in voices:
        if v["name"].lower().startswith("brian"):
            print(f"Voice Brian: voice_id={v['voice_id']}")
            break
    else:
        print("Voice Brian not found. Available: " + ", ".join(v["name"] for v in voices[:20]))
    return None


def check_youtube():
    names = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        return "missing: " + ", ".join(missing)
    body = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"].strip(),
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"].strip(),
        "grant_type": "refresh_token",
    }).encode()
    try:
        token = http("https://oauth2.googleapis.com/token", data=body)
    except urllib.error.HTTPError as e:
        # Google's error JSON names the cause (invalid_client = wrong client id/secret pair,
        # invalid_grant = refresh token revoked or made with another client); it never contains the secret.
        return f"token exchange HTTP {e.code}: {e.read()[:300].decode('utf-8', 'replace')}"
    print(f"Google OAuth OK. Scopes: {token.get('scope')}")
    h = {"Authorization": f"Bearer {token['access_token']}"}
    ch = http("https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true", headers=h)
    for item in ch.get("items", []):
        s = item["snippet"]
        print(f"YouTube channel: {s['title']} ({s.get('customUrl')}) id={item['id']} "
              f"subscribers={item['statistics'].get('subscriberCount')}")
    if not ch.get("items"):
        return "token works but no channel found; re-authorize and pick the channel's own account"
    want = os.environ.get("EXPECT_CHANNEL_ID")
    if want and ch["items"][0]["id"] != want:
        return f"token belongs to {ch['items'][0]['id']}, channel.yaml says {want}: re-authorize with the right account"
    scopes = token.get("scope", "")
    lack = [s for s in ("youtube.upload", "youtube.force-ssl", "yt-analytics.readonly") if s not in scopes]
    if lack:
        return "token is missing scopes: " + ", ".join(lack)
    return None


def check_gemini():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return "GEMINI_API_KEY missing"
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                 headers={"x-goog-api-key": key.strip()})
    with urllib.request.urlopen(req, timeout=30) as r:
        names = [m["name"] for m in json.load(r).get("models", [])]
    tts = [n for n in names if "tts" in n]
    print(f"Gemini OK. TTS models: {', '.join(tts) or 'none'}")
    return None if tts else "key works but no TTS model is listed"


def check_unsplash():
    key = os.environ.get("UNSPLASH_ACCESS_KEY")
    if not key:
        return "UNSPLASH_ACCESS_KEY missing (optional source)"
    d = http("https://api.unsplash.com/search/photos?query=money&per_page=1&client_id=" + key)
    print(f"Unsplash OK. Results for 'money': {d.get('total')}")
    return None


def check_pixabay():
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return "PIXABAY_API_KEY missing"
    d = http("https://pixabay.com/api/videos/?q=money&per_page=3&key=" + key)
    print(f"Pixabay OK. Videos for 'money': {d.get('totalHits')}")
    return None


def check_pexels():
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return "PEXELS_API_KEY missing (optional source)"
    d = http("https://api.pexels.com/videos/search?query=money&per_page=1", headers={"Authorization": key})
    print(f"Pexels OK. Videos for 'money': {d.get('total_results')}")
    return None


CHECKS = [("ElevenLabs", check_elevenlabs), ("YouTube", check_youtube), ("Unsplash", check_unsplash),
          ("Pixabay", check_pixabay), ("Pexels", check_pexels)]
if "--channel" in sys.argv:
    # One channel's own secrets (docs/15 2b): its YouTube token must open the channel_id in channel.yaml.
    import re
    ch_name = sys.argv[sys.argv.index("--channel") + 1].lower()
    cfg = open(f"channels/{ch_name}/channel.yaml", encoding="utf-8").read()
    m = re.search(r'^channel_id:\s*"?([A-Za-z0-9_-]*)"?', cfg, re.M)
    os.environ["EXPECT_CHANNEL_ID"] = m.group(1) if m else ""
    print(f"Channel {ch_name}: expecting id {os.environ['EXPECT_CHANNEL_ID'] or '(not set)'}")
    CHECKS = [("YouTube", check_youtube), ("Gemini", check_gemini)]
failed = False
for name, fn in CHECKS:
    try:
        err = fn()
    except Exception as e:  # report and continue with the next service
        err = f"{type(e).__name__}: {e}"
    if err and "(optional source)" in err:
        print(f"{name} skipped: {err}")
    elif err:
        failed = True
        print(f"{name} FAILED: {err}")
sys.exit(1 if failed else 0)
