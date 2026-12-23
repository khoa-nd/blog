#!/usr/bin/env python3
"""Validate and publish 2 kids math/logic games to GitHub Pages."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path("/Users/khoanguyen/Documents/blog")
MATH_DIR = REPO_ROOT / "math"
CATALOG_PATH = Path(__file__).resolve().parent / "catalog.json"

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_CATEGORIES = {"cubic", "thinking", "math", "puzzle"}
FORBIDDEN_STRINGS = [
    "CRON_TZ",
    "Asia/Ho_Chi_Minh",
    "sidecar.json",
    "agentapi",
    "12:01",
]


def run_cmd(args: list[str], cwd: Path = REPO_ROOT, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, cwd=str(cwd), text=True, capture_output=True)
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"Command failed ({' '.join(args)}): {detail}")
    return result


def parse_game_spec(raw: str) -> dict[str, str]:
    parts = [p.strip() for p in raw.split("::")]
    if len(parts) != 3:
        raise ValueError(f"Invalid --game value {raw!r}; expected '<slug>::<title>::<category>'")
    slug, title, category = parts
    if not SLUG_RE.match(slug):
        raise ValueError(f"Invalid slug {slug!r}; must be ASCII kebab-case without .html")
    if not title:
        raise ValueError(f"Empty title for slug {slug!r}")
    if category not in ALLOWED_CATEGORIES:
        raise ValueError(f"Invalid category {category!r}; expected one of {sorted(ALLOWED_CATEGORIES)}")
    return {"slug": slug, "title": title, "category": category}


def validate_html(html_path: Path) -> None:
    if not html_path.exists():
        raise RuntimeError(f"Game HTML missing: {html_path}")
    content = html_path.read_text(encoding="utf-8")
    if not content.strip():
        raise RuntimeError(f"Game HTML is empty: {html_path}")
    if not re.search(r'<html[^>]*\blang=["\']vi["\']', content, flags=re.IGNORECASE):
        raise RuntimeError(f'Missing <html lang="vi"> in {html_path}')

    lower = content.lower()
    for token in FORBIDDEN_STRINGS:
        if token.lower() in lower:
            raise RuntimeError(f"Forbidden internal string detected in {html_path}: {token!r}")

    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", content, flags=re.IGNORECASE | re.DOTALL)
    non_empty_scripts = [s.strip() for s in scripts if s.strip()]
    if not non_empty_scripts:
        raise RuntimeError(f"No inline <script> block found in {html_path}")

    for idx, code in enumerate(non_empty_scripts, start=1):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".js", encoding="utf-8", delete=True) as tmp:
            tmp.write(code)
            tmp.flush()
            res = run_cmd(["node", "--check", tmp.name], check=False)
            if res.returncode != 0:
                detail = (res.stderr or res.stdout or "").strip()
                raise RuntimeError(f"JS syntax error in {html_path} (script #{idx}): {detail}")


def update_catalog(games: list[dict[str, str]], now_iso: str) -> tuple[str, list[dict[str, str]]]:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    base_url = catalog.get("base_url", "https://nguyendangkhoa.info/math").rstrip("/")
    backlog = catalog.setdefault("backlog", [])
    history = catalog.setdefault("history", [])

    history_slugs = {item.get("slug") for item in history}
    published: list[dict[str, str]] = []

    for g in games:
        url = f"{base_url}/{g['slug']}"
        matched = False
        for item in backlog:
            if item.get("slug") == g["slug"]:
                item["status"] = "done"
                item["completed_at"] = now_iso
                matched = True
                break
        if not matched:
            backlog.append({
                "slug": g["slug"],
                "title": g["title"],
                "category": g["category"],
                "concept": "Auto-added during scheduled run.",
                "status": "done",
                "completed_at": now_iso,
            })
        record = {
            "slug": g["slug"],
            "title": g["title"],
            "category": g["category"],
            "url": url,
            "created_at": now_iso,
        }
        if g["slug"] in history_slugs:
            for i, old in enumerate(history):
                if old.get("slug") == g["slug"]:
                    history[i] = record
                    break
        else:
            history.append(record)
            history_slugs.add(g["slug"])
        published.append(record)

    CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return base_url, published


def git_publish(games: list[dict[str, str]]) -> None:
    rel_paths = [f"math/{g['slug']}.html" for g in games] + ["tools/kids-math-games/catalog.json"]
    run_cmd(["git", "add", "--", *rel_paths])

    staged = run_cmd(["git", "diff", "--cached", "--name-only"]).stdout.strip().splitlines()
    if not staged:
        print("No staged changes to commit.")
        return

    slugs_str = ", ".join(g["slug"] for g in games)
    run_cmd(["git", "commit", "-m", f"Add 2 kids math/logic games: {slugs_str}"])
    run_cmd(["git", "pull", "--rebase", "--autostash", "origin", "main"])
    run_cmd(["git", "push", "origin", "main"])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate 2 Vietnamese kids math/logic HTML games, update catalog.json, and push to GitHub Pages."
    )
    parser.add_argument(
        "--game",
        action="append",
        required=True,
        help="Game descriptor '<slug>::<title>::<category>' (must be provided exactly twice).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate games only; do not modify catalog.json, commit, or push.",
    )
    args = parser.parse_args()

    if len(args.game) != 2:
        parser.error(f"Expected exactly 2 --game entries, got {len(args.game)}.")

    games = [parse_game_spec(raw) for raw in args.game]
    if games[0]["slug"] == games[1]["slug"]:
        raise ValueError(f"Duplicate game slug: {games[0]['slug']!r}")

    for g in games:
        html_path = MATH_DIR / f"{g['slug']}.html"
        validate_html(html_path)
        print(f"Validated OK: {html_path}")

    if args.dry_run:
        print("Dry run complete; skipped catalog update and git push.")
        return 0

    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _, published = update_catalog(games, now_iso)
    git_publish(games)

    print("\nPublished games:")
    for item in published:
        print(f"- {item['title']} — {item['url']}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
