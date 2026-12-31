#!/usr/bin/env python3
"""Update the daily book quote block in index.html and push to GitHub Pages."""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path("/Users/khoanguyen/Documents/blog")
INDEX_HTML = REPO_ROOT / "index.html"
HISTORY_JSON = Path(__file__).resolve().parent / "history.json"

START_MARKER = "<!-- daily-quote:start -->"
END_MARKER = "<!-- daily-quote:end -->"


def run_cmd(args: list[str], cwd: Path = REPO_ROOT, check: bool = True) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(args, cwd=str(cwd), text=True, capture_output=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed ({' '.join(args)}): {(res.stderr or res.stdout).strip()}")
    return res


def render_quote_block(quote: str, author: str, source: str, source_url: str, image: str) -> str:
    q = html.escape(quote.strip(), quote=False)
    a = html.escape(author.strip(), quote=False)
    s = html.escape(source.strip(), quote=False)
    u = html.escape(source_url.strip(), quote=True)
    img_html = ""
    if image.strip():
        img_esc = html.escape(image.strip(), quote=True)
        alt_esc = html.escape(author.strip(), quote=True)
        img_html = f'\n            <img class="sw-quote-portrait" src="{img_esc}" alt="{alt_esc}" loading="lazy">'
    return (
        f'{START_MARKER}\n'
        f'        <blockquote class="sw-quote-text">&ldquo;{q}&rdquo;</blockquote>\n'
        f'        <div class="saber-bar" aria-hidden="true"></div>\n'
        f'        <div class="sw-quote-footer">\n'
        f'          <button class="warp-btn" type="button" id="warp-toggle-q" aria-pressed="false">&#10022; Hyperdrive</button>\n'
        f'          <div class="sw-quote-attrib">\n'
        f'            <div class="sw-quote-meta">\n'
        f'              <span class="sw-quote-author">&mdash; {a}</span>\n'
        f'              <a class="sw-quote-source" href="{u}">{s}</a>\n'
        f'            </div>{img_html}\n'
        f'          </div>\n'
        f'        </div>\n'
        f'        {END_MARKER}'
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish a daily book quote to index.html")
    parser.add_argument("--quote", required=True)
    parser.add_argument("--author", required=True)
    parser.add_argument("--source", required=True, help="Short book/chapter citation")
    parser.add_argument("--url", required=True, help="Relative link under books/...")
    parser.add_argument("--image", default="", help="Optional relative path to author/book image")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.image and not (REPO_ROOT / args.image).exists():
        raise FileNotFoundError(f"Image not found: {REPO_ROOT / args.image}")

    content = INDEX_HTML.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START_MARKER) + r"[\s\S]*?" + re.escape(END_MARKER))
    if not pattern.search(content):
        raise RuntimeError("Could not find daily-quote markers in index.html")

    block = render_quote_block(args.quote, args.author, args.source, args.url, args.image)
    updated = pattern.sub(block, content, count=1)

    if args.dry_run:
        print(block)
        return 0

    INDEX_HTML.write_text(updated, encoding="utf-8")

    history = json.loads(HISTORY_JSON.read_text(encoding="utf-8")) if HISTORY_JSON.exists() else []
    history.append({
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "quote": args.quote.strip(),
        "author": args.author.strip(),
        "source": args.source.strip(),
        "url": args.url.strip(),
        "image": args.image.strip(),
    })
    HISTORY_JSON.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    run_cmd(["git", "add", "--", "index.html", "tools/daily-book-quote/history.json"])
    run_cmd(["git", "commit", "-m", f"chore(home): update daily book quote — {args.author.strip()}"])
    run_cmd(["git", "pull", "--rebase", "--autostash", "origin", "main"])
    run_cmd(["git", "push", "origin", "main"])
    print(f"Published quote by {args.author.strip()} ({args.source.strip()})")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
