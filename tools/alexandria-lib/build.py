#!/usr/bin/env python3
"""Build lists/the-modern-alexandria-lib.html from canonical JSON + recent-posts.json.

Pure Python 3 stdlib — used locally and by .github/workflows/scan-alexandria-recent.yml.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = ROOT / "tools" / "alexandria-lib" / "laureates.json"
RECENT_FILE = ROOT / "lists" / "data" / "recent-posts.json"
OUT = ROOT / "lists" / "the-modern-alexandria-lib.html"

FAMILY_LABELS = {
    "turing": "Turing",
    "fields": "Fields",
    "abel": "Abel",
    "physics": "Physics",
    "chemistry": "Chemistry",
    "medicine": "Medicine",
    "economics": "Economics",
    "peace": "Peace",
}


def norm_url(url: str) -> str:
    u = url.strip().rstrip("/")
    return re.sub(r"^https?://(www\.)?", "", u.lower())


def initials_of(name: str) -> str:
    cleaned = re.sub(r"\b(Sir|Jr\.|Sr\.|II|III|Dr\.|Prof\.)\b", "", name)
    parts = [p for p in re.split(r"[\s\-]+", cleaned.strip()) if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def render_row(r: dict, idx: int, recent_map: dict) -> str:
    name_esc = html.escape(r["name"])
    by = int(r["birth_year"])
    dy = r.get("death_year")
    lifespan = f"({by}–{dy})" if dy is not None else f"(b. {by})"
    initials = html.escape(initials_of(r["name"]))

    awards = sorted(r.get("awards", []), key=lambda a: (int(a["year"]), a["family"]))
    first_award_year = int(awards[0]["year"]) if awards else 9999
    fams = sorted(set(a["family"] for a in awards))

    recent_info = recent_map.get(r["id"])
    recent_date = (recent_info or {}).get("date") or ""

    # Portrait
    purl_raw = (r.get("portrait_url") or "").strip()
    if purl_raw:
        purl = html.escape(purl_raw, quote=True)
        portrait_html = (
            f'<div class="portrait-wrap">'
            f'<img class="portrait" src="{purl}" alt="{name_esc}" '
            f'loading="lazy" decoding="async" referrerpolicy="no-referrer" '
            f'onerror="this.style.display=\'none\';this.nextElementSibling.style.display=\'flex\';">'
            f'<div class="portrait-fallback" aria-hidden="true">{initials}</div>'
            f'</div>'
        )
    else:
        portrait_html = (
            f'<div class="portrait-wrap">'
            f'<div class="portrait-fallback" style="display:flex;" aria-hidden="true">{initials}</div>'
            f'</div>'
        )

    # Awards
    award_tags = [
        f'<span class="award-tag fam-{html.escape(a["family"])}">'
        f'{html.escape(FAMILY_LABELS.get(a["family"], a["family"].title()))} {int(a["year"])}'
        f'</span>'
        for a in awards
    ]
    awards_html = "".join(award_tags)

    # Links & RSS
    link_items = []
    for lnk in r.get("links", []):
        lurl = html.escape(lnk["url"], quote=True)
        llbl = html.escape(lnk.get("label") or urlparse(lnk["url"]).netloc)
        link_items.append(
            f'<a class="site-link" href="{lurl}" target="_blank" rel="noopener noreferrer">{llbl}</a>'
        )
    rss_items = []
    for feed in r.get("rss", []):
        furl = html.escape(feed["url"], quote=True)
        flbl = html.escape(feed.get("label") or "RSS Feed")
        rss_items.append(
            f'<span class="rss-inline">'
            f'<a class="rss-tag" href="{furl}" target="_blank" rel="noopener noreferrer">RSS</a>'
            f'<button type="button" class="copy-mini" data-copy="{furl}" title="Copy {flbl} URL" aria-label="Copy RSS URL">Copy</button>'
            f'</span>'
        )
    links_html = '<div class="links-stack">' + "".join(link_items) + "</div>"
    if rss_items:
        links_html += '<div class="rss-stack">' + "".join(rss_items) + "</div>"
    if not r.get("links") and not r.get("rss"):
        links_html = '<span class="muted small"><em>Print / institutional archive</em></span>'

    # Type / Status / Latest Post
    status_key = html.escape(r.get("status_key") or "archive")
    status_badge = html.escape(r.get("status_badge") or "Archive")
    type_label = html.escape(r.get("type") or "Essays / Archive")
    latest_html = ""
    if recent_date:
        post_url = html.escape((recent_info or {}).get("url") or "", quote=True)
        post_title = html.escape((recent_info or {}).get("title") or f"Latest detected post ({recent_date})", quote=True)
        if post_url:
            latest_html = (
                f'<div class="latest-post">'
                f'<a href="{post_url}" target="_blank" rel="noopener noreferrer" title="{post_title}">'
                f'Latest: {html.escape(recent_date)}'
                f'</a></div>'
            )
        else:
            latest_html = f'<div class="latest-post">Latest: {html.escape(recent_date)}</div>'

    status_html = (
        f'<span class="status-pill st-{status_key}">{status_badge}</span>'
        f'<div class="type-text">{type_label}</div>'
        f'{latest_html}'
    )

    # Signature writings & caveat
    sigs = r.get("sigs") or []
    sig_html = ' <span class="sig-sep">·</span> '.join(sigs) if sigs else ""
    caveats = r.get("caveats") or []
    if caveats:
        sig_html += f'<div class="row-caveat">{html.escape(" · ".join(caveats))}</div>'

    fams_attr = html.escape(" ".join(fams), quote=True)
    return (
        f'<tr class="laureate-row" data-idx="{idx}" data-birth="{by}" '
        f'data-award-year="{first_award_year}" data-recent="{html.escape(recent_date, quote=True)}" '
        f'data-awards="{fams_attr}">'
        f'<td class="col-person">{portrait_html}'
        f'<div class="person-name">{name_esc}</div>'
        f'<div class="person-years">{lifespan}</div></td>'
        f'<td class="col-awards"><div class="awards-stack">{awards_html}</div></td>'
        f'<td class="col-links">{links_html}</td>'
        f'<td class="col-meta">{status_html}</td>'
        f'<td class="col-writing">{sig_html}</td>'
        f'</tr>'
    )


def collect_opml_feeds(rows: list[dict]) -> list[tuple[str, str]]:
    seen = set()
    feeds = []
    for r in rows:
        for feed in r.get("rss", []):
            u = feed["url"]
            uk = norm_url(u)
            if uk not in seen:
                seen.add(uk)
                feeds.append((f"{r['name']} — {feed.get('label', 'RSS')}", u))
    extras = [
        ("Polymath Blog (Gowers & Tao)", "https://polymathprojects.wordpress.com/feed/rss/"),
        ("Proofs and Prompts (Hairer et al.)", "https://proofsandprompts.com/feed/"),
        ("Project Syndicate — Economics (10+ laureates)", "https://www.project-syndicate.org/rss/section/economics"),
    ]
    for title, url in extras:
        uk = norm_url(url)
        if uk not in seen:
            seen.add(uk)
            feeds.append((title, url))
    return feeds


def main():
    rows = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    recent_payload = {}
    if RECENT_FILE.exists():
        recent_payload = json.loads(RECENT_FILE.read_text(encoding="utf-8"))
    recent_map = recent_payload.get("posts", {})
    scanned_at = (recent_payload.get("scanned_at") or "2026-12-29")[:10]

    # Default sort: birth_year asc, earliest award year asc, name
    rows.sort(key=lambda r: (
        int(r["birth_year"]),
        min((int(a["year"]) for a in r.get("awards", [])), default=9999),
        r["name"].lower(),
    ))

    feeds = collect_opml_feeds(rows)
    tbody_html = "\n".join(render_row(r, i, recent_map) for i, r in enumerate(rows))
    feeds_js = ",\n      ".join(f"[{json.dumps(t)}, {json.dumps(u)}]" for t, u in feeds)
    recent_count = sum(1 for r in rows if (recent_map.get(r["id"]) or {}).get("date"))

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Modern Alexandria Lib - Nobel/Turing/Abel/Fields Blogs and Archives</title>
<meta name="description" content="A unified chronological catalog of Nobel, Turing, Abel, and Fields laureates' blogs, Substacks, memo archives, RSS feeds, and legacy essays — with portraits and lifespans.">
<link rel="canonical" href="https://nguyendangkhoa.info/lists/the-modern-alexandria-lib.html">
<meta name="author" content="Nguyễn Đăng Khoa">
<meta property="og:type" content="article">
<meta property="og:title" content="The Modern Alexandria Lib - Nobel/Turing/Abel/Fields Blogs and Archives">
<meta property="og:description" content="Unified chronological catalog of {len(rows)} Nobel, Turing, Abel, and Fields laureates' blogs, memo archives, and legacy essays.">
<meta property="og:url" content="https://nguyendangkhoa.info/lists/the-modern-alexandria-lib.html">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='4' fill='%231e416e'/><path d='M16 5l2.8 7.2L26 15l-7.2 2.8L16 25l-2.8-7.2L6 15l7.2-2.8z' fill='%23d2a957'/></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Google+Sans:ital,opsz,wght@0,17..18,400..700;1,17..18,400..700&display=swap" rel="stylesheet">
<script>
  (function() {{
    try {{
      var saved = localStorage.getItem('mal-theme');
      if (saved === 'dark' || saved === 'light') {{
        document.documentElement.setAttribute('data-theme', saved);
      }}
    }} catch (e) {{}}
  }})();
</script>
<style>
  :root {{
    color-scheme: light;
    --bg: #f6f1e6;
    --bg-raised: #fcf9f2;
    --bg-sunken: #ece3d1;
    --bg-stripe: rgba(154, 115, 41, 0.035);
    --bg-hover: rgba(30, 65, 110, 0.055);
    --bg-halo: rgba(210, 174, 102, 0.16);

    --ink: #1e1a15;
    --ink-muted: #554a3b;
    --ink-subtle: #786a56;

    --rule: #d5c8ad;
    --rule-strong: #b49d6e;

    --lapis: #1e416e;
    --lapis-hover: #142f52;
    --lapis-soft: rgba(30, 65, 110, 0.09);
    --lapis-ink: #fcf9f2;

    --gold: #9a7124;
    --gold-bright: #b68934;
    --gold-soft: rgba(154, 113, 36, 0.12);

    --rubric: #8a3a29;
    --rubric-soft: rgba(138, 58, 41, 0.1);

    --jade: #2d6a4f;
    --jade-soft: rgba(45, 106, 79, 0.11);

    --plum: #5c3a6e;
    --plum-soft: rgba(92, 58, 110, 0.11);

    --shadow-folio: 0 2px 10px rgba(38, 28, 12, 0.06), 0 18px 40px -24px rgba(38, 28, 12, 0.22);

    --font-sans: "Google Sans", system-ui, -apple-system, sans-serif;
    --font-mono: ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace;

    --maxw: 1320px;
  }}

  @media (prefers-color-scheme: dark) {{
    :root:not([data-theme="light"]) {{
      color-scheme: dark;
      --bg: #13110e;
      --bg-raised: #1a1712;
      --bg-sunken: #241f18;
      --bg-stripe: rgba(210, 169, 87, 0.03);
      --bg-hover: rgba(143, 179, 232, 0.075);
      --bg-halo: rgba(210, 169, 87, 0.11);
      --ink: #eee6d4;
      --ink-muted: #bdb096;
      --ink-subtle: #91846b;
      --rule: #372f23;
      --rule-strong: #6f5b3a;
      --lapis: #8db3ea;
      --lapis-hover: #b2ccf4;
      --lapis-soft: rgba(141, 179, 234, 0.14);
      --lapis-ink: #13110e;
      --gold: #d2a957;
      --gold-bright: #e3bf72;
      --gold-soft: rgba(210, 169, 87, 0.14);
      --rubric: #e08672;
      --rubric-soft: rgba(224, 134, 114, 0.14);
      --jade: #74c69d;
      --jade-soft: rgba(116, 198, 157, 0.14);
      --plum: #c39bd3;
      --plum-soft: rgba(195, 155, 211, 0.14);
      --shadow-folio: 0 4px 24px rgba(0, 0, 0, 0.45);
    }}
  }}

  :root[data-theme="dark"] {{
    color-scheme: dark;
    --bg: #13110e;
    --bg-raised: #1a1712;
    --bg-sunken: #241f18;
    --bg-stripe: rgba(210, 169, 87, 0.03);
    --bg-hover: rgba(143, 179, 232, 0.075);
    --bg-halo: rgba(210, 169, 87, 0.11);
    --ink: #eee6d4;
    --ink-muted: #bdb096;
    --ink-subtle: #91846b;
    --rule: #372f23;
    --rule-strong: #6f5b3a;
    --lapis: #8db3ea;
    --lapis-hover: #b2ccf4;
    --lapis-soft: rgba(141, 179, 234, 0.14);
    --lapis-ink: #13110e;
    --gold: #d2a957;
    --gold-bright: #e3bf72;
    --gold-soft: rgba(210, 169, 87, 0.14);
    --rubric: #e08672;
    --rubric-soft: rgba(224, 134, 114, 0.14);
    --jade: #74c69d;
    --jade-soft: rgba(116, 198, 157, 0.14);
    --plum: #c39bd3;
    --plum-soft: rgba(195, 155, 211, 0.14);
    --shadow-folio: 0 4px 24px rgba(0, 0, 0, 0.45);
  }}

  *, *::before, *::after {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}

  body {{
    margin: 0;
    font-family: var(--font-sans);
    font-size: 15px;
    line-height: 1.56;
    color: var(--ink);
    background-color: var(--bg);
    background-image:
      radial-gradient(ellipse 90% 420px at 50% 0%, var(--bg-halo), transparent 72%),
      url("data:image/svg+xml,%3Csvg viewBox='0 0 240 240' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.03'/%3E%3C/svg%3E");
    background-repeat: no-repeat, repeat;
    -webkit-font-smoothing: antialiased;
    font-variant-numeric: lining-nums tabular-nums;
  }}

  ::selection {{ background: var(--gold-soft); color: var(--ink); }}

  a {{
    color: var(--lapis);
    text-decoration: underline;
    text-decoration-color: color-mix(in srgb, var(--lapis) 35%, transparent);
    text-underline-offset: 2px;
    transition: color 0.15s, text-decoration-color 0.15s;
  }}
  a:hover {{
    color: var(--lapis-hover);
    text-decoration-color: currentColor;
  }}

  .wrap {{
    max-width: var(--maxw);
    margin: 0 auto;
    padding: 0 20px;
  }}

  .top-bar {{
    border-bottom: 1px solid var(--rule);
    padding: 12px 0;
    font-size: 0.75rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--ink-subtle);
  }}
  .top-bar-inner {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }}
  .top-bar a {{ color: var(--ink-muted); text-decoration: none; }}
  .top-bar a:hover {{ color: var(--gold); }}
  .top-actions {{
    display: flex;
    align-items: center;
    gap: 14px;
  }}
  .theme-toggle {{
    font-family: var(--font-sans);
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    background: transparent;
    border: 1px solid var(--rule-strong);
    color: var(--ink-muted);
    padding: 4px 10px;
    cursor: pointer;
    border-radius: 2px;
    transition: border-color 0.15s, color 0.15s, background 0.15s;
  }}
  .theme-toggle:hover {{
    border-color: var(--gold);
    color: var(--gold);
    background: var(--gold-soft);
  }}

  header.site-head {{ padding: 28px 0 24px; }}
  .folio-frame {{
    position: relative;
    background: var(--bg-raised);
    border: 1px solid var(--rule-strong);
    box-shadow: var(--shadow-folio);
    padding: 36px 28px 32px;
    text-align: center;
  }}
  .folio-frame::before {{
    content: "";
    position: absolute;
    inset: 6px;
    border: 1px solid var(--rule);
    pointer-events: none;
  }}
  .corner {{
    position: absolute;
    width: 12px;
    height: 12px;
    border-color: var(--gold);
    border-style: solid;
    pointer-events: none;
  }}
  .corner-tl {{ top: 2px; left: 2px; border-width: 2px 0 0 2px; }}
  .corner-tr {{ top: 2px; right: 2px; border-width: 2px 2px 0 0; }}
  .corner-bl {{ bottom: 2px; left: 2px; border-width: 0 0 2px 2px; }}
  .corner-br {{ bottom: 2px; right: 2px; border-width: 0 2px 2px 0; }}

  .crest-row {{
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 14px;
    margin-bottom: 12px;
    animation: folioReveal 0.55s ease both;
  }}
  .crest-line {{
    height: 1px;
    width: 64px;
    background: linear-gradient(90deg, transparent, var(--gold));
  }}
  .crest-line.r {{ background: linear-gradient(90deg, var(--gold), transparent); }}
  .crest-svg {{ width: 38px; height: 38px; color: var(--gold); }}

  .hero-kicker {{
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--rubric);
    margin: 0 0 8px;
    animation: folioReveal 0.6s 0.05s ease both;
  }}
  h1 {{
    font-weight: 700;
    font-size: clamp(1.75rem, 3.8vw, 2.65rem);
    line-height: 1.15;
    letter-spacing: 0.025em;
    text-transform: uppercase;
    margin: 0 auto 8px;
    color: var(--ink);
    animation: folioReveal 0.65s 0.1s ease both;
  }}
  .hero-deck {{
    font-size: clamp(0.98rem, 1.8vw, 1.16rem);
    font-weight: 500;
    letter-spacing: 0.03em;
    color: var(--lapis);
    margin: 0;
    animation: folioReveal 0.65s 0.14s ease both;
  }}

  @keyframes folioReveal {{
    from {{ opacity: 0; transform: translateY(8px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  @media (prefers-reduced-motion: reduce) {{
    .crest-row, .hero-kicker, h1, .hero-deck {{ animation: none; }}
  }}

  .controls {{
    position: sticky;
    top: 0;
    z-index: 20;
    background: color-mix(in srgb, var(--bg) 94%, transparent);
    backdrop-filter: blur(10px);
    border-top: 1px solid var(--rule);
    border-bottom: 1px solid var(--rule-strong);
    padding: 10px 0;
    margin-bottom: 22px;
  }}
  .controls-inner {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px 12px;
    align-items: center;
  }}
  #search {{
    flex: 1 1 200px;
    max-width: 280px;
    padding: 6px 10px;
    border: none;
    border-bottom: 1.5px solid var(--rule-strong);
    border-radius: 0;
    background: color-mix(in srgb, var(--bg-raised) 72%, transparent);
    color: var(--ink);
    font-family: var(--font-sans);
    font-size: 0.9rem;
  }}
  #search::placeholder {{ color: var(--ink-subtle); }}
  #search:focus {{
    outline: none;
    border-bottom-color: var(--lapis);
    background: var(--bg-raised);
  }}
  .pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    align-items: center;
  }}
  .pill {{
    font-family: var(--font-sans);
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    border: 1px solid var(--rule-strong);
    background: transparent;
    color: var(--ink-muted);
    padding: 5px 9px;
    border-radius: 2px;
    cursor: pointer;
    transition: background 0.14s, color 0.14s, border-color 0.14s;
  }}
  .pill:hover {{
    border-color: var(--gold);
    color: var(--ink);
    background: var(--gold-soft);
  }}
  .pill.active {{
    background: var(--lapis);
    color: var(--lapis-ink);
    border-color: var(--lapis);
  }}
  .ctrl-right {{
    display: flex;
    align-items: center;
    gap: 8px;
    margin-left: auto;
    flex-wrap: wrap;
  }}
  .sort-select {{
    font-family: var(--font-sans);
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    padding: 5px 10px;
    border-radius: 2px;
    background: var(--bg-raised);
    border: 1px solid var(--rule-strong);
    color: var(--ink);
    cursor: pointer;
  }}
  .sort-select:focus {{
    outline: none;
    border-color: var(--gold);
  }}
  .opml-btn {{
    font-family: var(--font-sans);
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 5px 10px;
    border-radius: 2px;
    cursor: pointer;
    background: var(--lapis);
    border: 1px solid var(--lapis);
    color: var(--lapis-ink);
    transition: background 0.14s, border-color 0.14s;
  }}
  .opml-btn:hover {{
    background: var(--lapis-hover);
    border-color: var(--gold);
  }}
  #match-status {{
    font-size: 0.82rem;
    color: var(--rubric);
    font-weight: 500;
  }}

  .ledger-card {{
    background: var(--bg-raised);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--gold);
    box-shadow: var(--shadow-folio);
    overflow-x: auto;
  }}
  table.unified-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.9rem;
    line-height: 1.48;
  }}
  thead th {{
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    background: var(--bg-sunken);
    color: var(--ink-muted);
    text-align: left;
    padding: 12px 14px;
    border-bottom: 1.5px solid var(--rule-strong);
    white-space: nowrap;
  }}
  tbody tr {{
    border-bottom: 1px solid var(--rule);
    transition: background 0.12s;
  }}
  tbody tr:nth-child(even) {{ background: var(--bg-stripe); }}
  tbody tr:hover {{ background: var(--bg-hover); }}
  tbody tr:last-child {{ border-bottom: none; }}
  tbody td {{
    padding: 14px 14px;
    vertical-align: top;
  }}

  td.col-person {{
    width: 168px;
    min-width: 146px;
    text-align: center;
    padding-top: 16px;
    padding-bottom: 16px;
  }}
  .portrait-wrap {{
    position: relative;
    width: 72px;
    height: 88px;
    margin: 0 auto 8px;
    border: 1px solid var(--rule-strong);
    padding: 2px;
    background: var(--bg-raised);
    box-shadow: 0 2px 6px rgba(38, 28, 12, 0.12);
  }}
  img.portrait {{
    display: block;
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center top;
    filter: sepia(6%) contrast(1.02);
  }}
  .portrait-fallback {{
    display: none;
    width: 100%;
    height: 100%;
    align-items: center;
    justify-content: center;
    background: var(--bg-sunken);
    color: var(--gold);
    font-weight: 700;
    font-size: 1.15rem;
    letter-spacing: 0.06em;
  }}
  .person-name {{
    font-weight: 600;
    font-size: 0.92rem;
    line-height: 1.25;
    color: var(--ink);
  }}
  .person-years {{
    font-size: 0.78rem;
    color: var(--ink-subtle);
    margin-top: 2px;
  }}

  td.col-awards {{ width: 148px; min-width: 128px; }}
  .awards-stack {{
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 5px;
  }}
  .award-tag {{
    display: inline-block;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    padding: 2px 8px;
    border-radius: 2px;
    border: 1px solid var(--rule);
    background: var(--bg-sunken);
    color: var(--ink-muted);
    white-space: nowrap;
  }}
  .award-tag.fam-turing {{ background: var(--lapis-soft); color: var(--lapis); border-color: color-mix(in srgb, var(--lapis) 28%, transparent); }}
  .award-tag.fam-fields, .award-tag.fam-abel {{ background: var(--gold-soft); color: var(--gold); border-color: color-mix(in srgb, var(--gold) 32%, transparent); }}
  .award-tag.fam-physics {{ background: var(--plum-soft); color: var(--plum); border-color: color-mix(in srgb, var(--plum) 28%, transparent); }}
  .award-tag.fam-chemistry, .award-tag.fam-medicine {{ background: var(--jade-soft); color: var(--jade); border-color: color-mix(in srgb, var(--jade) 28%, transparent); }}
  .award-tag.fam-economics {{ background: var(--rubric-soft); color: var(--rubric); border-color: color-mix(in srgb, var(--rubric) 28%, transparent); }}
  .award-tag.fam-peace {{ background: var(--bg-sunken); color: var(--ink-muted); }}

  td.col-links {{ width: 240px; min-width: 190px; }}
  .links-stack {{ display: flex; flex-direction: column; gap: 5px; }}
  .site-link {{ font-weight: 500; line-height: 1.32; word-break: break-word; }}
  .rss-stack {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 7px; }}
  .rss-inline {{
    display: inline-flex;
    align-items: center;
    border: 1px solid var(--rule-strong);
    border-radius: 2px;
    overflow: hidden;
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }}
  .rss-tag {{
    padding: 2px 6px;
    background: var(--gold-soft);
    color: var(--gold);
    text-decoration: none;
  }}
  .rss-tag:hover {{ background: var(--gold); color: var(--lapis-ink); }}
  .copy-mini {{
    font-family: var(--font-sans);
    font-size: 0.62rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    padding: 2px 6px;
    border: none;
    border-left: 1px solid var(--rule-strong);
    background: var(--bg-raised);
    color: var(--ink-muted);
    cursor: pointer;
  }}
  .copy-mini:hover {{ color: var(--lapis); background: var(--lapis-soft); }}

  td.col-meta {{ width: 162px; min-width: 132px; }}
  .status-pill {{
    display: inline-block;
    font-size: 0.66rem;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    padding: 2px 8px;
    border-radius: 2px;
    margin-bottom: 5px;
  }}
  .status-pill.st-active {{ background: var(--jade-soft); color: var(--jade); border: 1px solid color-mix(in srgb, var(--jade) 32%, transparent); }}
  .status-pill.st-periodic {{ background: var(--lapis-soft); color: var(--lapis); border: 1px solid color-mix(in srgb, var(--lapis) 30%, transparent); }}
  .status-pill.st-occasional {{ background: var(--gold-soft); color: var(--gold); border: 1px solid color-mix(in srgb, var(--gold) 30%, transparent); }}
  .status-pill.st-dormant {{ background: var(--rubric-soft); color: var(--rubric); border: 1px solid color-mix(in srgb, var(--rubric) 28%, transparent); }}
  .status-pill.st-legacy, .status-pill.st-archive {{ background: var(--bg-sunken); color: var(--ink-muted); border: 1px solid var(--rule); }}
  .type-text {{ font-size: 0.82rem; color: var(--ink-muted); line-height: 1.35; }}
  .latest-post {{
    margin-top: 6px;
    font-size: 0.74rem;
    font-weight: 600;
    color: var(--jade);
  }}
  .latest-post a {{
    color: var(--jade);
    text-decoration-color: color-mix(in srgb, var(--jade) 40%, transparent);
  }}
  .latest-post a:hover {{ color: var(--lapis); }}

  td.col-writing {{ min-width: 280px; color: var(--ink); }}
  .sig-sep {{ color: var(--gold); font-weight: 700; margin: 0 3px; }}
  .row-caveat {{
    margin-top: 6px;
    font-size: 0.8rem;
    font-style: italic;
    color: var(--ink-subtle);
    border-left: 2px solid var(--rule-strong);
    padding-left: 8px;
  }}

  .collab-note {{
    margin-top: 22px;
    padding: 14px 18px;
    background: var(--bg-raised);
    border: 1px solid var(--rule);
    border-left: 3px solid var(--gold);
    font-size: 0.88rem;
    color: var(--ink-muted);
  }}
  .collab-note strong {{ color: var(--ink); }}

  .muted {{ color: var(--ink-muted); }}
  .small {{ font-size: 0.82rem; }}
  .hidden {{ display: none !important; }}

  footer.colophon {{
    text-align: center;
    border-top: 1px solid var(--rule-strong);
    padding: 26px 0 48px;
    margin-top: 34px;
    color: var(--ink-subtle);
  }}
  .colophon-glyph {{ font-size: 1rem; color: var(--gold); letter-spacing: 0.4em; margin-bottom: 8px; }}
  .colophon-line {{
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    margin: 0 0 6px;
    color: var(--ink-muted);
  }}
  .colophon-meta {{ font-size: 0.82rem; margin: 0 0 10px; }}
  .colophon-top {{
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    text-decoration: none;
    color: var(--lapis);
  }}

  @media (max-width: 780px) {{
    body {{ font-size: 14.5px; }}
    .wrap {{ padding: 0 12px; }}
    .folio-frame {{ padding: 26px 16px 22px; }}
    .ctrl-right {{ margin-left: 0; }}
    td.col-person {{ width: 132px; min-width: 120px; }}
    .portrait-wrap {{ width: 60px; height: 74px; }}
  }}

  @media print {{
    .top-bar, .controls, .copy-mini, .colophon-top {{ display: none !important; }}
    body {{ background: #fff; color: #000; font-size: 9.5pt; }}
    .folio-frame, .ledger-card {{ box-shadow: none; }}
    a {{ color: #000; text-decoration: none; }}
    tbody tr {{ break-inside: avoid; }}
  }}
</style>
</head>
<body id="top">
  <div class="top-bar">
    <div class="wrap top-bar-inner">
      <span><a href="https://nguyendangkhoa.info/">← nguyendangkhoa.info</a> &nbsp;·&nbsp; <a href="./">lists</a></span>
      <div class="top-actions">
        <span>Feeds scanned {html.escape(scanned_at)}</span>
        <button type="button" class="theme-toggle" id="theme-toggle" aria-label="Toggle candlelit dark mode">Candlelight</button>
      </div>
    </div>
  </div>

  <header class="site-head">
    <div class="wrap">
      <div class="folio-frame">
        <span class="corner corner-tl" aria-hidden="true"></span>
        <span class="corner corner-tr" aria-hidden="true"></span>
        <span class="corner corner-bl" aria-hidden="true"></span>
        <span class="corner corner-br" aria-hidden="true"></span>

        <div class="crest-row" aria-hidden="true">
          <span class="crest-line"></span>
          <svg class="crest-svg" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
            <rect x="15" y="15" width="34" height="34" stroke="currentColor" stroke-width="1.6"/>
            <rect x="15" y="15" width="34" height="34" stroke="currentColor" stroke-width="1.6" transform="rotate(45 32 32)"/>
            <circle cx="32" cy="32" r="9.5" stroke="currentColor" stroke-width="1.4"/>
            <circle cx="32" cy="32" r="3" fill="currentColor"/>
          </svg>
          <span class="crest-line r"></span>
        </div>

        <p class="hero-kicker">A Digital House of Wisdom · Est. 2026</p>
        <h1>The Modern Alexandria Lib</h1>
        <p class="hero-deck">Nobel &nbsp;/&nbsp; Turing &nbsp;/&nbsp; Abel &nbsp;/&nbsp; Fields &nbsp;Blogs &amp; Archives</p>
      </div>
    </div>
  </header>

  <div class="controls">
    <div class="wrap controls-inner">
      <input id="search" type="search" placeholder="Search scientist, essay, domain, year…" aria-label="Filter catalog">
      <div class="pills" role="group" aria-label="Filter by award family">
        <button class="pill active" data-filter="all">All</button>
        <button class="pill" data-filter="turing">Turing</button>
        <button class="pill" data-filter="fields">Fields</button>
        <button class="pill" data-filter="abel">Abel</button>
        <button class="pill" data-filter="physics">Physics</button>
        <button class="pill" data-filter="chemistry">Chemistry</button>
        <button class="pill" data-filter="medicine">Medicine</button>
        <button class="pill" data-filter="economics">Economics</button>
      </div>
      <div class="ctrl-right">
        <span id="match-status" aria-live="polite"></span>
        <select id="sort-select" class="sort-select" aria-label="Sort scientists">
          <option value="birth">Sort: Birth Year ↑</option>
          <option value="award">Sort: Award Year ↑</option>
          <option value="recent">Sort: Recent Post ↓</option>
        </select>
        <button type="button" class="opml-btn" id="download-opml">OPML ({len(feeds)} Feeds)</button>
      </div>
    </div>
  </div>

  <main class="wrap">
    <div class="ledger-card">
      <table class="unified-table" id="catalog-table">
        <thead>
          <tr>
            <th>Scientist</th>
            <th>Award(s) &amp; Year</th>
            <th>Blogs, Memos &amp; Archives</th>
            <th>Type / Status</th>
            <th>Signature Writings &amp; Notes</th>
          </tr>
        </thead>
        <tbody id="catalog-body">
          {tbody_html}
        </tbody>
      </table>
    </div>

    <div class="collab-note">
      <strong>Collaborative Laureate Blogs:</strong>
      <a href="https://polymathprojects.org/" target="_blank" rel="noopener noreferrer">Polymath Blog</a> (co-founded by Timothy Gowers &amp; Terence Tao; <a href="https://polymathprojects.wordpress.com/feed/rss/" target="_blank" rel="noopener noreferrer">RSS</a>) &nbsp;·&nbsp;
      <a href="https://proofsandprompts.com/" target="_blank" rel="noopener noreferrer">Proofs and Prompts</a> (AI &amp; mathematics community blog featuring Martin Hairer, Tao, Gowers, Scholze &amp; Venkatesh; <a href="https://proofsandprompts.com/feed/" target="_blank" rel="noopener noreferrer">RSS</a>) &nbsp;·&nbsp;
      <a href="https://www.project-syndicate.org/rss/section/economics" target="_blank" rel="noopener noreferrer">Project Syndicate — Economics RSS</a> (covers 10+ Economics laureates).
    </div>
  </main>

  <div class="wrap">
    <footer class="colophon">
      <div class="colophon-glyph" aria-hidden="true">❖ ✦ ❖</div>
      <p class="colophon-line">The Modern Alexandria Lib · Colophon</p>
      <p class="colophon-meta">Last weekly post scan: {html.escape(scanned_at)} ({recent_count} active blogs dated) · {len(rows)} unique laureates · Economics = Sveriges Riksbank Prize · Non-laureates excluded (e.g., Dyson, Hawking, Kadanoff, Cowen, Lowe, Venter).</p>
      <a class="colophon-top" href="#top">↑ Return to the Top</a>
    </footer>
  </div>

<script>
(function() {{
  const themeBtn = document.getElementById('theme-toggle');
  function currentTheme() {{
    const attr = document.documentElement.getAttribute('data-theme');
    if (attr) return attr;
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }}
  function syncThemeLabel() {{
    if (themeBtn) themeBtn.textContent = currentTheme() === 'dark' ? 'Vellum' : 'Candlelight';
  }}
  syncThemeLabel();
  if (themeBtn) {{
    themeBtn.addEventListener('click', () => {{
      const next = currentTheme() === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      try {{ localStorage.setItem('mal-theme', next); }} catch (e) {{}}
      syncThemeLabel();
    }});
  }}

  const searchInput = document.getElementById('search');
  const pills = Array.from(document.querySelectorAll('.pill'));
  const tbody = document.getElementById('catalog-body');
  const allRows = Array.from(tbody.querySelectorAll('tr.laureate-row'));
  const statusEl = document.getElementById('match-status');
  const sortSelect = document.getElementById('sort-select');
  let activeFilter = 'all';

  function applyFilters() {{
    const q = searchInput.value.trim().toLowerCase();
    let shown = 0;
    allRows.forEach(tr => {{
      const fams = (tr.dataset.awards || '').split(/\\s+/);
      const okAward = activeFilter === 'all' || fams.includes(activeFilter);
      const okQuery = !q || tr.textContent.toLowerCase().includes(q);
      const vis = okAward && okQuery;
      tr.classList.toggle('hidden', !vis);
      if (vis) shown++;
    }});
    statusEl.textContent = (q || activeFilter !== 'all') ? (shown + ' shown') : '';
  }}

  function applySort() {{
    const mode = sortSelect.value;
    const sorted = allRows.slice().sort((a, b) => {{
      if (mode === 'recent') {{
        const ra = a.dataset.recent || '';
        const rb = b.dataset.recent || '';
        if (ra && rb && ra !== rb) return rb.localeCompare(ra);
        if (ra && !rb) return -1;
        if (!ra && rb) return 1;
        const da = (+b.dataset.awardYear) - (+a.dataset.awardYear);
        return da !== 0 ? da : (+b.dataset.birth) - (+a.dataset.birth);
      }}
      if (mode === 'award') {{
        const d = (+a.dataset.awardYear) - (+b.dataset.awardYear);
        return d !== 0 ? d : (+a.dataset.birth) - (+b.dataset.birth);
      }}
      const d = (+a.dataset.birth) - (+b.dataset.birth);
      return d !== 0 ? d : (+a.dataset.awardYear) - (+b.dataset.awardYear);
    }});
    const frag = document.createDocumentFragment();
    sorted.forEach(tr => frag.appendChild(tr));
    tbody.appendChild(frag);
  }}

  searchInput.addEventListener('input', applyFilters);
  pills.forEach(pill => {{
    pill.addEventListener('click', () => {{
      pills.forEach(p => p.classList.remove('active'));
      pill.classList.add('active');
      activeFilter = pill.dataset.filter;
      applyFilters();
    }});
  }});
  sortSelect.addEventListener('change', applySort);

  document.addEventListener('click', (e) => {{
    const btn = e.target.closest('.copy-mini');
    if (!btn) return;
    const text = btn.dataset.copy;
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(text).then(() => {{
        const prev = btn.textContent;
        btn.textContent = '✓';
        setTimeout(() => btn.textContent = prev, 1200);
      }});
    }}
  }});

  const opmlBtn = document.getElementById('download-opml');
  if (opmlBtn) {{
    const feeds = [
      {feeds_js}
    ];
    function xmlEsc(s) {{
      return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }}
    opmlBtn.addEventListener('click', () => {{
      const outlines = feeds.map(([title, url]) =>
        `      <outline type="rss" text="${{xmlEsc(title)}}" title="${{xmlEsc(title)}}" xmlUrl="${{xmlEsc(url)}}"/>`
      ).join('\\n');
      const xml = `<?xml version="1.0" encoding="UTF-8"?>\\n<opml version="2.0">\\n  <head>\\n    <title>The Modern Alexandria Lib - Nobel/Turing/Abel/Fields Blogs and Archives</title>\\n  </head>\\n  <body>\\n    <outline text="Laureate Writings" title="Laureate Writings">\\n${{outlines}}\\n    </outline>\\n  </body>\\n</opml>\\n`;
      const blob = new Blob([xml], {{ type: 'text/x-opml;charset=utf-8' }});
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'the-modern-alexandria-lib.opml';
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }});
  }}
}})();
</script>
</body>
</html>
"""

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT}: {len(rows)} laureates, {recent_count} with recent-post dates, {len(feeds)} RSS feeds, {len(page):,} bytes")


if __name__ == "__main__":
    main()
