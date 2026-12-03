#!/usr/bin/env node
/* Render a monthly AI Research Radar post from content/research-radar/<month>.json.

   node tools/research-radar/render.js 2026-11              # writes blogs/ai-research-radar-2026-11.html
   node tools/research-radar/render.js 2026-11 --register   # ...and upserts its entry in content/blogs.json
   node tools/research-radar/render.js 2026-11 --check      # validate the data file only

   No dependencies. Text fields accept **bold** and [label](https://url) only; everything else is escaped.
   If content/research-radar/<previous month>.json exists, each theme (matched by "id") shows its
   month-over-month change. See tools/research-radar/README.md for the monthly runbook. */
"use strict";
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..");
const SITE = "https://nguyendangkhoa.info";
const STAGES = [
  { id: "focus", name: "Clear focus", color: "#C98425",
    def: "Broad and settled: many papers from many labs, shared methods, steady attention." },
  { id: "momentum", name: "Strong momentum", color: "#00A0A0",
    def: "Fewer papers but well above-average attention, and working systems already shipping." },
  { id: "emerging", name: "Just emerging", color: "#8F6FE0",
    def: "A new framing or a first cluster of papers. Attention is running ahead of volume." },
  { id: "signal", name: "Weak signals", color: "#D0507A",
    def: "Two or three papers. Too early to call a trend, worth watching next month." },
];
const STAGE = Object.fromEntries(STAGES.map(s => [s.id, s]));

const args = process.argv.slice(2);
const month = args.find(a => /^\d{4}-\d{2}$/.test(a));
if (!month) { console.error("usage: render.js YYYY-MM [--register|--check]"); process.exit(2); }
const dataFile = path.join(ROOT, "content", "research-radar", month + ".json");
const D = JSON.parse(fs.readFileSync(dataFile, "utf8"));

/* ---------- validate ---------- */
const errors = [];
const byRank = new Map(D.papers.map(p => [p.rank, p]));
const used = new Map();
if (!D.headline) errors.push("missing headline");
if (!D.lede) errors.push("missing lede");
if (!Array.isArray(D.themes) || D.themes.length < 5) errors.push("need at least 5 themes");
(D.themes || []).forEach((t, i) => {
  ["id", "name", "stage", "summary", "why", "papers"].forEach(k => { if (!t[k] || (Array.isArray(t[k]) && !t[k].length)) errors.push(`theme ${i} (${t.name || t.id}) missing "${k}"`); });
  if (t.stage && !STAGE[t.stage]) errors.push(`theme ${t.id}: unknown stage "${t.stage}" (use ${Object.keys(STAGE).join("|")})`);
  (t.papers || []).forEach(r => {
    if (!byRank.has(r)) errors.push(`theme ${t.id}: paper rank ${r} not in papers[]`);
    if (used.has(r)) errors.push(`paper rank ${r} is in both ${used.get(r)} and ${t.id}`);
    used.set(r, t.id);
  });
});
(D.notable || []).forEach(n => { if (!byRank.has(n.rank)) errors.push(`notable rank ${n.rank} not in papers[]`); });
if (errors.length) { console.error("Data errors in " + path.relative(ROOT, dataFile) + ":\n  " + errors.join("\n  ")); process.exit(1); }
const unassigned = D.papers.filter(p => !used.has(p.rank));
console.log(`ok: ${D.themes.length} themes, ${used.size}/${D.papers.length} papers assigned, ${unassigned.length} unassigned`);
if (args.includes("--check")) process.exit(0);

/* ---------- helpers ---------- */
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const rich = s => esc(s)
  .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
  .replace(/\*(.+?)\*/g, "<em>$1</em>")
  .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+|\.\/[^)\s]+)\)/g, '<a href="$2">$1</a>');
