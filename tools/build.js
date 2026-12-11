#!/usr/bin/env node
/* ============================================================
   Prerender content/*.json into the HTML files.

   Run:  npm run build   (a pre-commit hook does this for you)

   Why: the page scripts render from JSON at runtime, which leaves
   the HTML source empty. Crawlers that do not execute JS — and
   every social-media link preview — would see nothing. This bakes
   the rendered markup into the files so the content is in the
   source, while the client scripts still work exactly as before.

   Each managed region is delimited by comment markers. Everything
   between them is regenerated; everything outside is left alone,
   so hand edits elsewhere in the HTML are safe.
   ============================================================ */
"use strict";

const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "..");

const read = (n) => JSON.parse(fs.readFileSync(path.join(ROOT, "content", n + ".json"), "utf8"));
const SITE = read("site");
const SKILLS = read("skills");
const PROJECTS = read("projects");
const EXPERIENCE = read("experience");
const BOOKS = read("books");
const SIDE = read("side-projects");
const HIGHLIGHTS = read("highlights");
const BLOGS = read("blogs");

const SITE_URL = (SITE.url || "https://nguyendangkhoa.info").replace(/\/$/, "");

/* ---------- helpers ---------- */
const esc = (s) => String(s == null ? "" : s)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;").replace(/'/g, "&#39;");

const rich = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
const plain = (s) => String(s == null ? "" : s).replace(/\*\*/g, "");

/* Mirrors thumbSVG() in js/main.js so prerendered and client-rendered
   cards show identical artwork. */
function thumbSVG(p) {
  if (p.image) return `<img src="${esc(p.image)}" alt="" loading="lazy">`;
  let seed = 0;
  for (let i = 0; i < p.title.length; i++) seed = (seed * 31 + p.title.charCodeAt(i)) >>> 0;
  const rand = () => { seed = (seed * 1103515245 + 12345) >>> 0; return seed / 4294967296; };
  const c = p.thumb || "#2f5ea8";
  const parts = [];
  for (let y = 0; y < 4; y++) {
    for (let x = 0; x < 7; x++) {
      const r = rand();
      if (r < 0.42) continue;
      const px = 8 + x * 12.5, py = 8 + y * 14;
      if (r > 0.88) {
        parts.push(`<circle cx="${px + 5}" cy="${py + 5.5}" r="4.4" fill="${c}" opacity="${(0.25 + r * 0.6).toFixed(2)}"/>`);
      } else {
        parts.push(`<rect x="${px}" y="${py}" width="${r > 0.66 ? 20 : 10}" height="9" rx="2.5" fill="${c}" opacity="${(0.16 + r * 0.5).toFixed(2)}"/>`);
      }
    }
  }
  return `<svg viewBox="0 0 100 72" preserveAspectRatio="xMidYMid slice" role="img" aria-label=""><rect width="100" height="72" fill="${c}" opacity="0.06"/>${parts.join("")}</svg>`;
}


  /* Highlight card. Mirrored in js/home.js — keep the two identical. */
  function highlightArt(kind) {
    if (kind !== "graph") return "";
    const L = [[60, 120, 180], [36, 92, 148, 204], [60, 120, 180], [90, 150]];
    const Y = [14, 52, 90, 128];
    const E = [[0,0,0],[0,0,1],[0,1,1],[0,1,2],[0,2,2],[0,2,3],[1,0,0],[1,1,0],[1,1,1],[1,2,1],[1,2,2],[1,3,2],[2,0,0],[2,1,0],[2,1,1],[2,2,1]];
    const HOT = ["0-1-1", "1-1-1", "2-1-1"], ON = ["0-1", "1-1", "2-1", "3-1"];
    const edges = E.map(function (e) {
      const x1 = L[e[0]][e[1]], x2 = L[e[0] + 1][e[2]], y1 = Y[e[0]] + 14, y2 = Y[e[0] + 1], ym = (y1 + y2) / 2;
      const hot = HOT.indexOf(e.join("-")) !== -1 ? " hot l" + e[0] : "";
      return '<path class="hl-edge' + hot + '" d="M' + x1 + "," + y1 + " C" + x1 + "," + ym + " " + x2 + "," + ym + " " + x2 + "," + y2 + '"/>';
    }).join("");
    const nodes = L.map(function (row, r) {
      return row.map(function (x, c) {
        const on = ON.indexOf(r + "-" + c) !== -1 ? " on" : "";
        return '<rect class="hl-node l' + r + on + '" x="' + (x - 20) + '" y="' + Y[r] + '" width="40" height="14" rx="3"/>';
      }).join("");
    }).join("");
    return '<svg viewBox="0 0 240 156" role="img" aria-label="">' + edges + nodes + "</svg>";
  }
  function highlightCard(h, i, esc) {
    const art = h.image
      ? '<img src="' + esc(h.image) + '" alt="' + esc(h.imageAlt || "") + '" width="1200" height="630" loading="lazy">'
      : highlightArt(h.art);
    const meta = [h.kicker, h.date].filter(Boolean).map(esc).join(" · ");
    return '<a class="highlight-card' + (i === 0 ? " is-featured" : "") + (art ? "" : " no-art") + '" href="' + esc(h.url) + '">' +
      (art ? '<div class="highlight-art' + (h.image ? " has-image" : "") + '"' + (h.image ? "" : ' aria-hidden="true"') + ">" + art + "</div>" : "") +
      '<div class="highlight-body">' +
      '<p class="highlight-kicker">' + (h.badge ? '<span class="highlight-badge">' + esc(h.badge) + "</span>" : "") + "<span>" + meta + "</span></p>" +
      '<h3 class="highlight-title">' + esc(h.title) + "</h3>" +
      (h.desc ? '<p class="highlight-desc">' + esc(h.desc) + "</p>" : "") +
      '<span class="highlight-cta">' + esc(h.cta || "Read more") +
      ' <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span>' +
      "</div></a>";
  }

