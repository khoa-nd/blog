#!/usr/bin/env python3
"""Draw the 1200x630 social card for a radar issue: blogs/thumbs/ai-research-radar-<month>.jpg

Usage: python3 tools/research-radar/thumb.py 2026-11
Needs Pillow (`pip install pillow`, or `uv run --with pillow python3 tools/research-radar/thumb.py 2026-11`).
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MONTHS = "January February March April May June July August September October November December".split()
STAGES = [("focus", "CLEAR FOCUS", (201, 132, 37)), ("momentum", "STRONG MOMENTUM", (0, 160, 160)),
          ("emerging", "JUST EMERGING", (143, 111, 224)), ("signal", "WEAK SIGNALS", (208, 80, 122))]
INK, INK2, LINE = (11, 18, 32), (18, 27, 44), (36, 49, 78)
FG, FG2, FG3, AMBER = (232, 237, 247), (154, 169, 196), (111, 127, 155), (242, 169, 59)
BOLD = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
REG = ["/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
       "/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"]
S, W, H = 2, 1200, 630


def font(paths, size):
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size * S)
    return ImageFont.load_default(size=size * S)


def fit(d, text, f, width):
    """Shorten text with an ellipsis until it fits width (in 1x px)."""
    if d.textlength(text, font=f) <= width * S:
        return text
    while text and d.textlength(text + "…", font=f) > width * S:
        text = text[:-1]
    return text.rstrip() + "…"


def main():
    month = sys.argv[1]
    data = json.load(open(os.path.join(ROOT, "content", "research-radar", month + ".json")))
    likes = {p["rank"]: p["likes"] for p in data["papers"]}
    y, m = map(int, month.split("-"))

    im = Image.new("RGB", (W * S, H * S), INK)
    d = ImageDraw.Draw(im)
    d.text((60 * S, 50 * S), "AI RESEARCH RADAR  ·  " + MONTHS[m - 1].upper() + " " + str(y), font=font(BOLD, 20), fill=AMBER)
    d.text((60 * S, 88 * S), "What researchers paid", font=font(BOLD, 54), fill=FG)
    d.text((60 * S, 150 * S), "attention to last month", font=font(BOLD, 54), fill=AMBER)
    n = len(data["papers"])
    d.text((60 * S, 226 * S), f"{n} most-liked papers on alphaXiv · {len(data['themes'])} themes, from clear focus to just emerging",
           font=font(REG, 21), fill=FG2)

    x, top, lw, gap = 60, 282, 258, 16
    for sid, label, col in STAGES:
        ts = sorted([t for t in data["themes"] if t["stage"] == sid],
                    key=lambda t: -sum(likes[r] for r in t["papers"]))
        d.rounded_rectangle([x * S, top * S, (x + lw) * S, 560 * S], radius=10 * S, fill=INK2, outline=LINE, width=S)
        d.rectangle([x * S, top * S, (x + lw) * S, (top + 5) * S], fill=col)
        d.ellipse([(x + 16) * S, (top + 24) * S, (x + 28) * S, (top + 36) * S], fill=col)
        d.text(((x + 38) * S, (top + 20) * S), label, font=font(BOLD, 16), fill=FG)
        ty = top + 58
        for t in ts[:4]:
            f = font(BOLD, 17)
            d.text(((x + 16) * S, ty * S), fit(d, t.get("short") or t["name"], f, lw - 32), font=f, fill=FG)
            d.text(((x + 16) * S, (ty + 24) * S), f"{len(t['papers'])} papers", font=font(REG, 14), fill=FG3)
            ty += 56
        x += lw + gap
    # direction arrow under the lanes
    d.line([(60 * S, 590 * S), (1120 * S, 590 * S)], fill=LINE, width=2 * S)
    d.polygon([(1140 * S, 590 * S), (1122 * S, 581 * S), (1122 * S, 599 * S)], fill=(208, 80, 122))
    d.text((60 * S, 598 * S), "settled", font=font(REG, 13), fill=FG3)
    d.text((1060 * S, 598 * S), "new", font=font(REG, 13), fill=FG3)

    out = os.path.join(ROOT, "blogs", "thumbs", f"ai-research-radar-{month}.jpg")
    im.resize((W, H), Image.LANCZOS).save(out, "JPEG", quality=88)
    print("wrote " + os.path.relpath(out, ROOT))


if __name__ == "__main__":
    main()
