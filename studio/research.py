"""Research fetcher: gets facts from the web WITHOUT any AI service, and hands plain text to local models.

Sources (all free, no key): Wikipedia (MediaWiki API: search + plain-text extracts), Google News RSS (headlines and
dates for "what is new"), and any URL the owner or a sources.md lists (HTML reduced to text).
YouTube demand/competition comes from the existing pipeline/research/research.py (YouTube Data API) as a worker
task. Every response is cached in the database; in fully_offline mode only the cache is read.
"""
import hashlib
import html
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = "StudioResearch/1.0 (+https://www.mediawiki.org/wiki/API:Etiquette)"
TTL = {"wiki": 14 * 86400, "news": 6 * 3600, "url": 30 * 86400}


class Offline(Exception):
    pass


class Research:
    def __init__(self, db, settings):
        self.db, self.settings = db, settings

    def _get(self, url, kind):
        key = hashlib.sha256(url.encode()).hexdigest()
        row = self.db.one("SELECT body, fetched_at FROM research_cache WHERE key=?", (key,))
        offline = self.settings.get("ai.mode") == "fully_offline"
        if row and (offline or time.time() - row["fetched_at"] < TTL[kind]):
            return row["body"]
        if offline:
            raise Offline(f"fully_offline mode and {url} is not cached")
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read(3_000_000).decode("utf-8", errors="replace")
        self.db.execute("INSERT OR REPLACE INTO research_cache(key, url, body, fetched_at) VALUES(?,?,?,?)", (key, url, body, time.time()))
        return body

    def wiki_search(self, query, n=5, lang="en"):
        q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": query, "srlimit": n, "format": "json"})
        d = json.loads(self._get(f"https://{lang}.wikipedia.org/w/api.php?{q}", "wiki"))
        return [{"title": s["title"], "snippet": html.unescape(re.sub(r"<[^>]+>", "", s.get("snippet", "")))} for s in d.get("query", {}).get("search", [])]

    def wiki_text(self, title, lang="en", max_chars=20000):
        q = urllib.parse.urlencode({"action": "query", "prop": "extracts|info", "explaintext": 1, "inprop": "url",
                                    "titles": title, "format": "json", "redirects": 1})
        d = json.loads(self._get(f"https://{lang}.wikipedia.org/w/api.php?{q}", "wiki"))
        page = next(iter(d.get("query", {}).get("pages", {}).values()), {})
        return {"title": page.get("title", title), "url": page.get("fullurl", ""), "text": (page.get("extract") or "")[:max_chars]}

    def news(self, query, n=10):
        q = urllib.parse.urlencode({"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"})
        root = ET.fromstring(self._get(f"https://news.google.com/rss/search?{q}", "news"))
        out = []
        for it in root.iter("item"):
            out.append({"title": it.findtext("title"), "url": it.findtext("link"), "date": it.findtext("pubDate"),
                        "source": it.findtext("source")})
            if len(out) >= n:
                break
        return out

    def url_text(self, url, max_chars=20000):
        if not url.startswith(("http://", "https://")):
            raise ValueError("only http(s) URLs")
        return {"url": url, "text": html_to_text(self._get(url, "url"))[:max_chars]}


def html_to_text(s):
    s = re.sub(r"(?is)<(script|style|nav|footer|header|noscript|svg)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</li>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n\n", s).strip()


def chunks(text, size=3500, overlap=200):
    """Split long text for small-context models; split at paragraph breaks when possible."""
    out, i = [], 0
    while i < len(text):
        end = min(len(text), i + size)
        cut = text.rfind("\n\n", i + size // 2, end)
        if cut != -1 and end < len(text):
            end = cut
        out.append(text[i:end].strip())
        if end >= len(text):
            break
        i = max(end - overlap, i + 1)
    return [c for c in out if c]


NUM = re.compile(r"(?:\$\s?\d[\d,.]*\s?(?:billion|million|trillion|bn|m)?|\d[\d,.]*\s?(?:%|percent|billion|million|people|jobs|years))", re.I)
YEAR = re.compile(r"\b(1[89]\d\d|20\d\d)\b")


def candidate_sentences(text, limit=40):
    """Rule-based pre-filter: sentences that carry a number or a year. The model only sees these (less context)."""
    sents = re.split(r"(?<=[.!?])\s+", text)
    scored = []
    for s in sents:
        s = s.strip()
        if 40 <= len(s) <= 400 and (NUM.search(s) or YEAR.search(s)):
            scored.append((len(NUM.findall(s)) * 2 + len(YEAR.findall(s)), s))
    scored.sort(key=lambda x: -x[0])
    return [s for _, s in scored[:limit]]