/* ---------- fragment builders ---------- */
function projectCard(p) {
  /* Mirrors projectCard() in js/main.js, including the Present button and
     its wrapper, so prerendered and client-rendered markup match. */
  const specs = [["arch", p.arch], ["role", p.role], ["impact", p.impact]]
    .filter(([, v]) => v)
    .map(([k, v]) => `<div class="spec-row"><span class="spec-label">${k}</span><span class="spec-value">${esc(v)}</span></div>`)
    .join("");
  const tags = (p.stack || []).slice(0, 4).map(t => `<span class="tag">${esc(t)}</span>`).join("");
  const sector = p.sector
    ? `<p class="project-sector"><span>${esc(p.sector)}</span>${p.nda ? '<span class="nda-badge">under NDA</span>' : ""}</p>`
    : "";
  const hasSlides = p.slides && p.slides.length;
  const card = `<a class="project-card${hasSlides ? " has-present" : ""}" href="${esc(p.url || "#")}" data-title="${esc(p.title.toLowerCase())}" data-desc="${esc((p.desc || "").toLowerCase())}" data-category="${esc(p.category || "")}" data-year="${p.year}" data-stack="${esc((p.stack || []).join(" ").toLowerCase())}">
<div class="project-thumb">${thumbSVG(p)}</div>
<div class="project-body">
<div class="project-title-row"><h3>${esc(p.title)}</h3><span class="project-year">${p.year}</span></div>
${sector}
<p class="project-desc">${esc(p.desc)}</p>
<div class="project-specs">${specs}</div>
<div class="tags">${tags}</div>
</div></a>`;
  if (!hasSlides) return card;
  const attrs = `data-title="${esc(p.title.toLowerCase())}" data-desc="${esc((p.desc || "").toLowerCase())}" data-category="${esc(p.category || "")}" data-year="${p.year}" data-stack="${esc((p.stack || []).join(" ").toLowerCase())}"`;
  return `<div class="project-card-wrap" ${attrs}>${card}<button class="present-cta" type="button" data-present="${esc(p.title)}" aria-label="Present ${esc(p.title)}"><span class="present-cta-icon" aria-hidden="true">&#9654;</span><span>Present</span></button></div>`;
}

/* "12/97" -> a thin bar filled to that share. Mirrored in js/main.js. */
function progressBar(p) {
  const m = /^\s*(\d+)\s*\/\s*(\d+)\s*$/.exec(String(p || ""));
  if (!m || +m[2] === 0) return "";
  const pct = Math.min(100, (100 * +m[1]) / +m[2]);
  return `<span class="book-bar" aria-hidden="true"><i style="width:${pct.toFixed(1)}%"></i></span>`;
}

