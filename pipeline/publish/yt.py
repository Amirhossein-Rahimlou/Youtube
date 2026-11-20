"""Small YouTube Data / Analytics API client shared by publish, audit and learn (stdlib only)."""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DATA = "https://www.googleapis.com/youtube/v3"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
_token = {}


def token():
    # Access tokens live 1 hour; refresh 5 minutes early so long uploads keep working.
    if "t" not in _token or time.time() > _token.get("exp", 0):
        body = urllib.parse.urlencode({
            "client_id": os.environ["YOUTUBE_CLIENT_ID"].strip(), "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
            "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"].strip(), "grant_type": "refresh_token"}).encode()
        with urllib.request.urlopen("https://oauth2.googleapis.com/token", body, timeout=30) as r:
            tok = json.load(r)
        _token["t"], _token["scopes"] = tok["access_token"], set(tok.get("scope", "").split())
        _token["exp"] = time.time() + int(tok.get("expires_in", 3600)) - 300
    return _token["t"]


def scopes():
    token()
    return _token["scopes"]


def call(method, url, body=None, raw=None, headers=None, params=None, ok404=False):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    h = {"Authorization": f"Bearer {token()}", **(headers or {})}
    data = raw
    if body is not None:
        data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            text = r.read()
            return (json.loads(text) if text else {}), r.headers
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:600]
        if ok404:
            return {"error": e.code, "message": msg}, None
        sys.exit(f"{method} {url.split('?')[0]} failed: {e.code} {msg}")


def get(path, **params):
    return call("GET", f"{DATA}/{path}", params=params)[0]


def report(**params):
    """YouTube Analytics report as a list of dicts (column name -> value). Returns [] on API error."""
    res, _ = call("GET", ANALYTICS, params={"ids": "channel==MINE", **params}, ok404=True)
    if "error" in res:
        print(f"  analytics {params.get('metrics')} / {params.get('dimensions', '-')}: {res['error']} {res['message'][:200]}")
        return []
    cols = [c["name"] for c in res.get("columnHeaders", [])]
    return [dict(zip(cols, row)) for row in res.get("rows", [])]
