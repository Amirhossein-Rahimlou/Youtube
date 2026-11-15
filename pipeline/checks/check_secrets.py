"""Verify every pipeline secret works. Prints results, never secret values."""
import json
import os
import sys
import urllib.parse
import urllib.request


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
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
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    token = http("https://oauth2.googleapis.com/token", data=body)
    print(f"Google OAuth OK. Scopes: {token.get('scope')}")
    h = {"Authorization": f"Bearer {token['access_token']}"}
    ch = http("https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true", headers=h)
    for item in ch.get("items", []):
        s = item["snippet"]
        print(f"YouTube channel: {s['title']} ({s.get('customUrl')}) id={item['id']} "
              f"subscribers={item['statistics'].get('subscriberCount')}")
    if not ch.get("items"):
        return "token works but no channel found; re-authorize and pick the Priced In channel"
    return None


failed = False
for name, fn in [("ElevenLabs", check_elevenlabs), ("YouTube", check_youtube)]:
    try:
        err = fn()
    except Exception as e:  # report and continue with the next service
        err = f"{type(e).__name__}: {e}"
    if err:
        failed = True
        print(f"{name} FAILED: {err}")
sys.exit(1 if failed else 0)
