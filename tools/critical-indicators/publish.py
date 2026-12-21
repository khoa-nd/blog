#!/usr/bin/env python3
"""Safely validate and publish Critical Indicators Radar artifacts to GitHub."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path("/Users/khoanguyen/Documents/blog")
TRACKING_DIR = REPO_ROOT / "tracking"
DASHBOARD_HTML = TRACKING_DIR / "critical-indicators.html"
LATEST_JSON = TRACKING_DIR / "data" / "latest.json"
BLOG_POST = REPO_ROOT / "blogs" / "signal-and-noise-2027.html"

FORBIDDEN_STRINGS = [
    "CRON_TZ",
    "13:30",
    "Asia/Ho_Chi_Minh",
    "sidecar.json",
]


def run_cmd(args: list[str], cwd: Path = REPO_ROOT, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        args,
        cwd=str(cwd),
        text=True,
        capture_output=True,
    )
    if check and result.returncode != 0:
        msg = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"Command failed ({' '.join(args)}): {msg}")
    return result


def validate_html(html_path: Path) -> None:
    if not html_path.exists():
        raise RuntimeError(f"Dashboard HTML missing: {html_path}")
    content = html_path.read_text(encoding="utf-8")
    if not content.strip():
        raise RuntimeError(f"Dashboard HTML is empty: {html_path}")

    for token in FORBIDDEN_STRINGS:
        if token in content:
            raise RuntimeError(f"Forbidden internal string detected in {html_path}: {token!r}")

    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", content, flags=re.IGNORECASE | re.DOTALL)
    if not scripts:
        raise RuntimeError(f"No inline <script> blocks found in {html_path}")

    for idx, body in enumerate(scripts, start=1):
        code = body.strip()
        if not code:
            continue
        with tempfile.NamedTemporaryFile(mode="w", suffix=".js", encoding="utf-8", delete=True) as tmp:
            tmp.write(code)
            tmp.flush()
            proc = run_cmd(["node", "--check", tmp.name], check=False)
            if proc.returncode != 0:
                detail = (proc.stderr or proc.stdout or "").strip()
                raise RuntimeError(f"Inline <script> #{idx} syntax check failed: {detail}")


def read_snapshot_date() -> str:
    if not LATEST_JSON.exists():
        raise RuntimeError(f"Missing snapshot metadata: {LATEST_JSON}")
    data = json.loads(LATEST_JSON.read_text(encoding="utf-8"))
    date_val = str(data.get("date", "")).strip()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_val):
        raise RuntimeError(f"Invalid date in {LATEST_JSON}: {date_val!r}")
    return date_val


def is_tracked_and_modified(rel_path: str) -> bool:
    proc = run_cmd(["git", "status", "--porcelain", "--", rel_path], check=True)
    return bool(proc.stdout.strip())


def collect_paths_to_stage() -> list[str]:
    candidates = [
        "tools/critical-indicators/fetch.py",
        "tools/critical-indicators/render.js",
        "tools/critical-indicators/publish.py",
        "tracking",
    ]
    paths: list[str] = []
    for rel in candidates:
        if (REPO_ROOT / rel).exists():
            paths.append(rel)

    blog_rel = "blogs/signal-and-noise-2027.html"
    if (REPO_ROOT / blog_rel).exists() and is_tracked_and_modified(blog_rel):
        paths.append(blog_rel)

    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and publish Critical Indicators dashboard.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate HTML and preview git staging without committing or pushing.",
    )
    args = parser.parse_args()

    validate_html(DASHBOARD_HTML)
    snapshot_date = read_snapshot_date()
    paths_to_stage = collect_paths_to_stage()

    if not paths_to_stage:
        print("Nothing to stage.")
        return 0

    if args.dry_run:
        print(f"[dry-run] HTML validation OK: {DASHBOARD_HTML}")
        print(f"[dry-run] Commit message: tracking: update critical indicators dashboard ({snapshot_date})")
        print("[dry-run] Explicit paths eligible for staging:")
        for rel in paths_to_stage:
            print(f"  - {rel}")
        status = run_cmd(["git", "status", "--short", "--", *paths_to_stage], check=True)
        if status.stdout.strip():
            print("[dry-run] Pending changes under allowed paths:")
            print(status.stdout.rstrip())
        else:
            print("[dry-run] No changes under allowed paths (Nothing new to publish).")
        return 0

    # Stage ONLY explicit allowed paths — never `git add -A` or `git add .`
    run_cmd(["git", "add", "--", *paths_to_stage], check=True)

    diff_cached = run_cmd(["git", "diff", "--cached", "--quiet"], check=False)
    if diff_cached.returncode == 0:
        print("Nothing new to publish")
        return 0

    commit_msg = f"tracking: update critical indicators dashboard ({snapshot_date})"
    run_cmd(["git", "commit", "-m", commit_msg], check=True)
    run_cmd(["git", "pull", "--rebase", "--autostash", "origin", "main"], check=True)
    run_cmd(["git", "push", "origin", "main"], check=True)
    print(f"Published: {commit_msg}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