const plain = s => String(s || "").replace(/\*+/g, "").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
const fmt = n => Number(n).toLocaleString("en-US");
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const [Y, M] = month.split("-").map(Number);
const monthName = `${MONTHS[M - 1]} ${Y}`;
const shortDate = iso => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${MONTHS[m - 1].slice(0, 3)} ${y}`; };
const prevMonth = () => { const d = new Date(Date.UTC(Y, M - 2, 1)); return d.toISOString().slice(0, 7); };
const published = D.published || new Date().toISOString().slice(0, 10);
const slug = "ai-research-radar-" + month;
const file = slug + ".html";

/* previous issue, for month-over-month deltas */
let PREV = null;
const prevFile = path.join(ROOT, "content", "research-radar", prevMonth() + ".json");
if (fs.existsSync(prevFile)) { try { PREV = JSON.parse(fs.readFileSync(prevFile, "utf8")); } catch (e) { PREV = null; } }
const prevStats = {};
if (PREV) {
  const pr = new Map(PREV.papers.map(p => [p.rank, p]));
  (PREV.themes || []).forEach(t => {
    const ps = t.papers.map(r => pr.get(r)).filter(Boolean);
    const likes = ps.reduce((a, p) => a + p.likes, 0);
    prevStats[t.id] = { n: ps.length, lpp: ps.length ? likes / ps.length : 0, stage: t.stage };
  });
}

/* ---------- theme stats ---------- */
const order = Object.fromEntries(STAGES.map((s, i) => [s.id, i]));
const themes = D.themes.map(t => {
  const ps = t.papers.map(r => byRank.get(r)).sort((a, b) => b.likes - a.likes);
  const likes = ps.reduce((a, p) => a + p.likes, 0);
  const orgCount = {};
  ps.forEach(p => p.orgs.forEach(o => { orgCount[o] = (orgCount[o] || 0) + 1; }));
  const topOrgs = Object.entries(orgCount).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, 4).map(e => e[0]);
  const prev = prevStats[t.id];
  let delta = null;
  if (PREV) delta = prev ? { n: ps.length - prev.n, lpp: Math.round(likes / ps.length - prev.lpp), stagePrev: prev.stage } : { isNew: true };
  return Object.assign({}, t, { ps, n: ps.length, likes, lpp: Math.round(likes / ps.length), topOrgs, delta });
}).sort((a, b) => order[a.stage] - order[b.stage] || b.likes - a.likes);

const totalLikes = D.papers.reduce((a, p) => a + p.likes, 0);
const totalViews = D.papers.reduce((a, p) => a + (p.views || 0), 0);
const avgLpp = Math.round(totalLikes / D.papers.length);
const maxN = Math.max(...themes.map(t => t.n));
const maxLpp = Math.max(...themes.map(t => t.lpp));
const themeOf = r => themes.find(t => t.id === used.get(r));

/* ---------- pieces ---------- */
const stageDot = s => `<i class="dot" style="--c:${STAGE[s].color}"></i>`;
const badge = t => t.badge ? ` <span class="tag">${esc(t.badge)}</span>` : "";
const deltaText = t => {
  if (!t.delta) return "";
  if (t.delta.isNew) return '<span class="delta up">new theme vs last month</span>';
  const parts = [];
  const sign = v => (v > 0 ? "+" : v < 0 ? "−" : "±") + Math.abs(v);
  parts.push(`${sign(t.delta.n)} papers`);
  parts.push(`${sign(t.delta.lpp)} likes/paper`);
  if (t.delta.stagePrev && t.delta.stagePrev !== t.stage) parts.push(`was ${STAGE[t.delta.stagePrev].name.toLowerCase()}`);
  const cls = t.delta.n > 0 || t.delta.lpp > 0 ? "up" : t.delta.n < 0 && t.delta.lpp < 0 ? "down" : "";
  return `<span class="delta ${cls}">${parts.join(" · ")} vs last month</span>`;
};
const paperLi = p => `<li><a href="${esc(p.url)}">${esc(p.title)}</a> <span class="likes">♥ ${fmt(p.likes)}</span>
      <span class="meta">${esc(p.orgs.slice(0, 3).join(", ") || "Independent")}${p.orgs.length > 3 ? " +" + (p.orgs.length - 3) : ""}</span>
      ${p.blurb ? `<span class="blurb">${esc(p.blurb.length > 220 ? p.blurb.slice(0, 217).replace(/\s+\S*$/, "") + "…" : p.blurb)}</span>` : ""}</li>`;

/* spectrum: four lanes, left = clear focus, right = just emerging */
const spectrum = `<div class="spectrum" role="list">
${STAGES.map(s => `  <div class="lane" role="listitem" style="--c:${s.color}">
   <h3>${stageDot(s.id)}${esc(s.name)}</h3>
   <p>${esc(s.def)}</p>
   <ul>${themes.filter(t => t.stage === s.id).map(t => `<li><a href="#${esc(t.id)}"><b>${esc(t.name)}</b>${t.badge ? ` <span class="tag">${esc(t.badge)}</span>` : ""}<span>${t.n} papers · ${fmt(t.likes)} likes</span></a></li>`).join("") || '<li class="none">None this month</li>'}</ul>
  </div>`).join("\n")}
  <div class="axis" aria-hidden="true"><span>Clear focus</span><span>Just emerging</span></div>
