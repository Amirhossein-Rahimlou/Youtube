"""License policy for a monetized YouTube channel. Every asset in a video passes check() or the video fails review.

Allowed: public domain, CC0, CC BY, CC BY-SA (attribution in description), Pixabay, Pexels, Unsplash,
NASA, LOC "no known restrictions", Mixkit free license (SFX), incompetech CC BY music, OFL fonts (npm),
our own generated graphics. Blocked: any NC or ND license, unknown or missing license, fair-use-only
media (news broadcasts, film clips, other YouTubers), AI images of real people or events.
"""
import re

BLOCK = [r"\bNC\b", r"\bND\b", r"non-?commercial", r"no ?deriv", r"all rights reserved", r"fair use", r"^$", r"unknown"]
ALLOW = [
    (r"public domain|^pd\b|pd-|cc0|no known restrictions|public domain mark", "public-domain", False),
    (r"copyrighted free use", "free-use", True),
    (r"^cc[ -]by[ -]sa", "cc-by-sa", True),
    (r"^cc[ -]by\b", "cc-by", True),
    (r"pixabay", "pixabay", False),
    (r"pexels", "pexels", False),
    (r"unsplash", "unsplash", False),
    (r"mixkit", "mixkit", False),
    (r"incompetech|kevin macleod", "cc-by", True),
    (r"sil open font|ofl", "ofl", False),
    (r"^own$|original graphic", "own", False),
    (r"elevenlabs paid", "voice-commercial", False),
]


def classify(license_name: str):
    """Returns (ok, family, attribution_required, reason)."""
    s = (license_name or "").strip()
    for pat in BLOCK:
        if re.search(pat, s, re.I):
            return False, "blocked", False, f"blocked license: '{s or 'missing'}'"
    for pat, fam, attr in ALLOW:
        if re.search(pat, s, re.I):
            return True, fam, attr, "ok"
    return False, "unknown", False, f"license not on allowlist: '{s}'"


def check(asset: dict):
    """Asset lock entry -> list of problems (empty = legal to use)."""
    problems = []
    ok, fam, attr, why = classify(asset.get("license", ""))
    if not ok:
        problems.append(why)
    if not asset.get("page") and fam not in ("own", "ofl"):
        problems.append("no source page URL (license cannot be verified)")
    if attr and not asset.get("author"):
        problems.append("attribution required but author missing")
    if asset.get("kind") == "logo" and not asset.get("nominative", True):
        problems.append("logo used in a way that implies endorsement")
    if asset.get("ai_generated") and asset.get("depicts_real"):
        problems.append("AI-generated image of a real person/event is not allowed")
    return problems


def credit_line(asset: dict) -> str:
    _, fam, attr, _ = classify(asset.get("license", ""))
    if fam in ("own", "ofl"):
        return ""
    if fam in ("pixabay", "pexels", "unsplash") or not attr:
        # No attribution required; one summary line is added to the credits instead of a line per clip.
        return ""
    title = asset.get("title") or asset.get("key")
    if len(title) > 80 or title.count(",") > 3:  # stock keyword lists are not titles
        title = asset.get("key")
    lic = asset.get("license")
    return f'"{title}" by {asset.get("author") or "Unknown"}, {lic}' + (f' ({asset["license_url"]})' if asset.get("license_url") else "") + f' - {asset.get("page")}'