function bookCard(b) {
  const initials = b.title.split(/\s+/).slice(0, 2).map(w => w[0]).join("");
  const cover = b.cover
    ? `<img src="${esc(b.cover)}" alt="" loading="lazy">`
    : esc(initials);
  const tags = (b.tags || []).map(t => `<span class="tag">${esc(t)}</span>`).join("");
  const rightMeta = b.progress
    ? progressBar(b.progress) + `<span class="book-rating">${esc(b.progress)}</span>`
    : (b.rating ? `<span class="book-rating">${"★".repeat(b.rating)}${"☆".repeat(5 - b.rating)}</span>` : "");
  const cta = b.url ? `<span class="book-cta">${esc(b.cta || "Open book")} &rarr;</span>` : "";
  const tag = b.url ? "a" : "article";
  const href = b.url ? ` href="${esc(b.url)}"` : "";
  const cls = b.url ? "book-card is-link" : "book-card";
  return `<${tag} class="${cls}"${href} data-title="${esc(b.title.toLowerCase())}" data-author="${esc((b.author || "").toLowerCase())}" data-desc="${esc((b.desc || "").toLowerCase())}" data-status="${esc(b.status)}" data-tags="${esc((b.tags || []).join(" ").toLowerCase())}">
<div class="book-cover">${cover}</div>
<div class="book-main">
<h3 class="book-title">${esc(b.title)}</h3>
<p class="book-author">${esc(b.author)} · ${esc(b.year)}</p>
<p class="book-desc">${esc(b.desc)}</p>
<div class="tags">${tags}</div>
${cta}
</div>
<div class="book-side"><span class="book-status" data-status="${esc(b.status)}">${esc(b.status)}</span>${rightMeta}</div>
</${tag}>`;
}

/* Blog listing card on /blogs/. Reuses the highlight-card styles; paths in
   content/blogs.json are relative to the blogs/ folder, where the page lives. */
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const fmtDate = (d) => { const [y, m, day] = d.split("-").map(Number); return `${day} ${MONTHS[m - 1]} ${y}`; };
/* "visibility": "private" keeps a post off the listing, the count and the sitemap
   (and gets it a noindex tag below); the page itself stays reachable by its URL. */
const isPublic = (b) => (b.visibility || "public") === "public";
const PUBLIC_BLOGS = BLOGS.filter(isPublic);
const blogsByDate = () => PUBLIC_BLOGS.slice().sort((a, b) => b.date.localeCompare(a.date));
/* Private cards are rendered too, but hidden; /blogs/?display=yes shows them
   (the small script at the bottom of blogs/index.html). */
const allBlogsByDate = () => BLOGS.slice().sort((a, b) => b.date.localeCompare(a.date));
function blogCard(b) {
  return highlightCard({ title: b.title, kicker: b.kicker, date: fmtDate(b.date), desc: b.desc, url: b.file,
    cta: b.cta || "Read", image: b.image, imageAlt: b.imageAlt, badge: isPublic(b) ? "" : "Private" }, 1, esc)
    .replace('<a class="highlight-card', isPublic(b) ? '<a class="highlight-card blog-card'
      : '<a hidden data-visibility="private" class="highlight-card blog-card')
    .replace(/<span>([^<]*)<\/span><\/p>/, (m, meta) => `<span>${meta.replace(/ · (\d+ \w+ \d{4})$/, ' · <time datetime="' + b.date + '">$1</time>')}</span></p>`);
}

/* Home page "Blog" preview: the same horizontal card as a book, with the
   post's thumbnail in the cover slot. Paths in blogs.json are relative to
   blogs/, so they are prefixed here. Prerender-only; no client script. */
function postCard(b) {
  const thumb = b.image ? `<img src="blogs/${esc(b.image)}" alt="" loading="lazy">` : esc(b.title.slice(0, 1));
  const meta = [b.kicker ? esc(b.kicker) : "", `<time datetime="${esc(b.date)}">${fmtDate(b.date)}</time>`].filter(Boolean).join(" · ");
  return `<a class="book-card is-link is-post" href="blogs/${esc(b.file)}">
<div class="book-cover">${thumb}</div>
<div class="book-main">
<p class="post-meta">${meta}</p>
<h3 class="book-title">${esc(b.title)}</h3>
<p class="book-desc">${esc(b.desc)}</p>
<span class="book-cta">${esc(b.cta || "Read")} &rarr;</span>
</div>
</a>`;
}

/* Home page Books: three columns by category, compact cards (cover, title,
   authors only). Parenthetical titles ("Meditations (Τὰ εἰς ἑαυτόν)") are
   shortened to the part before the bracket. Prerender-only. */