</div>`;

/* small multiples: volume and attention, each on its own axis, grouped by stage */
const bars = `<div class="sm" id="sm">
 <div class="sm-head"><span></span><span>Volume: papers in the top ${D.papers.length}</span><span>Attention: likes per paper (dashed line = average ${avgLpp})</span></div>
${STAGES.map(s => themes.filter(t => t.stage === s.id).map(t => `  <div class="sm-row" data-tip="${esc(t.name)}|${esc(s.name)}|${t.n} papers|${fmt(t.likes)} likes in total|${t.lpp} likes per paper|Top: ${esc(t.ps[0].title)}">
   <a class="sm-name" href="#${esc(t.id)}">${stageDot(s.id)}${esc(t.name)}</a>
   <span class="sm-bar"><i style="width:${(t.n / maxN * 100).toFixed(1)}%;--c:${s.color}"></i><em>${t.n}</em></span>
   <span class="sm-bar"><i style="width:${(t.lpp / maxLpp * 100).toFixed(1)}%;--c:${s.color}"></i><em>${t.lpp}</em><b class="avg" style="left:${(avgLpp / maxLpp * 100).toFixed(1)}%"></b></span>
  </div>`).join("\n")).filter(Boolean).join("\n")}
</div>`;

const table = `<div class="tbl-wrap"><table class="tbl">
 <thead><tr><th>Theme</th><th>Stage</th><th class="num">Papers</th><th class="num">Likes</th><th class="num">Likes/paper</th><th>Most-liked paper</th></tr></thead>
 <tbody>
${themes.map(t => `  <tr><td><a href="#${esc(t.id)}">${esc(t.name)}</a></td><td>${stageDot(t.stage)}${esc(STAGE[t.stage].name)}</td><td class="num">${t.n}</td><td class="num">${fmt(t.likes)}</td><td class="num">${t.lpp}</td><td>${esc(t.ps[0].title)} <span class="likes">♥ ${fmt(t.ps[0].likes)}</span></td></tr>`).join("\n")}
 </tbody></table></div>`;

const themeCard = (t, i) => `  <article class="theme" id="${esc(t.id)}" style="--c:${STAGE[t.stage].color}">
   <h3><span class="id">${String(i).padStart(2, "0")}</span>${esc(t.name)}${badge(t)}</h3>
   <p class="stats"><b>${t.n}</b> papers · <b>${fmt(t.likes)}</b> likes · <b>${t.lpp}</b> likes/paper${t.lpp > avgLpp * 1.4 ? " (well above average)" : ""} ${deltaText(t)}</p>
   <p>${rich(t.summary)}</p>
   <div class="why"><div><b>Why it matters</b>${rich(t.why)}</div>${t.watch ? `<div><b>What to watch</b>${rich(t.watch)}</div>` : ""}</div>
   <p class="who"><b>Who's driving it:</b> ${esc(t.topOrgs.join(" · ") || "Independent researchers")}</p>
   <ol class="papers">
    ${t.ps.slice(0, 4).map(paperLi).join("\n    ")}
   </ol>
   ${t.ps.length > 4 ? `<details><summary>${t.ps.length - 4} more papers in this theme</summary><ol class="papers more" start="5">
    ${t.ps.slice(4).map(paperLi).join("\n    ")}
   </ol></details>` : ""}
  </article>`;

let idx = 0;
const stageSections = STAGES.map((s, si) => {
  const ts = themes.filter(t => t.stage === s.id);
  if (!ts.length) return "";
  return `<section id="stage-${s.id}">
 <h2><span class="n">${String(si + 1).padStart(2, "0")}</span>${stageDot(s.id)}${esc(s.name)}</h2>
 <p class="sub">${esc(s.def)}</p>
${ts.map(t => themeCard(t, ++idx)).join("\n")}
</section>`;
}).join("\n\n");

const top10 = `<div class="tbl-wrap"><table class="tbl">
 <thead><tr><th class="num">#</th><th>Paper</th><th>Theme</th><th class="num">Likes</th><th class="num">Views</th></tr></thead>
 <tbody>
