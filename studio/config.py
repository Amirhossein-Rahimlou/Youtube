"""Settings: studio/config/studio.yaml, then database overrides (dashboard Settings), then environment.

Secrets are read only from the environment or from studio/.env (git-ignored). They are never written to the
database, the logs, or the dashboard responses.
"""
import copy
import json
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "studio"
DEFAULT_FILE = STUDIO / "config" / "studio.yaml"


def load_dotenv(path=STUDIO / ".env"):
    """Load KEY=VALUE lines into os.environ without overriding values that are already set."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def secret(name, default=None):
    v = os.environ.get(name)
    return v.strip() if v else default


def deep_merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def set_path(d, dotted, value):
    keys = dotted.split(".")
    cur = d
    for k in keys[:-1]:
        cur = cur.setdefault(k, {})
    cur[keys[-1]] = value
    return d


def get_path(d, dotted, default=None):
    cur = d
    for k in dotted.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


class Settings:
    """File defaults merged with database overrides. Call reload() after a Settings change."""

    def __init__(self, db=None, path=None):
        self.path = Path(path or os.environ.get("STUDIO_CONFIG", DEFAULT_FILE))
        self.db = db
        self.reload()

    def reload(self):
        self.base = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        over = {}
        if self.db is not None:
            for row in self.db.query("SELECT key, value FROM settings"):
                set_path(over, row["key"], json.loads(row["value"]))
        self.data = deep_merge(self.base, over)
        return self

    def get(self, dotted, default=None):
        return get_path(self.data, dotted, default)

    def path_setting(self, dotted):
        p = Path(self.get(dotted))
        return p if p.is_absolute() else ROOT / p

    def set(self, dotted, value):
        if self.db is None:
            raise RuntimeError("settings overrides need the database")
        if any(s in dotted.lower() for s in ("key", "token", "secret", "password")) and not dotted.endswith("_env"):
            raise ValueError("secrets are set through environment variables, not settings")
        self.db.execute("INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (dotted, json.dumps(value)))
        self.reload()

    def reset(self, dotted):
        self.db.execute("DELETE FROM settings WHERE key=?", (dotted,))
        self.reload()