const BOOK_COLUMNS = ["Classics", "Math & Science", "Engineering"];
function miniBook(b) {
  const title = String(b.title).replace(/\s*\([^)]*\)\s*/g, " ").trim();
  const cover = b.cover ? `<img src="${esc(b.cover)}" alt="" loading="lazy">` : esc(title.slice(0, 1));
  const tag = b.url ? "a" : "div";
  return `<${tag} class="mini-book"${b.url ? ` href="${esc(b.url)}"` : ""}>
<span class="mini-cover">${cover}</span>
<span class="mini-text"><b class="mini-title">${esc(title)}</b><span class="mini-author">${esc(b.author)}</span></span>
</${tag}>`;
}
function bookColumns() {
  const known = new Set(BOOK_COLUMNS);
  BOOKS.forEach(function (b) {
    if (!known.has(b.category)) throw new Error(`books.json: "${b.title}" needs "category" to be one of ${BOOK_COLUMNS.join(", ")}`);
  });
  return BOOK_COLUMNS.map(function (c) {
    const items = BOOKS.filter(b => b.category === c).map(miniBook).join("\n");
    return `<div class="book-col"><h3 class="book-col-title">${esc(c)}</h3>\n${items}\n</div>`;
  }).join("\n");
}

/* ---------- regions ---------- */
const STATUS_ORDER = { reading: 0, finished: 1, queued: 2 };

const regions = {
  "skill-matrix": SKILLS.map(g => {
    const chips = g.items.map(i => `<span class="skill-chip" title="${esc(i)}"><span class="skill-name">${esc(i)}</span></span>`).join("");
    return `<div class="skill-group"><h3 class="skill-group-title">${esc(g.title)}</h3><div class="skill-chips">${chips}</div></div>`;
  }).join("\n"),

  "experience-list": EXPERIENCE.map(x => {
    const tags = (x.tags || []).map(t => `<span class="tag">${esc(t)}</span>`).join("");
    return `<article class="xp-item"><div class="xp-period">${esc(x.period)}</div><div>
<h3 class="xp-role">${esc(x.role)}</h3>
<p class="xp-company"><b>${esc(x.company)}</b></p>${
x.desc ? `\n<p class="xp-desc">${esc(x.desc)}</p>` : ""}${
tags ? `\n<div class="tags">${tags}</div>` : ""}</div></article>`;
  }).join("\n"),

  "highlight-list": HIGHLIGHTS.map((h, i) => highlightCard(h, i, esc)).join("\n"),

  "books-columns": bookColumns(),

  "hobby-grid": SIDE.map(h =>
    `<article class="hobby-card"><div class="hobby-icon">${esc(h.icon || "")}</div>
<h3>${esc(h.title)}</h3><p>${esc(h.desc)}</p>
<span class="hobby-status" data-status="${esc(h.status)}">${esc(h.status)}</span></article>`).join("\n"),

  "gallery": PROJECTS.slice().sort((a, b) => b.year - a.year).map(projectCard).join("\n"),

  "book-list": BOOKS.slice()
    .sort((a, b) => (STATUS_ORDER[a.status] ?? 3) - (STATUS_ORDER[b.status] ?? 3) || a.title.localeCompare(b.title))
    .map(bookCard).join("\n"),

  "blog-list": allBlogsByDate().map(blogCard).join("\n"),
  "blog-preview": blogsByDate().slice(0, 3).map(postCard).join("\n"),
  "blog-count": String(PUBLIC_BLOGS.length),

  "hero-intro": rich(SITE.intro || ""),
  "site-name": esc(SITE.name),
  "site-email": esc(SITE.email),
};

