# AI Research Radar — monthly runbook

A monthly post (published on the 1st) that reads the most-liked alphaXiv papers of the
last 30 days and groups them into research themes, placed on a spectrum from
**clear focus** to **just emerging**.

```text
fetch.py  ──►  content/research-radar/YYYY-MM.json  ──►  render.js  ──►  blogs/ai-research-radar-YYYY-MM.html
 (data)          (data + your editorial fields)          thumb.py  ──►  blogs/thumbs/ai-research-radar-YYYY-MM.jpg
```

## Steps

`YYYY-MM` is the month being reviewed. That's the previous calendar month when you run this on the 1st.

```sh
# 1. Fetch the top 180 papers by likes (stdlib only). Keeps editorial fields if the file exists.
python3 tools/research-radar/fetch.py YYYY-MM

# 2. Edit content/research-radar/YYYY-MM.json: fill headline, lede, desc, takeaways, themes, notable.
#    Read papers[] (title, orgs, likes, blurb) and the previous month's file first.

# 3. Validate, render and register the post in content/blogs.json
node tools/research-radar/render.js YYYY-MM --check
node tools/research-radar/render.js YYYY-MM --register

# 4. Social card (needs Pillow: pip install pillow, or uv run --with pillow ...)
python3 tools/research-radar/thumb.py YYYY-MM

# 5. Site checks and listing, then commit and push to main
node tools/check-content.js && node tools/build.js
git add content/research-radar content/blogs.json blogs/ai-research-radar-YYYY-MM.html \
        blogs/thumbs/ai-research-radar-YYYY-MM.jpg blogs/index.html sitemap.xml
git commit -m "blogs: AI Research Radar YYYY-MM"
git push origin main
```

## Editorial fields

| Field | What to write |
|---|---|
| `published` | ISO date of publication (the run date). |
| `headline` | `Month YYYY: *two or three* key themes`. `*x*` renders amber italics. |
| `lede` | Two sentences: what the month was about. `**bold**` allowed. |
| `desc` | One sentence for the listing card and meta description. |
| `takeaways` | Exactly five bullets, each starting with a bold lead-in. |
| `themes[]` | 10–14 themes: `id` (stable kebab-case slug), `name`, `short` (≤ 24 chars, for the card), `stage`, optional `badge` (`Breakout` or `New`), `summary`, `why`, optional `watch`, and `papers` (ranks). |
| `notable[]` | 3–6 `{rank, note}` for papers outside any theme worth a mention (model releases, tools). |

Text fields accept `**bold**`, `*italic*` and `[label](https://…)` links only.

## How to group and stage

- **Each paper belongs to at most one theme.** Assign from title and blurb. Leave pure maths, physics and one-off topics unassigned. 20–30 unassigned papers is normal. `render.js --check` rejects duplicates and unknown ranks.
- **Reuse last month's theme `id`s** whenever a theme continues, even if you rename it. That's what produces the month-over-month deltas on the page. New `id`s show as "new theme vs last month".
- **Stage** describes maturity, not size:
  - `focus`, **clear focus**: about 13 or more papers from many labs, shared methods, steady attention.
  - `momentum`, **strong momentum**: fewer papers but likes per paper above the month's average, and working systems are shipping.
  - `emerging`, **just emerging**: a new framing or the first cluster of papers. Attention is running ahead of volume.
  - `signal`, **weak signals**: two or three papers. Worth watching.
- Use `badge: "Breakout"` for a theme that jumped stage or volume this month, and `badge: "New"` for a cluster that didn't exist before. Use at most two badges.
- Keep a builder's lens in `why`: what a team shipping AI products can use. Never name clients (see the repo README's NDA rule).
