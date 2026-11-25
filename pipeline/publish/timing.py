"""Release timing (docs/21 section 7, owner request 2026-11-25): pick and check the publish time of a long video.

All channel slots are written in US Eastern time (America/New_York), because the audience we sell to is in the US and
YouTube's own advice is to publish 2-4 h before the audience's evening peak (about 17:00-21:00 ET). Writing the slots
in ET keeps them right across daylight-saving changes (a fixed UTC slot drifts one hour twice a year).

Research behind the default slots (summarized in docs/21 section 7):
- vidIQ, 40.2M US long-form uploads (2026): the upload hour barely changes 30-day views; publish 2-4 h before the
  peak. Weekend days slightly ahead, Wednesday weakest.
- Buffer, 1.8M videos (2026): late morning to midday strongest; Wednesday/Thursday weakest.
- AIR, 31,852 long-form videos of mid-size channels (2025): Friday has the highest median views; business/finance
  channels do about 30% better on weekdays than at weekends and are the niche where timing swings results most.

Gate U23 (blocking in Go live and Publish video with a schedule):
  U23a  the release falls on one of the channel's slots (ET) unless an explicit time was asked for and justified
  U23b  at least `min_lead_h` hours away, so HD processing and the copyright check finish before release
  U23c  not on a US low-attention holiday (Thanksgiving, Christmas Eve/Day, New Year's Eve/Day, July 4)
  U23d  at least `min_gap_h` hours from any other release on the same channel (two videos never split one audience)
  U23e  the video finished uploading at least `min_after_upload_h` hours before the release (checks have time)
When `--when auto`, Go live takes the first slot that passes every U23 check.
"""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:  # Windows without the tzdata package: fall back to US rules computed here
    ET = None

ROOT = Path(__file__).resolve().parents[2]
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DEFAULTS = {"min_lead_h": 2, "min_gap_h": 48, "min_after_upload_h": 3}


def _nth_weekday(y, m, wd, n):
    d = date(y, m, 1)
    d += timedelta(days=(wd - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _et_offset(dt_utc):
    """UTC offset of US Eastern time at this instant (DST: 2nd Sun of March 07:00 UTC to 1st Sun of Nov 06:00 UTC)."""
    if ET is not None:
        return dt_utc.astimezone(ET).utcoffset()
    y = dt_utc.year
    start = datetime.combine(_nth_weekday(y, 3, 6, 2), datetime.min.time(), timezone.utc) + timedelta(hours=7)
    end = datetime.combine(_nth_weekday(y, 11, 6, 1), datetime.min.time(), timezone.utc) + timedelta(hours=6)
    return timedelta(hours=-4) if start <= dt_utc < end else timedelta(hours=-5)


def to_et(dt_utc):
    return dt_utc + _et_offset(dt_utc)


def et_label(dt_utc):
    e = to_et(dt_utc)
    return f"{WEEKDAYS[e.weekday()]} {e:%Y-%m-%d %H:%M} ET"


def et_to_utc(d, hh, mm):
    """A wall-clock time in ET on date d, as UTC."""
    guess = datetime(d.year, d.month, d.day, hh, mm, tzinfo=timezone.utc) + timedelta(hours=5)
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=timezone.utc) - _et_offset(guess)


def us_holidays(y):
    thanks = _nth_weekday(y, 11, 3, 4)
    return {thanks: "Thanksgiving", date(y, 12, 24): "Christmas Eve", date(y, 12, 25): "Christmas Day",
            date(y, 12, 31): "New Year's Eve", date(y, 1, 1): "New Year's Day", date(y, 7, 4): "Independence Day"}


def slots_of(up):
    """Channel slots as (weekday, hh, mm) in ET. seo.yaml upload.slots_et; old slots_utc entries are converted."""
    out = []
    for s in up.get("slots_et", []):
        d, hm = s.split()
        hh, mm = map(int, hm.split(":"))
        out.append((d, hh, mm))
    return out


def channel_dir(vdir):
    return Path(vdir).resolve().parent


def other_releases(vdir):
    """Release times (UTC) already set for the channel's other videos (published.json publish_at or released_at)."""
    out = []
    for p in channel_dir(vdir).glob("*/published.json"):
        if p.parent.resolve() == Path(vdir).resolve():
            continue
        try:
            r = json.loads(p.read_text())
        except Exception:
            continue
        t = r.get("publish_at") or (r.get("released_at") if r.get("privacy") == "public" else "")
        if t:
            out.append((p.parent.name, datetime.fromisoformat(t.replace("Z", "+00:00"))))
    return out


def problems_for(when, vdir, up, now, rec=None, explicit=False):
    """Every U23 problem with releasing this video at `when` (UTC). Empty list = pass."""
    cfg = {**DEFAULTS, **(up.get("timing") or {})}
    e = to_et(when)
    out = []
    slots = slots_of(up)
    on_slot = any(WEEKDAYS[e.weekday()] == d and (e.hour, e.minute) == (hh, mm) for d, hh, mm in slots)
    if not on_slot and not explicit:
        out.append(f"U23a {et_label(when)} is not a channel slot ({', '.join(f'{d} {hh:02d}:{mm:02d} ET' for d, hh, mm in slots)})")
    if when - now < timedelta(hours=cfg["min_lead_h"]):
        out.append(f"U23b release must be >= {cfg['min_lead_h']} h away (HD processing, copyright check)")
    hol = us_holidays(e.year).get(e.date())
    if hol:
        out.append(f"U23c {e.date()} is {hol} in the US: low attention, move to the next slot")
    for name, t in other_releases(vdir):
        if abs((t - when).total_seconds()) < cfg["min_gap_h"] * 3600:
            out.append(f"U23d {name} releases {et_label(t)}, less than {cfg['min_gap_h']} h apart")
    up_at = (rec or {}).get("uploaded_at")
    if up_at and when - datetime.fromisoformat(up_at) < timedelta(hours=cfg["min_after_upload_h"]):
        out.append(f"U23e uploaded {up_at}: release must be >= {cfg['min_after_upload_h']} h after upload")
    return out


def best_slot(vdir, up, now, rec=None, weeks=6):
    """First channel slot from now that passes every U23 check, or (None, reasons) if none in `weeks` weeks."""
    slots = slots_of(up)
    cands = []
    for k in range(weeks * 7 + 1):
        d = (to_et(now) + timedelta(days=k)).date()
        for wd, hh, mm in slots:
            if WEEKDAYS[d.weekday()] == wd:
                cands.append(et_to_utc(d, hh, mm))
    seen = []
    for c in sorted(cands):
        if c <= now:
            continue
        p = problems_for(c, vdir, up, now, rec)
        if not p:
            return c, seen
        seen.append(f"{et_label(c)} skipped: {'; '.join(p)}")
    return None, seen