/* ---------- head metadata ---------- */
function headFor(page) {
  const meta = {
    "index.html": {
      title: "Nguyen Dang Khoa Blog",
      socialTitle: `${SITE.name} — ${SITE.role}`, // og:/twitter: titles keep the full name and role
      desc: plain(SITE.intro || "").slice(0, 160),
      url: SITE_URL + "/",
    },
    "projects.html": {
      title: `Projects — ${SITE.name}`,
      desc: `${PROJECTS.length} selected projects: architecture, role and measurable outcomes. Client names withheld.`,
      url: SITE_URL + "/projects.html",
    },
    "blogs/index.html": {
      title: `Using AI to Learn AI — ${SITE.name}`,
      desc: `AI Learning Collection: ${PUBLIC_BLOGS.length} interactive maps, course radars and market reports on learning AI engineering, built with AI.`,
      url: SITE_URL + "/blogs/",
    },
    "books.html": {
      title: `Books — ${SITE.name}`,
      desc: `Books, visual study companions, and curated notes hosted under /books — ${BOOKS.length} titles.`,
      url: SITE_URL + "/books.html",
    },
  }[page];

  const ld = page === "index.html" ? {
    "@context": "https://schema.org",
    "@type": "Person",
    name: SITE.name,
    jobTitle: SITE.role,
    email: "mailto:" + SITE.email,
    url: SITE_URL + "/",
    address: { "@type": "PostalAddress", addressLocality: SITE.location },
    sameAs: [SITE.linkedin, SITE.github].filter(u => u && !/your-handle/.test(u)),
    knowsAbout: SKILLS.flatMap(g => g.items).slice(0, 30),
  } : null;

  return `<title>${esc(meta.title)}</title>
<meta name="description" content="${esc(meta.desc)}">
<link rel="canonical" href="${esc(meta.url)}">
<meta name="author" content="${esc(SITE.name)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="en_US">
<meta property="og:site_name" content="${esc(SITE.name)}">
<meta property="og:title" content="${esc(meta.socialTitle || meta.title)}">
<meta property="og:description" content="${esc(meta.desc)}">
<meta property="og:url" content="${esc(meta.url)}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="${esc(meta.socialTitle || meta.title)}">
<meta name="twitter:description" content="${esc(meta.desc)}">${
  ld ? `\n<script type="application/ld+json">\n${JSON.stringify(ld, null, 2)}\n</script>` : ""}`;
}

/* ---------- apply ---------- */
function replaceRegion(html, id, content) {
  const open = `<!-- build:${id} -->`, close = `<!-- /build:${id} -->`;
  const i = html.indexOf(open), j = html.indexOf(close);
  if (i === -1 || j === -1) return { html, found: false };
  return {
    html: html.slice(0, i + open.length) + "\n" + content + "\n" + html.slice(j),
    found: true,
  };
}

let changed = 0;
["index.html", "projects.html", "books.html", "blogs/index.html"].forEach(function (page) {
  const file = path.join(ROOT, page);
  const before = fs.readFileSync(file, "utf8");
  let html = before;

  const r = replaceRegion(html, "head", headFor(page));
  html = r.html;

  Object.keys(regions).forEach(function (id) {
    html = replaceRegion(html, id, regions[id]).html;
  });

  if (html !== before) { fs.writeFileSync(file, html); changed++; console.log("  rebuilt " + page); }
  else console.log("  unchanged " + page);
});

/* ---------- private posts: noindex on the page itself ----------
   A private post has no link from the site, but anyone with its URL can open it.
   The noindex tag asks search engines not to list it if they ever find the URL. */
const NOINDEX = '<meta name="robots" content="noindex" data-visibility="private">';
BLOGS.forEach(function (b) {
  const file = path.join(ROOT, "blogs", b.file);
  if (!fs.existsSync(file)) return;
  const before = fs.readFileSync(file, "utf8");
  let html = before.replace(/\n?[ \t]*<meta name="robots" content="noindex" data-visibility="private">/g, "");
  if (!isPublic(b)) html = html.replace(/(<meta charset="[^"]*">)/i, "$1\n" + NOINDEX);
  if (html !== before) { fs.writeFileSync(file, html); changed++; console.log("  " + (isPublic(b) ? "public " : "private") + " blogs/" + b.file); }
});
console.log(`  ${PUBLIC_BLOGS.length} public post(s), ${BLOGS.length - PUBLIC_BLOGS.length} private`);

/* ---------- sitemap + robots ---------- */
const today = new Date().toISOString().slice(0, 10);
fs.writeFileSync(path.join(ROOT, "sitemap.xml"),
`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${["/", "/projects.html", "/books.html", "/blogs/"].concat(blogsByDate().map(b => "/blogs/" + b.file)).map(u =>
`  <url><loc>${SITE_URL}${u}</loc><lastmod>${today}</lastmod></url>`).join("\n")}
</urlset>
`);
fs.writeFileSync(path.join(ROOT, "robots.txt"),
`User-agent: *
Allow: /

Sitemap: ${SITE_URL}/sitemap.xml
`);
console.log("  wrote sitemap.xml, robots.txt");
console.log(`\nPrerendered ${changed} page(s) from content/*.json`);
