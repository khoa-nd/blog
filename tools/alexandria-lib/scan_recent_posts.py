#!/usr/bin/env python3
"""Scan laureates' own blogs/RSS feeds to record their most recent post date.

Pure Python 3 stdlib — safe to run weekly in GitHub Actions with zero pip installs.
Preserves prior verified dates on transient fetch failures so outages never wipe data.
"""
from __future__ import annotations

import concurrent.futures
import datetime as dt
import email.utils
import html as html_mod
import json
import re
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = ROOT / "tools" / "alexandria-lib" / "laureates.json"
OUT_FILE = ROOT / "lists" / "data" / "recent-posts.json"

UA = "ModernAlexandriaLib/1.0 (RSS feed reader; +https://nguyendangkhoa.info/lists/the-modern-alexandria-lib.html)"
TIMEOUT = 14
TODAY = dt.date.today()
MAX_DATE = TODAY + dt.timedelta(days=2)
MIN_DATE = dt.date(1995, 1, 1)

# Shared multi-author aggregator feeds must NOT be credited to one laureate's own blog.
SHARED_FEED_SUBSTRINGS = (
    "project-syndicate.org/rss/section/",
    "polymathprojects",
    "proofsandprompts.com",
)

# Only treat these domains as "their own blog" when falling back to HTML heuristics.
SKIP_HTML_HOSTS = {
    "nobelprize.org", "abelprize.no", "wikipedia.org", "archive.org",
    "doi.org", "dl.acm.org", "arxiv.org", "edge.org", "kavliprize.org",
    "sciencehistory.org", "amazon.com", "books.google.com", "goodreads.com",
    "quora.com", "linkedin.com", "threads.net", "twitter.com", "x.com",
    "youtube.com", "scholar.google.com", "ideas.repec.org", "promarket.org",
    "voxeu.org", "inference-review.com", "theguardian.com", "nytimes.com",
    "nybooks.com", "scmp.com", "quantamagazine.org", "physicstoday.aip.org",
    "pubs.acs.org", "americanscientist.org", "aeaweb.org", "hoover.org",
    "project-syndicate.org", "celebratio.org", "gwern.net", "fermatslibrary.com",
}

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

SSL_CTX = ssl.create_default_context()


def fetch_url(url: str, accept: str = "*/*") -> tuple[bytes | None, dict[str, str]]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=SSL_CTX) as resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            # Cap read at 3 MB to avoid huge archives stalling the worker
            data = resp.read(3_000_000)
            return data, headers
    except Exception:
        return None, {}


def valid_date(d: dt.date | None) -> dt.date | None:
    if d is None:
        return None
    if d < MIN_DATE or d > MAX_DATE:
        return None
    return d


def parse_date_str(s: str) -> dt.date | None:
    if not s:
        return None
    s = s.strip()
    # RFC 2822 (RSS pubDate)
    try:
        parsed = email.utils.parsedate_to_datetime(s)
        if parsed:
            return valid_date(parsed.date())
    except Exception:
        pass
    # ISO 8601 (use (?!\d) so '2026-12-28T05:57:00Z' matches cleanly)
    m = re.search(r"(?<!\d)(199\d|20[0-2]\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?!\d)", s)
    if m:
        try:
            return valid_date(dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
        except ValueError:
            pass
    # "Month DD, YYYY" or "Month DD YYYY"
    m = re.search(
        r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2}),?\s+(199\d|20[0-2]\d)\b",
        s,
        re.I,
    )
    if m:
        try:
            return valid_date(dt.date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2))))
        except (ValueError, KeyError):
            pass
    # "DD Month YYYY"
    m = re.search(
        r"\b(\d{1,2})\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(199\d|20[0-2]\d)\b",
        s,
        re.I,
    )
    if m:
        try:
            return valid_date(dt.date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))))
        except (ValueError, KeyError):
            pass
    return None


def local_tag(tag: str) -> str:
    return tag.split("}", 1)[-1].lower() if "}" in tag else tag.lower()


def clean_title(t: str) -> str:
    t = html_mod.unescape(re.sub(r"<[^>]+>", "", t or "")).strip()
    t = re.sub(r"\s+", " ", t)
    return t[:140]