${D.papers.slice(0, 10).map(p => { const t = themeOf(p.rank); return `  <tr><td class="num">${p.rank}</td><td><a href="${esc(p.url)}">${esc(p.title)}</a><span class="meta">${esc(p.orgs.slice(0, 3).join(", ") || "Independent")}</span></td><td>${t ? stageDot(t.stage) + esc(t.name) : "—"}</td><td class="num">${fmt(p.likes)}</td><td class="num">${fmt(p.views)}</td></tr>`; }).join("\n")}
 </tbody></table></div>`;

const notable = (D.notable || []).length ? `<ul class="notable">
${D.notable.map(n => { const p = byRank.get(n.rank); return `  <li><a href="${esc(p.url)}">${esc(p.title)}</a> <span class="meta">${esc(p.orgs.slice(0, 2).join(", ") || "Independent")} · ♥ ${fmt(p.likes)}</span><br>${rich(n.note)}</li>`; }).join("\n")}
</ul>` : "";

const counts = Object.fromEntries(STAGES.map(s => [s.id, themes.filter(t => t.stage === s.id).length]));
const description = D.desc || `What AI researchers liked most in ${monthName}: ${D.papers.length} top papers from alphaXiv grouped into ${themes.length} themes, from clear focus (${themes.filter(t => t.stage === "focus").map(t => t.name).join(", ")}) to just emerging (${themes.filter(t => t.stage === "emerging").map(t => t.name).join(", ")}).`;

/* ---------- page ---------- */
const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>AI Research Radar, ${esc(monthName)} — Nguyễn Đăng Khoa</title>
<meta name="description" content="${esc(description)}">
<meta name="theme-color" content="#0B1220">
<meta property="og:type" content="article">
<meta property="og:title" content="AI Research Radar · ${esc(plain(D.headline))}">
<meta property="og:description" content="${esc(description)}">
<meta property="og:image" content="${SITE}/blogs/thumbs/${slug}.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><text y='26' font-size='26'>◎</text></svg>">
<style>
:root{--ink:#0B1220;--ink2:#121B2C;--panel:#16213A;--line:#24314E;--fg:#E8EDF7;--fg2:#9AA9C4;--fg3:#6F7F9B;--amber:#F2A93B;--cyan:#3FB8C4;color-scheme:dark}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--ink);color:var(--fg);font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;font-size:16.5px;line-height:1.65}
.wrap{max-width:1040px;margin:0 auto;padding-inline:16px}
a{color:var(--amber);text-decoration:none;border-bottom:1px solid color-mix(in srgb,var(--amber) 40%,transparent)}
a:hover{border-bottom-color:var(--amber)}
:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
.back{display:inline-block;margin-top:22px;font-size:13px;color:var(--fg2);border:0}
header{padding-block:28px 22px}
.kicker{font-size:11.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--fg3);margin:0 0 12px}.kicker b{color:var(--amber)}
h1{font-size:clamp(30px,5.5vw,50px);line-height:1.06;margin:0 0 14px;letter-spacing:-.02em}h1 em{font-style:italic;color:var(--amber)}
.lede{color:var(--fg2);font-size:18.5px;max-width:74ch;margin:0 0 16px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:10px}
.kpi{background:var(--ink2);border:1px solid var(--line);border-radius:7px;padding:12px 14px}
.kpi b{display:block;font-size:24px;line-height:1.15;font-variant-numeric:tabular-nums;color:var(--fg)}
.kpi span{font-size:12.5px;color:var(--fg2)}
nav.toc{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--ink) 93%,transparent);backdrop-filter:blur(6px);border-block:1px solid var(--line);margin-top:24px}
nav.toc .wrap{display:flex;gap:6px;overflow-x:auto;padding-block:9px}
nav.toc a{flex:none;font-size:12.5px;border:1px solid var(--line);border-radius:99px;padding:4px 11px;color:var(--fg2);background:var(--ink2)}
section{padding-block:46px 6px;scroll-margin-top:52px}
h2{font-size:clamp(23px,3.8vw,31px);margin:0 0 6px;letter-spacing:-.01em;line-height:1.2;display:flex;align-items:center;gap:2px}h2 .n{color:var(--fg3);font-weight:500;margin-right:10px}
.sub{color:var(--fg2);margin:0 0 22px;max-width:78ch}
p{margin:0 0 12px}strong{color:#fff}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--c);margin-right:8px;flex:none;vertical-align:1px}
.tag{display:inline-block;font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--amber);border:1px solid color-mix(in srgb,var(--amber) 50%,transparent);border-radius:99px;padding:0 8px;margin-left:6px;vertical-align:2px;font-weight:600}
.callout{border-left:3px solid var(--amber);background:var(--ink2);padding:13px 17px;border-radius:0 6px 6px 0;margin:0 0 18px;color:var(--fg2)}.callout b{color:var(--fg)}
.takeaways{margin:0;padding-left:20px;color:var(--fg2)}.takeaways li{margin-bottom:8px}.takeaways li::marker{color:var(--amber)}
/* spectrum */
.spectrum{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;position:relative}
.lane{background:var(--ink2);border:1px solid var(--line);border-top:3px solid var(--c);border-radius:8px;padding:12px 12px 8px}
.lane h3{font-size:15px;margin:0 0 4px;display:flex;align-items:center}
.lane p{font-size:12.5px;color:var(--fg3);margin:0 0 10px;line-height:1.45}
.lane ul{list-style:none;padding:0;margin:0;display:grid;gap:6px}
.lane li a{display:block;border:1px solid var(--line);border-left:3px solid var(--c);border-radius:6px;padding:7px 9px;background:var(--panel);color:var(--fg)}
.lane li a:hover{border-color:var(--c)}
.lane li b{font-size:13.5px;font-weight:600;line-height:1.3}
.lane li span:not(.tag){display:block;font-size:11.5px;color:var(--fg2);margin-top:2px}
.lane li.none{font-size:12.5px;color:var(--fg3)}
.axis{grid-column:1/-1;display:flex;justify-content:space-between;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--fg3);position:relative;padding-top:4px}
.axis::before{content:"";position:absolute;left:104px;right:124px;top:13px;height:1px;background:linear-gradient(90deg,#C98425,#00A0A0,#8F6FE0,#D0507A)}
.axis::after{content:"";position:absolute;right:116px;top:9px;border:4px solid transparent;border-left:6px solid #D0507A}
/* small multiples */
.sm{background:var(--ink2);border:1px solid var(--line);border-radius:8px;padding:14px 16px 10px;position:relative}
.sm-head,.sm-row{display:grid;grid-template-columns:minmax(150px,1.15fr) 1fr 1fr;gap:16px;align-items:center}
.sm-head{font-size:11.5px;color:var(--fg3);letter-spacing:.04em;padding-bottom:8px;border-bottom:1px solid var(--line);margin-bottom:6px}
.sm-row{padding:4px 0;border-radius:4px}
.sm-row:hover{background:var(--panel)}
.sm-name{font-size:13px;color:var(--fg);border:0;display:flex;align-items:center;line-height:1.25}
.sm-bar{position:relative;height:16px;display:flex;align-items:center}
.sm-bar i{display:block;height:12px;background:var(--c);border-radius:0 4px 4px 0;min-width:2px}
.sm-bar em{font-style:normal;font-size:12px;color:var(--fg2);margin-left:4px;padding:0 2px;font-variant-numeric:tabular-nums;position:relative;z-index:1;background:var(--ink2);border-radius:3px}
.sm-row:hover .sm-bar em{background:var(--panel)}
.sm-bar .avg{position:absolute;top:-4px;bottom:-4px;border-left:1px dashed var(--fg3)}
#tip{position:fixed;z-index:50;pointer-events:none;background:#0E1626;border:1px solid var(--line);border-radius:6px;padding:8px 10px;font-size:12.5px;color:var(--fg2);max-width:300px;box-shadow:0 6px 24px rgba(0,0,0,.4);display:none}
#tip b{color:var(--fg);display:block}
/* themes */
.theme{background:var(--ink2);border:1px solid var(--line);border-top:3px solid var(--c);border-radius:8px;padding:16px 18px;margin-bottom:16px;scroll-margin-top:60px}
.theme h3{font-size:19px;margin:0 0 4px;line-height:1.3}
.theme h3 .id{color:var(--c);font-variant-numeric:tabular-nums;margin-right:10px}
.stats{font-size:13px;color:var(--fg2)}.stats b{color:var(--fg);font-variant-numeric:tabular-nums}
.delta{display:inline-block;margin-left:6px;font-size:11.5px;color:var(--fg3);border:1px solid var(--line);border-radius:99px;padding:0 8px}
.delta.up{color:#7FD1A8}.delta.down{color:#E39A8A}
.theme>p{color:var(--fg2);font-size:15px}
.why{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:0 0 12px}
.why div{background:var(--panel);border-radius:7px;padding:10px 13px;font-size:14px;color:var(--fg2)}
.why b{display:block;color:var(--fg);font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;margin-bottom:3px}
.who{font-size:13px;color:var(--fg3)!important}.who b{color:var(--fg2)}
.papers{margin:0;padding-left:22px;display:grid;gap:9px;font-size:14.5px}
.papers li::marker{color:var(--fg3);font-size:12px}
.papers .meta,.tbl .meta{display:block;font-size:12px;color:var(--fg3)}
.papers .blurb{display:block;font-size:13px;color:var(--fg2);margin-top:2px}
.likes{font-size:12px;color:var(--fg2);white-space:nowrap;font-variant-numeric:tabular-nums}
details{margin-top:10px}summary{cursor:pointer;font-size:13px;color:var(--amber)}
details .papers{margin-top:10px}
.tbl{width:100%;border-collapse:collapse;font-size:14px}
.tbl th,.tbl td{text-align:left;vertical-align:top;padding:9px 10px;border-bottom:1px solid var(--line)}
.tbl th{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--fg3);font-weight:600}
.tbl td{color:var(--fg2)}.tbl td:first-child{color:var(--fg)}
.tbl .num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tbl-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--ink2)}
.notable{padding-left:20px;color:var(--fg2);font-size:14.5px}.notable li{margin-bottom:10px}.notable .meta{font-size:12px;color:var(--fg3)}
.method{font-size:14.5px;color:var(--fg2)}.method li{margin-bottom:6px}
footer{padding-block:40px 60px;color:var(--fg3);font-size:13.5px}
@media (max-width:760px){.spectrum{grid-template-columns:1fr 1fr}.axis{display:none}.why{grid-template-columns:1fr}}
@media (max-width:640px){body{font-size:16px}.sm-head,.sm-row{grid-template-columns:1fr 1fr;gap:6px 12px}.sm-name{grid-column:1/-1}.sm-head span:first-child{display:none}}
@media (max-width:420px){.spectrum{grid-template-columns:1fr}}
@media (forced-colors:active){.sm-bar i,.dot{forced-color-adjust:none}}
</style>
</head>
<body>
<div class="wrap">
<a class="back" href="./">← All posts</a>
<header>
 <p class="kicker"><b>AI Research Radar</b> · ${esc(monthName)} · ${esc(shortDate(published))}</p>
 <h1>${rich(D.headline)}</h1>
 <p class="lede">${rich(D.lede)}</p>
 <div class="kpis">
  <div class="kpi"><b>${D.papers.length}</b><span>Most-liked papers on alphaXiv, ${esc(shortDate(D.window.from))} to ${esc(shortDate(D.window.to))}</span></div>
  <div class="kpi"><b>${fmt(totalLikes)}</b><span>Likes from researchers (${fmt(Math.round(totalViews / 1000))}k views)</span></div>
  <div class="kpi"><b>${themes.length} themes</b><span>${counts.focus} clear focus · ${counts.momentum} momentum · ${counts.emerging} emerging · ${counts.signal} weak signals</span></div>
  <div class="kpi"><b>${esc(themes.filter(t => t.badge).map(t => t.badge).join(" · ") || "—")}</b><span>${esc(themes.filter(t => t.badge).map(t => t.name).join(" · "))}</span></div>
 </div>
</header>
</div>

<nav class="toc" aria-label="Sections"><div class="wrap">
 <a href="#spectrum">Spectrum</a>
 <a href="#chart">Volume vs attention</a>
${STAGES.filter(s => counts[s.id]).map(s => ` <a href="#stage-${s.id}">${esc(s.name)}</a>`).join("\n")}
 <a href="#top10">Top 10 papers</a>
 <a href="#method">Method</a>
</div></nav>

<main class="wrap">

<section id="spectrum">
 <h2><span class="n">00</span>The spectrum, from clear focus to just emerging</h2>
 <p class="sub">Every theme sits in one of four stages. Read left to right: what the field has converged on, what is accelerating, what just appeared, and what is only a hint.</p>
${spectrum}
 ${(D.takeaways || []).length ? `<div class="callout" style="margin-top:18px"><b>Five takeaways</b><ul class="takeaways" style="margin-top:8px">
