"""Gate N4 hard rules for a channel name and handle (docs/20-channel-naming.md).

Usage: python pipeline/channel/name_check.py "Channel Name" "@Handle"
Exit code 0 when every hard rule passes, 1 otherwise.
"""
import re
import sys

TREND_WORDS = {"ai", "gpt", "crypto", "viral", "shorts", "nft", "metaverse"}
CLICKBAIT_WORDS = {"shocking", "exposed", "insane", "secret", "secrets", "crazy", "unbelievable"}
HANDLE_SUFFIXES = ("", "tv", "hq", "show", "official")


def check(name: str, handle: str) -> list[tuple[str, bool, str]]:
    words = name.split()
    lower = [w.lower().strip(".,!?'") for w in words]
    h = handle.lstrip("@")
    plain = re.sub(r"[^A-Za-z0-9]", "", name).lower()
    results = [
        ("N4a", 1 <= len(words) <= 3 and len(name) <= 20, f"{len(words)} words, {len(name)} chars"),
        ("N4b", 3 <= len(h) <= 30 and re.fullmatch(r"[A-Za-z0-9._-]+", h) is not None
         and any(re.sub(r"[._-]", "", h).lower() == plain + s for s in HANDLE_SUFFIXES), f"handle {h}"),
        ("N4c", re.search(r"[0-9_-]", name) is None, "no digits or symbols in name"),
        ("N4d", not (set(lower) & TREND_WORDS), "no trend words"),
        ("N4e", not (set(lower) & CLICKBAIT_WORDS), "no clickbait words"),
    ]
    return results


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    ok = True
    for rule, passed, note in check(sys.argv[1], sys.argv[2]):
        print(f"{rule} {'PASS' if passed else 'FAIL'}  {note}")
        ok = ok and passed
    print("N4 hard rules:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