def parse_feed(xml_bytes: bytes, feed_url: str) -> dict | None:
    try:
        # Strip leading BOM / whitespace
        txt = xml_bytes.lstrip(b"\xef\xbb\xbf \t\r\n")
        root = ET.fromstring(txt)
    except Exception:
        return None

    candidates = []
    for elem in root.iter():
        tag = local_tag(elem.tag)
        if tag not in ("item", "entry"):
            continue
        title = ""
        link = ""
        date_obj = None
        for child in elem:
            ctag = local_tag(child.tag)
            if ctag == "title" and not title:
                title = clean_title("".join(child.itertext()))
            elif ctag == "link" and not link:
                href = child.attrib.get("href")
                rel = child.attrib.get("rel", "alternate")
                if href and rel in ("alternate", ""):
                    link = href.strip()
                elif (child.text or "").strip().startswith("http"):
                    link = child.text.strip()
            elif ctag in ("pubdate", "published", "date"):
                d = parse_date_str("".join(child.itertext()))
                if d and (date_obj is None or d > date_obj):
                    date_obj = d
            elif ctag == "updated" and date_obj is None:
                d = parse_date_str("".join(child.itertext()))
                if d:
                    date_obj = d
        if date_obj:
            if link and not link.startswith("http"):
                link = urllib.parse.urljoin(feed_url, link)
            candidates.append({
                "date": date_obj.isoformat(),
                "title": title,
                "url": link or feed_url,
                "source": "rss",
                "feed_url": feed_url,
            })

    if not candidates:
        return None
    candidates.sort(key=lambda c: c["date"], reverse=True)
    return candidates[0]


def discover_feed_url(html_text: str, page_url: str) -> str | None:
    for m in re.finditer(r"<link\b[^>]+>", html_text, re.I):
        tag = m.group(0)
        if re.search(r'type=["\']application/(rss|atom)\+xml["\']', tag, re.I):
            if re.search(r'comments', tag, re.I):
                continue
            hm = re.search(r'href=["\']([^"\']+)["\']', tag, re.I)
            if hm:
                return urllib.parse.urljoin(page_url, html_mod.unescape(hm.group(1)))
    return None


def is_own_feed_url(url: str) -> bool:
    low = url.lower()
    return not any(s in low for s in SHARED_FEED_SUBSTRINGS)


def is_microblog_url(url: str) -> bool:
    low = url.lower()
    return any(s in low for s in ("mathstodon.xyz", "mastodon.", "threads.net", "bsky.app"))


def is_own_blog_host(url: str) -> bool:
    host = urllib.parse.urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if any(host == s or host.endswith("." + s) for s in SKIP_HTML_HOSTS):
        return False
    return bool(host)


def extract_latest_html_date(html_text: str, page_url: str) -> dict | None:
    """Conservative HTML date extraction for non-RSS personal blogs."""
    # Prefer semantic <time datetime="..."> tags
    dates = []
    for m in re.finditer(r'<time\b[^>]*datetime=["\']([^"\']+)["\']', html_text, re.I):
        d = parse_date_str(m.group(1))
        if d:
            dates.append(d)

    # Also check meta article:published_time / datePublished
    for m in re.finditer(
        r'(?:article:published_time|datePublished|dc\.date)["\'][^>]*content=["\']([^"\']+)["\']',
        html_text,
        re.I,
    ):
        d = parse_date_str(m.group(1))
        if d:
            dates.append(d)

    # Specific safe patterns on minimalist academic sites
    if not dates:
        host = urllib.parse.urlparse(page_url).netloc.lower()
        # Strip HTML tags & scripts/styles so footer copyrights don't confuse
        stripped = re.sub(r"<(script|style|footer)\b.*?</\1>", " ", html_text, flags=re.I | re.S)
        stripped = re.sub(r"<[^>]+>", " ", stripped)
        stripped = re.sub(r"\s+", " ", stripped)
        if any(h in host for h in ("paulromer.net", "incompleteideas.net", "cs.stanford.edu", "dubochet.ch", "franxfiction.com", "laurentlafforgue.org", "michel.talagrand.net", "dam.brown.edu", "larspeterhansen.org", "powerandconsequences.com", "brookings.edu", "famafrench.dimensional.com", "heckmanequation.org", "doherty.edu.au")):
            for m in re.finditer(
                r"\b(?:(199\d|20[0-2]\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])|"
                r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2}),?\s+(199\d|20[0-2]\d)|"
                r"(\d{1,2})\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(199\d|20[0-2]\d))\b",
                stripped[:25000],
                re.I,
            ):
                d = parse_date_str(m.group(0))
                if d:
                    dates.append(d)

    if not dates:
        return None
    best = max(dates)
    return {
        "date": best.isoformat(),
        "title": "",
        "url": page_url,
        "source": "html",
    }


