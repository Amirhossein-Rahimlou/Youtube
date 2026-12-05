"""Channel profiles. One folder per channel, channels/<id>/, is the source of truth (git-versioned):

  channel.yaml      identity, language, audience, voice, style, rules, edit profile, and the `studio:` block below
  seo.yaml          SEO strategy (channel description, keywords)
  competitors.yaml  competitor list used by research.py
  shorts.yaml       Shorts formats
  brand/            visual identity (logo, banner)

`studio:` block (all optional; defaults in DEFAULT_STUDIO):
  active, cadence (e.g. [long, short]), max_per_day, auto_publish, human_gates, topic_seeds, strategy

Isolation: every agent gets a ChannelContext built from ONE channel folder; it has no handle on other channels'
files. Content folders must be under videos/<channel>/, topics are unique per channel, and a check refuses any
path that points into another channel.
"""
import time
from pathlib import Path

import yaml

from studio.config import ROOT
from studio.db import j, unj

DEFAULT_STUDIO = {
    "active": True,
    "cadence": None,               # None = studio.yaml scheduler.default_cadence
    "max_per_day": 1,
    "auto_publish": False,         # public release without the owner: off by default
    "human_gates": ["topic", "script", "final"],
    "topic_seeds": [],
    "strategy": "",
    "voice_requests_per_day": 15,  # Gemini TTS free tier
}


class IsolationError(Exception):
    pass


def _yaml(p):
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None


def load_profile(cid, root=ROOT):
    d = root / "channels" / cid
    ch = _yaml(d / "channel.yaml")
    if ch is None:
        raise KeyError(f"no channels/{cid}/channel.yaml")
    st = dict(DEFAULT_STUDIO)
    st.update(ch.get("studio") or {})
    seo = _yaml(d / "seo.yaml") or {}
    comp = _yaml(d / "competitors.yaml") or {}
    history = sorted(p.name for p in (root / "videos" / cid).glob("[0-9][0-9][0-9]-*") if p.is_dir())
    shorts = sorted(p.name for p in (root / "videos" / cid / "shorts").glob("[0-9][0-9][0-9]-*") if p.is_dir())
    return {
        "id": cid, "name": ch.get("name", cid), "handle": ch.get("handle"), "channel_id": ch.get("channel_id"),
        "language": ch.get("language", "en"), "niche": ch.get("niche", ""), "audience": ch.get("audience", ""),
        "rpm_points": ch.get("rpm_points"), "format": ch.get("format", {}), "theme": ch.get("theme"),
        "voice": {k: v for k, v in (ch.get("voice") or {}).items() if "key" not in k.lower()},
        "style": ch.get("style", {}), "rules": ch.get("rules", []), "edit": ch.get("edit", {}),
        "seo": {"keywords": seo.get("keywords", []), "country": seo.get("country"), "default_language": seo.get("default_language")},
        "competitors": [c if isinstance(c, str) else (c.get("name") or c.get("handle") or c.get("id"))
                        for c in (comp.get("competitors") or comp.get("channels") or [])][:30],
        "brand": sorted(p.name for p in (d / "brand").glob("*")) if (d / "brand").exists() else [],
        "history": {"long": history, "shorts": shorts},
        "studio": st,
    }


def discover(root=ROOT):
    return sorted(p.parent.name for p in (root / "channels").glob("*/channel.yaml"))


def sync(db, root=ROOT):
    """Copy every channel folder's profile into the database (read model for the dashboard and scheduler)."""
    ids = discover(root)
    for cid in ids:
        prof = load_profile(cid, root)
        db.execute("INSERT INTO channels(id, name, profile, active, updated_at) VALUES(?,?,?,?,?) "
                   "ON CONFLICT(id) DO UPDATE SET name=excluded.name, profile=excluded.profile, active=excluded.active, updated_at=excluded.updated_at",
                   (cid, prof["name"], j(prof), int(bool(prof["studio"]["active"])), time.time()))
    return ids


def get(db, cid):
    r = db.one("SELECT profile FROM channels WHERE id=?", (cid,))
    if not r:
        raise KeyError(cid)
    return unj(r["profile"])


def active(db):
    return [unj(r["profile"]) for r in db.query("SELECT profile FROM channels WHERE active=1 ORDER BY id")]


def set_studio(cid, key, value, root=ROOT):
    """Change one `studio:` setting in channels/<cid>/channel.yaml, keeping the rest of the file (and comments)."""
    allowed = set(DEFAULT_STUDIO)
    if key not in allowed:
        raise ValueError(f"{key} is not a studio channel setting ({', '.join(sorted(allowed))})")
    p = root / "channels" / cid / "channel.yaml"
    text = p.read_text(encoding="utf-8")
    data = yaml.safe_load(text) or {}
    block = dict(data.get("studio") or {})
    block[key] = value
    new_block = yaml.safe_dump({"studio": block}, sort_keys=False, allow_unicode=True)
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("studio:")), None)
    if start is None:
        text = text.rstrip("\n") + "\n\n" + new_block
    else:
        end = start + 1
        while end < len(lines) and (lines[end].startswith((" ", "\t")) or not lines[end].strip()):
            end += 1
        text = "\n".join(lines[:start] + new_block.rstrip("\n").splitlines() + lines[end:]) + "\n"
    p.write_text(text, encoding="utf-8")


class ChannelContext:
    """Everything an agent may see about one channel, and the only paths it may write."""

    def __init__(self, profile, root=ROOT):
        self.p, self.root = profile, Path(root)
        self.id = profile["id"]

    @property
    def videos(self):
        return self.root / "videos" / self.id

    def check_path(self, path):
        rel = Path(path).resolve().relative_to(self.root.resolve()).as_posix() if Path(path).is_absolute() else Path(path).as_posix()
        allowed = (f"videos/{self.id}/", f"research/topics/", f"research/channel/{self.id}/", f"channels/{self.id}/")
        if not rel.startswith(allowed):
            raise IsolationError(f"{rel} is outside channel {self.id}")
        if rel.startswith("videos/") and rel.split("/")[1] != self.id:
            raise IsolationError(f"{rel} belongs to another channel")
        return rel

    def next_video_dir(self, slug, fmt="long"):
        base = self.videos / "shorts" if fmt == "short" else self.videos
        nums = [int(p.name[:3]) for p in base.glob("[0-9][0-9][0-9]-*")] if base.exists() else []
        d = base / f"{max(nums, default=0) + 1:03d}-{slug}"
        self.check_path(d.relative_to(self.root))
        return d

    def brief(self):
        """Compact context for prompts: only what the model needs (fewer tokens, no cross-channel data)."""
        p = self.p
        return (f"Channel: {p['name']} ({p['language']}). Niche: {p['niche']}. Audience: {p['audience']}. "
                f"Tone: {p['style'].get('tone', '')}. Rules: {'; '.join(p['rules'][:6])}. "
                f"Strategy: {p['studio'].get('strategy', '')}").strip()
