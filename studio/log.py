"""Structured logging: one JSON object per line on stderr and in studio/data/logs/studio.log.

Values that look like secrets (keys in the environment that end with KEY, TOKEN or SECRET) are masked.
"""
import json
import logging
import os
import sys
import time
from logging.handlers import RotatingFileHandler


def _secret_values():
    out = []
    for k, v in os.environ.items():
        if v and len(v) >= 8 and any(k.upper().endswith(s) for s in ("KEY", "TOKEN", "SECRET", "PASSWORD")):
            out.append(v.strip())
    return out


def redact(text):
    s = str(text)
    for v in _secret_values():
        if v in s:
            s = s.replace(v, "***")
    return s


class JsonFormatter(logging.Formatter):
    def format(self, record):
        d = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + "Z",
             "level": record.levelname.lower(), "log": record.name, "msg": redact(record.getMessage())}
        for k, v in getattr(record, "fields", {}).items():
            d[k] = v if isinstance(v, (int, float, bool)) or v is None else redact(v)
        if record.exc_info:
            d["error"] = redact(self.formatException(record.exc_info))
        return json.dumps(d, ensure_ascii=False)


_configured = False


def setup(log_dir=None, level="INFO"):
    global _configured
    if _configured:
        return
    root = logging.getLogger("studio")
    root.setLevel(level)
    h = logging.StreamHandler(sys.stderr)
    h.setFormatter(JsonFormatter())
    root.addHandler(h)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
        fh = RotatingFileHandler(os.path.join(log_dir, "studio.log"), maxBytes=10_000_000, backupCount=5, encoding="utf-8")
        fh.setFormatter(JsonFormatter())
        root.addHandler(fh)
    _configured = True


def get(name):
    return logging.getLogger("studio." + name)


def event(logger, msg, level=logging.INFO, **fields):
    logger.log(level, msg, extra={"fields": fields})