${D.takeaways.map(t => `  <li>${rich(t)}</li>`).join("\n")}
 </ul></div>` : ""}
</section>

<section id="chart">
 <h2><span class="n">≡</span>Volume vs attention</h2>
 <p class="sub">Two separate measures, each on its own scale. <strong>Volume</strong> counts how many of the top ${D.papers.length} papers fall in a theme. <strong>Attention</strong> is the average likes per paper. A theme with low volume and high attention is usually about to grow. Hover a row for details.</p>
${bars}
 <details style="margin-top:12px"><summary>Show as a table</summary><div style="margin-top:10px">
${table}
 </div></details>
</section>

${stageSections}

<section id="top10">
 <h2><span class="n">★</span>The 10 most-liked papers</h2>
 <p class="sub">Ranked by public likes on alphaXiv during the window.</p>
${top10}
${notable ? `<h3 style="margin:28px 0 8px;font-size:18px">Also notable</h3>\n${notable}` : ""}
</section>

<section id="method">
 <h2><span class="n">ⓘ</span>Method and caveats</h2>
 <ul class="method">
  <li><strong>Source:</strong> the <a href="${esc(D.source)}">alphaXiv "Likes, 30 days" feed</a>, top ${D.papers.length} papers, fetched ${esc(D.fetchedAt.slice(0, 10))}. Likes are alphaXiv's public likes, a measure of researcher attention rather than quality or citations.</li>
  <li><strong>Grouping:</strong> each paper belongs to at most one theme, assigned from its title and summary. ${used.size} papers are grouped; ${unassigned.length} did not fit a theme (pure maths, physics, one-off topics) and are left out of the counts.</li>
  <li><strong>Stages:</strong> judged from volume, likes per paper (this month's average is ${avgLpp}), how many labs contribute, and whether the framing is new. ${PREV ? `Changes are compared with the <a href="./ai-research-radar-${prevMonth()}.html">${MONTHS[Number(prevMonth().slice(5)) - 1]} issue</a>.` : "This is the first issue, so there is no month-over-month comparison yet. From next month each theme shows its change."}</li>
  <li><strong>Bias:</strong> alphaXiv's audience leans toward ML researchers and US/EU labs, and papers published early in the window had more time to collect likes.</li>
 </ul>
</section>

</main>
<footer class="wrap">
 <p>AI Research Radar is published on the 1st of each month. <a href="./">← All posts</a></p>
</footer>
<div id="tip" role="tooltip"></div>
<script>
(function(){
 var tip=document.getElementById("tip");
 document.querySelectorAll(".sm-row").forEach(function(r){
  r.addEventListener("mousemove",function(e){
   var p=r.getAttribute("data-tip").split("|");
   tip.innerHTML="<b>"+p[0]+"</b>"+p.slice(1).join("<br>");
   tip.style.display="block";
   var x=Math.min(e.clientX+14,window.innerWidth-tip.offsetWidth-8),y=e.clientY+14;
   if(y+tip.offsetHeight>window.innerHeight-8)y=e.clientY-tip.offsetHeight-10;
   tip.style.left=x+"px";tip.style.top=y+"px";
  });
  r.addEventListener("mouseleave",function(){tip.style.display="none";});
 });
})();
</script>
</body>
</html>
`;

const out = path.join(ROOT, "blogs", file);
fs.writeFileSync(out, html);
console.log("wrote " + path.relative(ROOT, out));

if (args.includes("--register")) {
  const bf = path.join(ROOT, "content", "blogs.json");
  const blogs = JSON.parse(fs.readFileSync(bf, "utf8"));
  const entry = {
    title: `AI Research Radar: ${monthName}`,
    kicker: "Research radar",
    date: published,
    desc: description,
    file,
    image: `thumbs/${slug}.jpg`,
    imageAlt: `AI Research Radar ${monthName}: ${themes.length} research themes from clear focus to just emerging`,
    cta: "Read the radar",
  };
  const i = blogs.findIndex(b => b.file === file);
  if (i >= 0) blogs[i] = Object.assign({}, blogs[i], entry); else blogs.unshift(entry);
  fs.writeFileSync(bf, JSON.stringify(blogs, null, 2) + "\n");
  console.log((i >= 0 ? "updated" : "added") + " content/blogs.json entry");
}
