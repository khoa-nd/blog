#!/usr/bin/env python3
"""Fetch the most-liked alphaXiv papers of the last 30 days into the radar data file.

Usage:
  python3 tools/research-radar/fetch.py            # month = previous calendar month (Asia/Ho_Chi_Minh)
  python3 tools/research-radar/fetch.py 2026-11    # explicit month label

Writes content/research-radar/<month>.json. If the file already exists, its
editorial fields (headline, lede, takeaways, themes, notable) are kept and only
"papers", "window" and "fetchedAt" are refreshed. Standard library only.
"""
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request

API = "https://api.alphaxiv.org/papers/v3/feed"
PAGES, PAGE_SIZE = 3, 60  # top 180 papers by likes
LOCAL_TZ = dt.timezone(dt.timedelta(hours=7))  # Asia/Ho_Chi_Minh, no DST
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def prev_month(today):
    first = today.replace(day=1)
    last = first - dt.timedelta(days=1)
    return last.strftime("%Y-%m")


def fetch_page(n):
    q = urllib.parse.urlencode({"pageNum": n, "sort": "Likes", "pageSize": PAGE_SIZE, "interval": "30 Days"})
    req = urllib.request.Request(API + "?" + q, headers={"User-Agent": "research-radar/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["papers"]


def compact(rank, p):
    m = p.get("metrics") or {}
    upid = p.get("universal_paper_id") or p.get("canonical_id") or p["id"]
    orgs = []
    for o in p.get("organization_info") or []:
        name = o.get("name") or (o.get("organization") or {}).get("name")
        if name and name not in orgs:
            orgs.append(name)
    gh = p.get("github_url")
    return {
        "rank": rank,
        "title": " ".join((p.get("title") or "").split()),
        "url": "https://www.alphaxiv.org/abs/" + upid,
        "orgs": orgs,
        "likes": m.get("public_total_votes", m.get("total_votes", 0)),
        "views": (m.get("visits_count") or {}).get("all", 0),
        "date": (p.get("first_publication_date") or p.get("publication_date") or "")[:10],
        "blurb": " ".join((p.get("feed_description") or "").split())[:400],
        "github": gh if gh and gh != "None" else None,
    }


def main():
    month = sys.argv[1] if len(sys.argv) > 1 else prev_month(dt.datetime.now(LOCAL_TZ).date())
    raw, seen = [], set()
    for n in range(PAGES):
        for p in fetch_page(n):
            if p["id"] not in seen:
                seen.add(p["id"])
                raw.append(p)
    raw.sort(key=lambda p: -((p.get("metrics") or {}).get("public_total_votes") or 0))
    papers = [compact(i, p) for i, p in enumerate(raw, 1)]
    dates = sorted(p["date"] for p in papers if p["date"])

    path = os.path.join(ROOT, "content", "research-radar", month + ".json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {}
    if os.path.exists(path):
        with open(path) as f:
            data = json.load(f)
    data.update({
        "month": month,
        "fetchedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "https://www.alphaxiv.org/?sort=Likes&interval=30+Days",
        "window": {"from": dates[0] if dates else "", "to": dates[-1] if dates else ""},
        "papers": papers,
    })
    for k, v in (("headline", ""), ("lede", ""), ("takeaways", []), ("themes", []), ("notable", [])):
        data.setdefault(k, v)
    with open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"wrote {os.path.relpath(path, ROOT)}: {len(papers)} papers, {data['window']['from']} .. {data['window']['to']}, "
          f"{sum(p['likes'] for p in papers)} likes")


if __name__ == "__main__":
    main()