def scan_one(record: dict) -> tuple[str, dict | None]:
    rid = record["id"]
    # Only scan living laureates for "recent personal blog posts"
    if record.get("death_year") is not None:
        return rid, None

    best: dict | None = None

    # 1. Explicit personal RSS / Atom feeds (skip shared multi-author feeds; prefer full blog over microblog)
    personal_feeds = [f["url"] for f in record.get("rss", []) if is_own_feed_url(f["url"])]
    # Include Simon Johnson's personal Substack if present in links
    for lnk in record.get("links", []):
        lu = lnk["url"]
        if ".substack.com" in lu.lower():
            host = urllib.parse.urlparse(lu).netloc
            sf = f"https://{host}/feed"
            if sf not in personal_feeds:
                personal_feeds.append(sf)
    # Sort so full blog feeds are evaluated before microblog feeds
    personal_feeds.sort(key=lambda u: 1 if is_microblog_url(u) else 0)

    for furl in personal_feeds:
        data, _ = fetch_url(furl, accept="application/rss+xml, application/atom+xml, application/xml, text/xml, */*")
        if data:
            parsed = parse_feed(data, furl)
            if parsed:
                # Prefer full blog feed date over microblog unless we have no blog date
                if best is None:
                    best = parsed
                elif is_microblog_url(best.get("feed_url", "")) and not is_microblog_url(furl):
                    best = parsed
                elif not is_microblog_url(furl) and parsed["date"] > best["date"]:
                    best = parsed

    # 2. If no RSS hit yet, check own-blog HTML links for autodiscovered feeds or explicit dates
    if best is None and record.get("status_key") in ("active", "periodic", "occasional", "dormant"):
        own_links = [l["url"] for l in record.get("links", []) if is_own_blog_host(l["url"])]
        for url in own_links[:2]:
            data, headers = fetch_url(url, accept="text/html,application/xhtml+xml,*/*")
            if not data:
                continue
            html_text = data.decode("utf-8", errors="ignore")
            # Try autodiscovered RSS first
            alt = discover_feed_url(html_text, url)
            if alt:
                fdata, _ = fetch_url(alt, accept="application/rss+xml, application/atom+xml, application/xml, text/xml, */*")
                if fdata:
                    parsed = parse_feed(fdata, alt)
                    if parsed and (best is None or parsed["date"] > best["date"]):
                        best = parsed
                        continue
            # Conservative HTML date fallback
            hd = extract_latest_html_date(html_text, url)
            if hd and (best is None or hd["date"] > best["date"]):
                best = hd
            # Special case: Paul Romer archive / Knuth news
            if "paulromer.net" in url and best is None:
                adata, _ = fetch_url("https://paulromer.net/archive/")
                if adata:
                    ahd = extract_latest_html_date(adata.decode("utf-8", errors="ignore"), "https://paulromer.net/archive/")
                    if ahd:
                        best = ahd
            if "cs.stanford.edu/~knuth" in url and best is None:
                kdata, _ = fetch_url("https://www-cs-faculty.stanford.edu/~knuth/news.html")
                if kdata:
                    khd = extract_latest_html_date(kdata.decode("utf-8", errors="ignore"), "https://www-cs-faculty.stanford.edu/~knuth/news.html")
                    if khd:
                        best = khd
            # Special case: HTTP Last-Modified for static essay blogs (only Sutton / Lampson / Talagrand)
            if best is None and any(h in url for h in ("incompleteideas.net", "bwlampson.site", "michel.talagrand.net")):
                lm = parse_date_str(headers.get("last-modified", ""))
                if lm:
                    best = {
                        "date": lm.isoformat(),
                        "title": "",
                        "url": url,
                        "source": "http-last-modified",
                    }

    return rid, best


def main():
    laureates = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    prior = {}
    if OUT_FILE.exists():
        try:
            prior = json.loads(OUT_FILE.read_text(encoding="utf-8")).get("posts", {})
        except Exception:
            prior = {}

    results = dict(prior)
    fresh_hits = 0
    living = [r for r in laureates if r.get("death_year") is None]
    print(f"Scanning {len(living)} living laureates (out of {len(laureates)} total)...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for rid, found in ex.map(scan_one, living):
            if found:
                prev = results.get(rid)
                # Keep newer verified date (or upgrade non-rss source to rss if same/newer)
                if not prev or found["date"] > prev["date"] or (
                    found["date"] == prev["date"] and found.get("source") == "rss" and prev.get("source") != "rss"
                ):
                    results[rid] = found
                fresh_hits += 1

    # Remove any entries for newly deceased laureates
    living_ids = {r["id"] for r in living}
    results = {k: v for k, v in results.items() if k in living_ids}

    payload = {
        "scanned_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count_with_dates": len(results),
        "posts": dict(sorted(results.items(), key=lambda kv: kv[1]["date"], reverse=True)),
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Done! {len(results)} laureates have verified recent-post dates ({fresh_hits} fetched live this run).")
    for k, v in list(payload["posts"].items())[:15]:
        print(f"  {v['date']} | {k:28s} | {v['source']:18s} | {v['title'][:55]}")


if __name__ == "__main__":
    main()
