#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');

const REPO_ROOT = '/Users/khoanguyen/Documents/blog';
const TRACKING_DIR = path.join(REPO_ROOT, 'tracking');
const DATA_DIR = path.join(TRACKING_DIR, 'data');
const ARCHIVE_DIR = path.join(TRACKING_DIR, 'archive');
const CANONICAL_URL = 'https://nguyendangkhoa.info/tracking/critical-indicators.html';
const OG_IMAGE_URL = 'https://nguyendangkhoa.info/blogs/thumbs/signal-and-noise-2027.jpg';
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

const FORBIDDEN_PATTERNS = [
  /CRON_TZ/i,
  /\b13:30\b/,
  /\b1:30\b/,
  /Asia\/Ho_Chi_Minh/i,
  /GMT\+7/i,
  /sidecar(?:\.json)?/i
];

const DEFAULT_WEIGHTS = [
  { num: 1, id: 'sanction-gold', name: 'Miễn dịch trừng phạt & Dòng vàng', weight: 0.15, anchor: 'Chiến Tranh Tiền Tệ · Thucydides 2.13' },
  { num: 2, id: 'maritime-risk', name: 'Rủi ro Hàng hải & Bảo hiểm', weight: 0.15, anchor: 'Mahan (Sức Mạnh Trên Biển)' },
  { num: 3, id: 'strategic-stockpile', name: 'Kho dự trữ Chiến lược & Đất hiếm', weight: 0.14, anchor: 'The Rare Metals War · Yergin' },
  { num: 4, id: 'dual-use-logistics', name: 'Hậu cần Lưỡng dụng & Răn đe Eo biển', weight: 0.16, anchor: 'Kissinger · Tuchman (1914)' },
  { num: 5, id: 'semi-supply-chain', name: 'Chuỗi cung ứng Bán dẫn & Đệm Việt Nam', weight: 0.14, anchor: 'Tôn Tử Ch. 13 (Hiện trường)' },
  { num: 6, id: 'cyber-subsea', name: 'Hạ tầng Ngầm & Không gian Mạng', weight: 0.13, anchor: 'Countdown to Zero Day' },
  { num: 7, id: 'language-elite-flow', name: 'Ngôn ngữ, Bất ổn Toàn cầu & Dòng vốn', weight: 0.13, anchor: 'Thucydides 3.82 (Stasis) · Le Bon · Frankl (#93)' }
];

function parseArgs(argv) {
  let targetDate = null;
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === '--date' && argv[i + 1]) {
      targetDate = String(argv[i + 1]).trim();
      i++;
    } else if (argv[i].startsWith('--date=')) {
      targetDate = argv[i].slice('--date='.length).trim();
    }
  }
  if (targetDate !== null && !DATE_RE.test(targetDate)) {
    throw new Error(`Invalid --date value: "${targetDate}" (expected YYYY-MM-DD)`);
  }
  return { targetDate };
}

function readJson(filePath, required) {
  if (!fs.existsSync(filePath)) {
    if (required) throw new Error(`Missing required file: ${filePath}`);
    return null;
  }
  const raw = fs.readFileSync(filePath, 'utf8');
  return JSON.parse(raw);
}

function escHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function safeUrl(value) {
  if (typeof value !== 'string') return '';
  const trimmed = value.trim();
  if (/^https?:\/\/\S+$/i.test(trimmed)) {
    return trimmed;
  }
  return '';
}

function clamp(n, lo, hi) {
  return Math.max(lo, Math.min(hi, n));
}

function toFiniteNumber(value, fallback) {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
}

function normalizeLevel(level, score) {
  const s = String(level || '').trim().toUpperCase();
  if (s === 'CAO' || s === 'HIGH') {
    return { key: 'high', label: 'CAO', display: 'Cảnh báo Cao', colorVar: 'var(--signal)', softVar: 'var(--signal-soft)' };
  }
  if (s === 'THEO DÕI' || s === 'THEO DOI' || s === 'WATCH') {
    return { key: 'watch', label: 'THEO DÕI', display: 'Theo dõi', colorVar: 'var(--gold)', softVar: 'var(--gold-soft)' };
  }
  if (s === 'ỔN ĐỊNH' || s === 'ON DINH' || s === 'LOW' || s === 'CALM') {
    return { key: 'calm', label: 'ỔN ĐỊNH', display: 'Ổn định', colorVar: 'var(--ok)', softVar: 'var(--ok-soft)' };
  }
  const num = toFiniteNumber(score, 0);
  if (num >= 65) return { key: 'high', label: 'CAO', display: 'Cảnh báo Cao', colorVar: 'var(--signal)', softVar: 'var(--signal-soft)' };
  if (num >= 40) return { key: 'watch', label: 'THEO DÕI', display: 'Theo dõi', colorVar: 'var(--gold)', softVar: 'var(--gold-soft)' };
  return { key: 'calm', label: 'ỔN ĐỊNH', display: 'Ổn định', colorVar: 'var(--ok)', softVar: 'var(--ok-soft)' };
}

function formatScore(value) {
  const n = toFiniteNumber(value, 0);
  return Math.round(clamp(n, 0, 100));
}

function formatDelta(delta) {
  if (delta === null || delta === undefined || delta === '') {
    return { text: 'Cơ sở', cls: 'delta-flat', raw: 0, isNull: true };
  }
  const n = Number(delta);
  if (!Number.isFinite(n)) {
    return { text: escHtml(String(delta)), cls: 'delta-flat', raw: 0, isNull: true };
  }
  const rounded = Math.round(n * 10) / 10;
  if (rounded > 0) {
    return { text: `+${rounded % 1 === 0 ? rounded.toFixed(0) : rounded.toFixed(1)}`, cls: 'delta-up', raw: rounded, isNull: false };
  }
  if (rounded < 0) {
    return { text: `${rounded % 1 === 0 ? rounded.toFixed(0) : rounded.toFixed(1)}`, cls: 'delta-down', raw: rounded, isNull: false };
  }
  return { text: '0.0', cls: 'delta-flat', raw: 0, isNull: false };
}

function formatValueWithUnit(val, unit) {
  const n = Number(val);
  if (!Number.isFinite(n)) return '—';
  const u = String(unit || '').trim();
  const abs = Math.abs(n);
  let numStr;
  if (abs >= 1000) {
    numStr = n.toLocaleString('en-US', { maximumFractionDigits: abs >= 10000 ? 0 : 1 });
  } else if (abs >= 100) {
    numStr = n.toFixed(1);
  } else if (Number.isInteger(n) && (u === '' || u === 'CVE' || u === 'sự kiện')) {
    numStr = String(n);
  } else {
    numStr = n.toFixed(2).replace(/\.00$/, '');
  }
  if (u === '$') return `$${numStr}`;
  if (u === '%') return `${numStr}%`;
  return u ? `${numStr} ${u}` : numStr;
}

function shortDate(d) {
  const s = String(d || '').trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s.slice(5);
  return s;
}

function sanitizeId(raw, fallback) {
  const s = String(raw || '').toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^-+|-+$/g, '');
  return s || fallback;
}

function getArchiveDates(currentDate) {
  const set = new Set();
  if (DATE_RE.test(currentDate)) set.add(currentDate);
  if (fs.existsSync(ARCHIVE_DIR)) {
    for (const file of fs.readdirSync(ARCHIVE_DIR)) {
      const m = file.match(/^(\d{4}-\d{2}-\d{2})\.html$/);
      if (m) set.add(m[1]);
    }
  }
  return Array.from(set).sort((a, b) => (a < b ? 1 : a > b ? -1 : 0));
}

function renderGaugeSvg(score, levelMeta, uncertainty) {
  const s = formatScore(score);
  // Semi-circle centered at (150, 148) with radius 112
  const cx = 150;
  const cy = 148;
  const r = 112;
  const arcLen = Math.PI * r; // ~351.858
  const targetOffset = arcLen * (1 - s / 100);

  // Subtle tick marks for 0, 20, 40, 65, 80, 100
  const ticks = [0, 20, 40, 65, 80, 100].map((v) => {
    const angle = Math.PI - (v / 100) * Math.PI;
    const isZone = v === 40 || v === 65;
    const inner = r - (isZone ? 16 : 11);
    const outer = r + (isZone ? 10 : 7);
    const x1 = (cx + Math.cos(angle) * inner).toFixed(1);
    const y1 = (cy - Math.sin(angle) * inner).toFixed(1);
    const x2 = (cx + Math.cos(angle) * outer).toFixed(1);
    const y2 = (cy - Math.sin(angle) * outer).toFixed(1);
    const stroke = isZone ? (v === 65 ? 'var(--signal)' : 'var(--gold)') : 'var(--rule-strong)';
    const sw = isZone ? 2 : 1.25;
    return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${stroke}" stroke-width="${sw}" stroke-linecap="round" opacity="${isZone ? '0.9' : '0.65'}" />`;
  }).join('');

  // Zone guide arc segments (thin outer whisper ring)
  function arcSegment(startPct, endPct, color, radiusOverride, widthOverride, opacityOverride) {
    const a1 = Math.PI - (clamp(startPct, 0, 100) / 100) * Math.PI;
    const a2 = Math.PI - (clamp(endPct, 0, 100) / 100) * Math.PI;
    const ro = radiusOverride !== undefined ? radiusOverride : r + 15;
    const sw = widthOverride !== undefined ? widthOverride : 3;
    const op = opacityOverride !== undefined ? opacityOverride : '0.45';
    const x1 = (cx + Math.cos(a1) * ro).toFixed(2);
    const y1 = (cy - Math.sin(a1) * ro).toFixed(2);
    const x2 = (cx + Math.cos(a2) * ro).toFixed(2);
    const y2 = (cy - Math.sin(a2) * ro).toFixed(2);
    return `<path d="M ${x1} ${y1} A ${ro} ${ro} 0 0 1 ${x2} ${y2}" fill="none" stroke="${color}" stroke-width="${sw}" stroke-linecap="butt" opacity="${op}" />`;
  }

  let ciArc = '';
  let ariaCi = '';
  if (uncertainty && Number.isFinite(Number(uncertainty.ci_low)) && Number.isFinite(Number(uncertainty.ci_high))) {
    const ciLo = clamp(Number(uncertainty.ci_low), 0, 100);
    const ciHi = clamp(Number(uncertainty.ci_high), 0, 100);
    if (ciHi > ciLo) {
      ciArc = arcSegment(ciLo, ciHi, levelMeta.colorVar, r, 26, '0.22');
      ariaCi = `, khoảng tin cậy 80% từ ${Math.round(ciLo)} đến ${Math.round(ciHi)}`;
    }
  }

  // Indicator needle dot on the arc
  const needleAngle = Math.PI - (s / 100) * Math.PI;
  const nx = (cx + Math.cos(needleAngle) * r).toFixed(2);
  const ny = (cy - Math.sin(needleAngle) * r).toFixed(2);

  return `
  <svg class="gauge-svg" viewBox="0 0 300 176" role="img" aria-label="Điểm rủi ro tổng hợp ${s} trên 100, mức ${escHtml(levelMeta.label)}${ariaCi}">
    <defs>
      <linearGradient id="ci-gauge-grad" x1="0%" y1="100%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="var(--ok)" />
        <stop offset="52%" stop-color="var(--gold)" />
        <stop offset="100%" stop-color="var(--signal)" />
      </linearGradient>
    </defs>
    ${arcSegment(0, 39.2, 'var(--ok)')}
    ${arcSegment(40.4, 64.2, 'var(--gold)')}
    ${arcSegment(65.4, 100, 'var(--signal)')}
    <path d="M 38 148 A 112 112 0 0 1 262 148" fill="none" stroke="var(--surface-2)" stroke-width="18" stroke-linecap="round" />
    ${ciArc}
    <path
      class="gauge-arc"
      d="M 38 148 A 112 112 0 0 1 262 148"
      fill="none"
      stroke="${levelMeta.colorVar}"
      stroke-width="18"
      stroke-linecap="round"
      stroke-dasharray="${arcLen.toFixed(2)}"
      stroke-dashoffset="${arcLen.toFixed(2)}"
      data-target-offset="${targetOffset.toFixed(2)}"
    />
    ${ticks}
    <circle class="gauge-dot" cx="${nx}" cy="${ny}" r="5.5" fill="var(--surface)" stroke="${levelMeta.colorVar}" stroke-width="3" />
    <text x="36" y="170" text-anchor="middle" class="gauge-edge">0</text>
    <text x="264" y="170" text-anchor="middle" class="gauge-edge">100</text>
    <text x="150" y="122" text-anchor="middle" class="gauge-score">${s}</text>
    <text x="150" y="144" text-anchor="middle" class="gauge-denom">/ 100 CHỈ SỐ TỔNG HỢP</text>
  </svg>`;
}

function renderMacroTape(tape) {
  const items = Array.isArray(tape) ? tape.slice(0, 4) : [];
  if (!items.length) return '';
  return `
  <section class="macro-tape" aria-label="Chỉ số vĩ mô nhanh">
    ${items.map((item) => {
      const deltaStr = item.delta === null || item.delta === undefined ? '' : String(item.delta).trim();
      let deltaCls = 'tape-delta-flat';
      if (/^[+]/.test(deltaStr) || /\+[0-9]/.test(deltaStr)) deltaCls = 'tape-delta-up';
      else if (/^[-]/.test(deltaStr) || /-[0-9]/.test(deltaStr)) deltaCls = 'tape-delta-down';
      else if (/live/i.test(deltaStr)) deltaCls = 'tape-delta-live';
      return `
      <div class="tape-tile">
        <div class="tape-label">${escHtml(item.label || '')}</div>
        <div class="tape-value">${escHtml(item.value !== undefined && item.value !== null ? item.value : '—')}</div>
        <div class="tape-foot">
          ${deltaStr ? `<span class="tape-delta ${deltaCls}">${escHtml(deltaStr)}</span>` : '<span class="tape-delta tape-delta-flat">—</span>'}
          <span class="tape-sub">${escHtml(item.sub || '')}</span>
        </div>
      </div>`;
    }).join('')}
  </section>`;
}

function renderSparkline(sparkline, cardId, levelMeta) {
  const rawPoints = sparkline && Array.isArray(sparkline.points) ? sparkline.points : [];
  const points = rawPoints
    .map((p) => ({ d: String(p && p.d ? p.d : ''), v: Number(p && p.v) }))
    .filter((p) => Number.isFinite(p.v));

  const label = (sparkline && sparkline.label) ? sparkline.label : 'Chuỗi 30 ngày';
  const unit = (sparkline && sparkline.unit) ? sparkline.unit : '';

  if (points.length === 0) {
    return `
    <div class="spark-box">
      <div class="spark-head">
        <span class="spark-label">${escHtml(label)}</span>
        <span class="spark-latest">—</span>
      </div>
      <div class="spark-empty">Đang tích lũy dữ liệu chuỗi thời gian</div>
    </div>`;
  }

  const values = points.map((p) => p.v);
  const minVal = Math.min(...values);
  const maxVal = Math.max(...values);
  const latest = points[points.length - 1];
  const first = points[0];
  const range = maxVal - minVal || Math.max(Math.abs(maxVal) * 0.05, 1);

  const w = 420;
  const h = 92;
  const padX = 8;
  const padY = 12;
  const plotW = w - padX * 2;
  const plotH = h - padY * 2;

  const coords = points.map((p, idx) => {
    const x = points.length === 1 ? w / 2 : padX + (idx / (points.length - 1)) * plotW;
    const norm = maxVal === minVal ? 0.5 : (p.v - minVal) / range;
    const y = padY + (1 - norm) * plotH;
    return { x, y };
  });

  const linePath = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ');
  const areaPath = points.length > 1
    ? `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${(h - 2).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(h - 2).toFixed(1)} Z`
    : '';
  const lastPt = coords[coords.length - 1];
  const avgY = (padY + (1 - (values.reduce((a, b) => a + b, 0) / values.length - minVal) / range) * plotH).toFixed(1);
  const gradId = `spark-grad-${sanitizeId(cardId, 'ind')}`;

  return `
  <div class="spark-box">
    <div class="spark-head">
      <span class="spark-label">${escHtml(label)}</span>
      <span class="spark-latest">${escHtml(formatValueWithUnit(latest.v, unit))}</span>
    </div>
    <svg class="spark-svg" viewBox="0 0 ${w} ${h}" role="img" aria-label="Biểu đồ ${escHtml(label)}, thấp nhất ${escHtml(formatValueWithUnit(minVal, unit))}, cao nhất ${escHtml(formatValueWithUnit(maxVal, unit))}, mới nhất ${escHtml(formatValueWithUnit(latest.v, unit))}">
      <defs>
        <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${levelMeta.colorVar}" stop-opacity="0.30" />
          <stop offset="100%" stop-color="${levelMeta.colorVar}" stop-opacity="0.01" />
        </linearGradient>
      </defs>
      <line x1="${padX}" y1="${avgY}" x2="${w - padX}" y2="${avgY}" stroke="var(--rule-strong)" stroke-width="1" stroke-dasharray="3 4" opacity="0.65" />
      ${areaPath ? `<path d="${areaPath}" fill="url(#${gradId})" />` : ''}
      ${points.length > 1
        ? `<path d="${linePath}" fill="none" stroke="${levelMeta.colorVar}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" />`
        : `<line x1="${padX}" y1="${lastPt.y.toFixed(1)}" x2="${w - padX}" y2="${lastPt.y.toFixed(1)}" stroke="${levelMeta.colorVar}" stroke-width="1.8" stroke-dasharray="4 4" />`}
      <circle cx="${lastPt.x.toFixed(1)}" cy="${lastPt.y.toFixed(1)}" r="4.6" fill="var(--surface)" stroke="${levelMeta.colorVar}" stroke-width="2.5" />
    </svg>
    <div class="spark-meta">
      <span class="spark-bound">${escHtml(shortDate(first.d))}</span>
      <span class="spark-range">Min <strong>${escHtml(formatValueWithUnit(minVal, unit))}</strong> · Max <strong>${escHtml(formatValueWithUnit(maxVal, unit))}</strong></span>
      <span class="spark-bound">${escHtml(shortDate(latest.d))}</span>
    </div>
  </div>`;
}

function renderSilverFrameworkSection(data, indicators) {
  const sf = data && data.silver_framework && typeof data.silver_framework === 'object' ? data.silver_framework : null;
  if (!sf) return '';
  const bay = sf.bayesian || {};
  const unc = sf.uncertainty || {};
  const cpl = sf.coupling || {};
  const tw = bay.scenario_taiwan_27 || null;
  const channels = Array.isArray(bay.channels) ? bay.channels : [];

  const shiftVal = Number(bay.posterior_shift);
  const shiftCls = Number.isFinite(shiftVal) && shiftVal > 0 ? 'delta-up' : (Number.isFinite(shiftVal) && shiftVal < 0 ? 'delta-down' : 'delta-flat');
  const shiftTxt = Number.isFinite(shiftVal) ? (shiftVal > 0 ? `+${shiftVal}` : `${shiftVal}`) : '0';
  const weightPct = Number.isFinite(Number(bay.evidence_weight)) ? `${Math.round(Number(bay.evidence_weight) * 100)}%` : '—';

  const channelsHtml = channels.map((ch) => {
    const dir = ch.direction === 'up' ? 'up' : (ch.direction === 'down' ? 'down' : 'flat');
    const arrow = dir === 'up' ? '▲' : (dir === 'down' ? '▼' : '●');
    return `
      <div class="bay-channel dir-${dir}">
        <div class="bc-head">
          <span class="bc-name"><i class="bc-arrow" aria-hidden="true">${arrow}</i> ${escHtml(ch.name || '')}</span>
          <span class="bc-rel">${escHtml(ch.reliability || '')}</span>
        </div>
        <div class="bc-reading">${escHtml(ch.reading || '')}</div>
      </div>`;
  }).join('');

  const twHtml = tw ? `
    <div class="tw-bay-bar">
      <div class="tw-bay-top">
        <span class="tw-bay-kicker">KIỂM TRA KỊCH BẢN ĐÀI LOAN '27 (LOG-ODDS BAYESIAN)</span>
        <span class="tw-bay-lr mono">LR ${escHtml(tw.likelihood_ratio)}×</span>
      </div>
      <div class="tw-bay-vals mono">
        <span>Polymarket (Tiền thật): <strong>${escHtml(tw.market_prior_pct)}%</strong></span>
        <span class="tw-bay-sep" aria-hidden="true">→</span>
        <span>Bayesian cấu trúc: <strong>${escHtml(tw.posterior_pct)}%</strong></span>
        <span class="tw-bay-band">(khoảng ${escHtml(tw.band_low_pct)}%–${escHtml(tw.band_high_pct)}%)</span>
      </div>
      ${tw.note ? `<p class="tw-bay-note">${escHtml(tw.note)}</p>` : ''}
    </div>` : '';

  const cplKey = cpl.level_key === 'high' ? 'high' : (cpl.level_key === 'watch' ? 'watch' : 'calm');
  const sortedDots = (Array.isArray(indicators) ? indicators : []).map((ind) => {
    const sc = formatScore(ind.score);
    const lvl = normalizeLevel(ind.level, sc);
    return `<span class="breadth-dot bd-${lvl.key}" title="#${escHtml(ind.num)} ${escHtml(ind.name)}: ${sc}/100">${String(ind.num || '').padStart(2, '0')}</span>`;
  }).join('');

  const domains = cpl.domains && typeof cpl.domains === 'object' ? cpl.domains : {};
  const domainLabels = [
    { key: 'finance', label: 'Tài chính' },
    { key: 'physical', label: 'Vật lý/Vận tải' },
    { key: 'security', label: 'An ninh/Răn đe' },
    { key: 'cyber', label: 'Hạ tầng mạng' }
  ];
  const domainChips = domainLabels.map((d) => {
    const active = Boolean(domains[d.key]);
    return `<span class="dom-chip ${active ? 'dom-active' : ''}">${active ? '● ' : '○ '}${escHtml(d.label)}</span>`;
  }).join('');

  return `
  <section class="panel-section silver-section" id="silver-framework" aria-labelledby="silver-heading">
    <div class="section-head">
      <div>
        <span class="section-kicker">PHƯƠNG PHÁP LUẬN NATE SILVER · SIGNAL &amp; NOISE</span>
        <h2 id="silver-heading">Cập nhật Bayesian &amp; Cộng hưởng Rủi ro</h2>
      </div>
      <p class="section-note">Không dự báo điểm đơn lẻ — lượng hóa độ bất định, kiểm chứng chéo nguồn và rủi ro tương quan.</p>
    </div>

    <div class="silver-grid">
      <div class="silver-card bay-card">
        <div class="silver-card-head">
          <span class="card-subhead">Cập nhật Bayesian (Prior → Bằng chứng → Posterior)</span>
          <span class="mono silver-meta-chip">${escHtml(bay.hard_feeds_ok || 0)}/${escHtml(bay.hard_feeds_total || 0)} nguồn cứng OK</span>
        </div>

        <div class="bay-flow" aria-label="Luồng cập nhật Bayesian">
          <div class="bay-step">
            <span class="bs-label">PRIOR (NIỀM TIN ĐẦU)</span>
            <span class="bs-val mono">${escHtml(bay.prior_score !== undefined ? bay.prior_score : '—')}</span>
            <span class="bs-sub">${escHtml(bay.prior_source || '')}</span>
          </div>
          <div class="bay-op" aria-hidden="true">+</div>
          <div class="bay-step">
            <span class="bs-label">BẰNG CHỨNG MỚI</span>
            <span class="bs-val mono">${escHtml(bay.evidence_score !== undefined ? bay.evidence_score : '—')}</span>
            <span class="bs-sub">Trọng số bằng chứng ${escHtml(weightPct)}</span>
          </div>
          <div class="bay-op" aria-hidden="true">→</div>
          <div class="bay-step bs-post">
            <span class="bs-label">POSTERIOR (CẬP NHẬT)</span>
            <span class="bs-val mono">${escHtml(bay.posterior_score !== undefined ? bay.posterior_score : '—')}</span>
            <span class="delta-pill ${shiftCls}">${escHtml(shiftTxt)} điểm</span>
          </div>
        </div>

        <div class="bay-channels">
          ${channelsHtml}
        </div>
        ${twHtml}
      </div>

      <div class="silver-card cpl-card">
        <div class="silver-card-head">
          <span class="card-subhead">Cộng hưởng Hệ thống (Dry-Forest Check)</span>
          <span class="level-badge badge-${cplKey}">${escHtml(cpl.level_label || 'CỤC BỘ')}</span>
        </div>

        <div class="cpl-breadth">
          <div class="breadth-dots" aria-label="Phân bổ mức rủi ro 7 chỉ báo">${sortedDots}</div>
          <div class="breadth-stats mono">
            <span class="bst-high"><strong>${escHtml(cpl.high_count || 0)}</strong> CAO</span>
            <span class="bst-watch"><strong>${escHtml(cpl.watch_count || 0)}</strong> THEO DÕI</span>
            <span class="bst-calm"><strong>${escHtml(cpl.calm_count || 0)}</strong> ỔN ĐỊNH</span>
          </div>
        </div>

        <div class="dom-row">
          <span class="dom-count mono">${escHtml(cpl.domains_elevated || 0)}/4 nhánh độc lập đang CAO:</span>
          <div class="dom-chips">${domainChips}</div>
        </div>

        <p class="cpl-summary">${escHtml(cpl.summary || '')}</p>

        <div class="unc-box">
          <div class="unc-head">
            <span class="card-subhead">Độ phân tán Ensemble &amp; Khoảng bất định 80%</span>
            <span class="mono unc-disp">${escHtml(unc.dispersion_label || '')}</span>
          </div>
          <div class="unc-metrics">
            <div class="unc-metric">
              <span class="mp-label">Độ lệch σ</span>
              <span class="mp-val">${escHtml(unc.weighted_std !== undefined ? unc.weighted_std : '—')} đ</span>
            </div>
            <div class="unc-metric">
              <span class="mp-label">Biên 80%</span>
              <span class="mp-val">${escHtml(unc.ci_low)}–${escHtml(unc.ci_high)} (±${escHtml(unc.margin)})</span>
            </div>
            <div class="unc-metric">
              <span class="mp-label">Dải Min–Max</span>
              <span class="mp-val">${escHtml(unc.score_min)}–${escHtml(unc.score_max)}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>`;
}

function renderCalibrationSection(data) {
  const cal = data && data.calibration && typeof data.calibration === 'object' ? data.calibration : null;
  if (!cal || !Array.isArray(cal.hypotheses) || !cal.hypotheses.length) return '';
  const summary = cal.brier_summary || {};
  const openCount = Number(summary.open_count || 0);
  const resolvedCount = Number(summary.resolved_count || 0);
  const avgBrier = summary.avg_brier_score;
  const refRand = summary.reference_random !== undefined ? summary.reference_random : 0.25;

  const summaryPill = avgBrier !== null && avgBrier !== undefined && Number.isFinite(Number(avgBrier))
    ? `<span class="health-pill ${Number(avgBrier) < Number(refRand) ? 'hp-ok' : 'hp-warn'}">Brier TB: ${Number(avgBrier).toFixed(3)} · ${resolvedCount} đã chốt (mốc ${refRand})</span>`
    : `<span class="health-pill hp-neutral">Đang tích lũy mẫu · ${openCount} giả thuyết mở · Mốc đoán mò = ${refRand}</span>`;

  const cardsHtml = cal.hypotheses.map((h) => {
    const isResolved = h.status === 'resolved';
    const outcome = h.outcome;
    let statusBadge = '<span class="cal-status cal-open">ĐANG MỞ</span>';
    if (isResolved) {
      statusBadge = outcome === 1
        ? `<span class="cal-status cal-yes">ĐÃ XẢY RA · Brier ${Number(h.brier_score).toFixed(3)}</span>`
        : `<span class="cal-status cal-no">KHÔNG XẢY RA · Brier ${Number(h.brier_score).toFixed(3)}</span>`;
    }
    const prior = toFiniteNumber(h.initial_prior_pct, 0);
    const post = toFiniteNumber(h.posterior_pct, prior);
    const diff = Math.round((post - prior) * 10) / 10;
    const diffTxt = diff > 0 ? `+${diff.toFixed(1)}%` : (diff < 0 ? `${diff.toFixed(1)}%` : '0.0%');
    const diffCls = diff > 0 ? 'cal-d-up' : (diff < 0 ? 'cal-d-down' : 'cal-d-flat');

    return `
      <article class="cal-card ${isResolved ? 'is-resolved' : ''}">
        <header class="cal-top">
          <div class="cal-id-group">
            <span class="ind-num">${escHtml(h.id || 'H')}</span>
            <span class="cal-ref">${escHtml(h.indicator_ref || '')}</span>
          </div>
          ${statusBadge}
        </header>
        <h3 class="cal-q">${escHtml(h.question || '')}</h3>
        <div class="cal-prob-row">
          <div class="cal-probs mono">
            <span class="cal-prior">Prior ${prior.toFixed(1)}%</span>
            <span class="tw-bay-sep" aria-hidden="true">→</span>
            <strong class="cal-post">Posterior ${post.toFixed(1)}%</strong>
            <span class="cal-diff ${diffCls}">${diffTxt}</span>
          </div>
          <div class="cal-bar" role="progressbar" aria-valuenow="${Math.round(post)}" aria-valuemin="0" aria-valuemax="100" aria-label="Xác suất hiện tại ${post.toFixed(1)}%">
            <span class="cal-bar-fill" style="width:${clamp(post, 0, 100)}%"></span>
            <span class="cal-bar-prior" style="left:${clamp(prior, 0, 100)}%" title="Prior ban đầu: ${prior.toFixed(1)}%"></span>
          </div>
        </div>
        <div class="cal-meta mono">
          <span>Hiện tại: <strong>${escHtml(h.current_metric || '—')}</strong></span>
          <span>Hạn: ${escHtml(h.deadline || '—')}</span>
        </div>
        <div class="cal-rule">Ngưỡng kiểm chứng: ${escHtml(h.resolution_rule || '')}</div>
      </article>`;
  }).join('');

  return `
  <section class="panel-section" id="calibration" aria-labelledby="calibration-heading">
    <div class="section-head">
      <div>
        <span class="section-kicker">KIỂM CHỨNG DỰ BÁO · LESS &amp; LESS WRONG</span>
        <h2 id="calibration-heading">Sổ Theo dõi Xác suất (Calibration &amp; Brier Log)</h2>
      </div>
      ${summaryPill}
    </div>
    <div class="cal-grid">
      ${cardsHtml}
    </div>
    <p class="cal-foot">Điểm Brier đo sai số xác suất từ <strong>0.00</strong> (hoàn hảo) đến <strong>1.00</strong> (sai hoàn toàn); đoán mò 50/50 cho mốc <strong>0.25</strong>. Mục tiêu của dự báo kiểu “Cáo” (Tetlock) là sai ngày càng ít hơn qua từng kỳ chốt hạn.</p>
  </section>`;
}

function renderIndicatorCard(ind, index) {
  const num = ind.num !== undefined && ind.num !== null ? Number(ind.num) : index + 1;
  const numLabel = String(num).padStart(2, '0');
  const id = sanitizeId(ind.id, `ind-${numLabel}`);
  const score = formatScore(ind.score);
  const levelMeta = normalizeLevel(ind.level, score);
  const delta = formatDelta(ind.delta);
  const weightPct = Number.isFinite(Number(ind.weight)) ? `${Math.round(Number(ind.weight) * 100)}%` : '—';
  const metrics = Array.isArray(ind.metrics) ? ind.metrics.slice(0, 6) : [];
  const headlines = Array.isArray(ind.headlines) ? ind.headlines.slice(0, 4) : [];
  const noiseId = `noise-${id}`;

  const metricsHtml = metrics.length ? `
    <div class="metric-pills">
      ${metrics.map((m) => `
        <div class="metric-pill">
          <span class="mp-label">${escHtml(m.label || '')}</span>
          <span class="mp-val">${escHtml(m.value !== undefined && m.value !== null ? m.value : '—')}</span>
          ${m.change ? `<span class="mp-chg">${escHtml(m.change)}</span>` : ''}
        </div>`).join('')}
    </div>` : '';

  const headlinesHtml = headlines.length ? `
    <div class="card-news">
      <div class="card-subhead">Tín hiệu báo chí &amp; OSINT gần nhất</div>
      <ul class="news-list">
        ${headlines.map((h) => {
          const url = safeUrl(h.url);
          const title = escHtml(h.title || 'Nguồn liên quan');
          const metaParts = [h.source, h.date].filter(Boolean).map(escHtml).join(' · ');
          const titleNode = url
            ? `<a href="${escHtml(url)}" target="_blank" rel="noopener noreferrer">${title}<span class="ext-arrow" aria-hidden="true"> ↗</span></a>`
            : `<span>${title}</span>`;
          return `
          <li>
            ${titleNode}
            ${metaParts ? `<span class="news-meta">${metaParts}</span>` : ''}
          </li>`;
        }).join('')}
      </ul>
    </div>` : `
    <div class="card-news">
      <div class="card-subhead">Tín hiệu báo chí &amp; OSINT gần nhất</div>
      <p class="news-empty">Chưa có tin tức mới phù hợp trong kỳ quét này.</p>
    </div>`;

  const noiseHtml = ind.noise_note ? `
    <div class="noise-wrap">
      <button type="button" class="noise-toggle" aria-expanded="false" aria-controls="${escHtml(noiseId)}" data-noise-target="${escHtml(noiseId)}">
        <span class="noise-dot" aria-hidden="true"></span>
        <span class="noise-toggle-text">Xem Nhiễu cần bỏ qua (Noise)</span>
        <span class="noise-chev" aria-hidden="true">▾</span>
      </button>
      <div id="${escHtml(noiseId)}" class="noise-panel" hidden>
        <div class="noise-panel-label">NHIỄU CẦN BỎ QUA</div>
        <p>${escHtml(ind.noise_note)}</p>
      </div>
    </div>` : '';

  return `
  <article class="ind-card level-${levelMeta.key}" data-level="${levelMeta.key}" data-num="${num}" data-score="${score}" data-id="${escHtml(id)}">
    <header class="ind-top">
      <div class="ind-ident">
        <span class="ind-num">${escHtml(numLabel)}</span>
        <span class="ind-weight">Trọng số ${escHtml(weightPct)}</span>
      </div>
      <span class="level-badge badge-${levelMeta.key}">${escHtml(levelMeta.label)}</span>
    </header>

    <div class="ind-titles">
      <h3 class="ind-name">${escHtml(ind.name || `Chỉ báo ${numLabel}`)}</h3>
      ${ind.en_name ? `<div class="ind-en">${escHtml(ind.en_name)}</div>` : ''}
    </div>

    <div class="ind-score-row">
      <div class="ind-score-main">
        <span class="ind-score-val" style="color:${levelMeta.colorVar}">${score}</span>
        <span class="ind-score-max">/100</span>
        <span class="delta-pill ${delta.cls}">${delta.isNull ? escHtml(delta.text) : `${escHtml(delta.text)} điểm`}</span>
      </div>
      <div class="score-bar" role="progressbar" aria-valuenow="${score}" aria-valuemin="0" aria-valuemax="100" aria-label="Điểm rủi ro ${score}/100">
        <span class="score-fill" style="width:${score}%;background:${levelMeta.colorVar}"></span>
        <span class="score-tick" style="left:40%" title="Ngưỡng Theo dõi: 40"></span>
        <span class="score-tick" style="left:65%" title="Ngưỡng Cao: 65"></span>
      </div>
    </div>

    ${metricsHtml}
    ${renderSparkline(ind.sparkline, id, levelMeta)}

    ${ind.signal_quality ? `
    <div class="sq-strip sq-${escHtml(ind.signal_quality.tag_key || 'mixed')}" title="${escHtml(ind.signal_quality.tag_note || '')}">
      <div class="sq-top">
        <span class="sq-tag sq-tag-${escHtml(ind.signal_quality.tag_key || 'mixed')}">${escHtml(ind.signal_quality.tag_label || '')}</span>
        <span class="sq-ratio mono">Cứng ${escHtml(ind.signal_quality.hard_pct)}% · Báo chí ${escHtml(ind.signal_quality.media_pct)}%</span>
      </div>
      <div class="sq-bar" aria-hidden="true">
        <span class="sq-bar-hard" style="width:${clamp(Number(ind.signal_quality.hard_pct), 0, 100)}%"></span>
        <span class="sq-bar-media" style="width:${clamp(Number(ind.signal_quality.media_pct), 0, 100)}%"></span>
      </div>
      ${ind.signal_quality.tag_note ? `<div class="sq-note">${escHtml(ind.signal_quality.tag_note)}</div>` : ''}
    </div>` : ''}

    ${ind.signal_summary ? `
    <div class="signal-box">
      <span class="signal-kicker">TÍN HIỆU THỰC ĐỊA</span>
      <p>${escHtml(ind.signal_summary)}</p>
    </div>` : ''}

    ${noiseHtml}
    ${headlinesHtml}

    <footer class="ind-foot">
      <span class="book-anchor" title="Mỏ neo sách tham chiếu">§ ${escHtml(ind.book_anchor || 'Signal and Noise 2027')}</span>
    </footer>
  </article>`;
}

function normalizeHistory(historyRaw, currentData) {
  const byDate = new Map();
  if (Array.isArray(historyRaw)) {
    for (const entry of historyRaw) {
      if (!entry || !DATE_RE.test(String(entry.date || ''))) continue;
      byDate.set(String(entry.date), {
        date: String(entry.date),
        composite_score: toFiniteNumber(entry.composite_score, 0),
        ci_low: entry.ci_low !== undefined && entry.ci_low !== null ? toFiniteNumber(entry.ci_low, null) : null,
        ci_high: entry.ci_high !== undefined && entry.ci_high !== null ? toFiniteNumber(entry.ci_high, null) : null,
        posterior_score: entry.posterior_score !== undefined && entry.posterior_score !== null ? toFiniteNumber(entry.posterior_score, null) : null,
        scores: entry.scores && typeof entry.scores === 'object' ? entry.scores : {}
      });
    }
  }
  if (currentData && DATE_RE.test(String(currentData.date || ''))) {
    const scoresObj = {};
    if (Array.isArray(currentData.indicators)) {
      for (const ind of currentData.indicators) {
        if (ind && ind.id) scoresObj[ind.id] = formatScore(ind.score);
      }
    }
    const sfUnc = (currentData.silver_framework && currentData.silver_framework.uncertainty) || {};
    const sfBay = (currentData.silver_framework && currentData.silver_framework.bayesian) || {};
    const dKey = String(currentData.date);
    if (!byDate.has(dKey)) {
      byDate.set(dKey, {
        date: dKey,
        composite_score: formatScore(currentData.composite_score),
        ci_low: sfUnc.ci_low !== undefined ? toFiniteNumber(sfUnc.ci_low, null) : null,
        ci_high: sfUnc.ci_high !== undefined ? toFiniteNumber(sfUnc.ci_high, null) : null,
        posterior_score: sfBay.posterior_score !== undefined ? toFiniteNumber(sfBay.posterior_score, null) : null,
        scores: scoresObj
      });
    } else {
      const existing = byDate.get(dKey);
      if (existing.ci_low === null && sfUnc.ci_low !== undefined) existing.ci_low = toFiniteNumber(sfUnc.ci_low, null);
      if (existing.ci_high === null && sfUnc.ci_high !== undefined) existing.ci_high = toFiniteNumber(sfUnc.ci_high, null);
      if (existing.posterior_score === null && sfBay.posterior_score !== undefined) existing.posterior_score = toFiniteNumber(sfBay.posterior_score, null);
    }
  }
  return Array.from(byDate.values()).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
}

function renderHistorySection(historyList, indicators) {
  const points = historyList.slice(-60);
  const w = 760;
  const h = 216;
  const padL = 42;
  const padR = 20;
  const padT = 18;
  const padB = 34;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  const yFor = (val) => padT + (1 - clamp(val, 0, 100) / 100) * plotH;

  // Threshold bands
  const bands = `
    <rect x="${padL}" y="${yFor(100).toFixed(1)}" width="${plotW}" height="${(yFor(65) - yFor(100)).toFixed(1)}" fill="var(--signal)" opacity="0.065" />
    <rect x="${padL}" y="${yFor(65).toFixed(1)}" width="${plotW}" height="${(yFor(40) - yFor(65)).toFixed(1)}" fill="var(--gold)" opacity="0.06" />
    <rect x="${padL}" y="${yFor(40).toFixed(1)}" width="${plotW}" height="${(yFor(0) - yFor(40)).toFixed(1)}" fill="var(--ok)" opacity="0.05" />
  `;

  const yGrid = [0, 25, 40, 65, 80, 100].map((v) => {
    const y = yFor(v).toFixed(1);
    const isThresh = v === 40 || v === 65;
    return `
      <line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="${isThresh ? (v === 65 ? 'var(--signal)' : 'var(--gold)') : 'var(--rule)'}" stroke-width="1" stroke-dasharray="${isThresh ? '4 4' : '2 4'}" opacity="${isThresh ? '0.6' : '0.8'}" />
      <text x="${padL - 8}" y="${(Number(y) + 4).toFixed(1)}" text-anchor="end" class="hist-axis">${v}</text>`;
  }).join('');

  let seriesSvg = '';
  let statusNote = '';

  if (points.length === 1) {
    const p = points[0];
    const x = padL + plotW / 2;
    const y = yFor(p.composite_score);
    const lvl = normalizeLevel(null, p.composite_score);
    let ciBandSvg = '';
    if (p.ci_low !== null && p.ci_high !== null) {
      const yHi = yFor(p.ci_high);
      const yLo = yFor(p.ci_low);
      ciBandSvg = `
        <line x1="${x.toFixed(1)}" y1="${yHi.toFixed(1)}" x2="${x.toFixed(1)}" y2="${yLo.toFixed(1)}" stroke="${lvl.colorVar}" stroke-width="14" stroke-linecap="round" opacity="0.2" />
        <line x1="${(x - 10).toFixed(1)}" y1="${yHi.toFixed(1)}" x2="${(x + 10).toFixed(1)}" y2="${yHi.toFixed(1)}" stroke="${lvl.colorVar}" stroke-width="1.6" opacity="0.7" />
        <line x1="${(x - 10).toFixed(1)}" y1="${yLo.toFixed(1)}" x2="${(x + 10).toFixed(1)}" y2="${yLo.toFixed(1)}" stroke="${lvl.colorVar}" stroke-width="1.6" opacity="0.7" />
        <text x="${(x + 16).toFixed(1)}" y="${(yHi + 4).toFixed(1)}" class="hist-axis">${Math.round(p.ci_high)}</text>
        <text x="${(x + 16).toFixed(1)}" y="${(yLo + 4).toFixed(1)}" class="hist-axis">${Math.round(p.ci_low)}</text>
      `;
    }
    const postPin = p.posterior_score !== null
      ? `<circle cx="${(x - 24).toFixed(1)}" cy="${yFor(p.posterior_score).toFixed(1)}" r="3.8" fill="var(--gold)" stroke="var(--surface)" stroke-width="1.5"><title>Posterior Bayesian: ${Math.round(p.posterior_score)}</title></circle>
         <text x="${(x - 32).toFixed(1)}" y="${(yFor(p.posterior_score) + 4).toFixed(1)}" text-anchor="end" class="hist-axis">Post ${Math.round(p.posterior_score)}</text>`
      : '';
    seriesSvg = `
      <line x1="${padL}" y1="${y.toFixed(1)}" x2="${w - padR}" y2="${y.toFixed(1)}" stroke="${lvl.colorVar}" stroke-width="1.6" stroke-dasharray="6 5" opacity="0.55" />
      ${ciBandSvg}
      ${postPin}
      <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="12" fill="${lvl.colorVar}" opacity="0.18" />
      <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5.5" fill="var(--surface)" stroke="${lvl.colorVar}" stroke-width="2.8" />
      <text x="${x.toFixed(1)}" y="${(Math.max(16, (p.ci_high !== null ? yFor(p.ci_high) : y) - 12)).toFixed(1)}" text-anchor="middle" class="hist-pin">${formatScore(p.composite_score)} điểm (Mốc cơ sở${p.ci_low !== null && p.ci_high !== null ? ` · 80%: ${Math.round(p.ci_low)}–${Math.round(p.ci_high)}` : ''})</text>
      <text x="${x.toFixed(1)}" y="${h - 10}" text-anchor="middle" class="hist-axis">${escHtml(p.date)}</text>
    `;
    statusNote = 'Đường lịch sử đang ở ngày cơ sở đầu tiên kèm thanh khoảng bất định 80% và mốc Posterior Bayesian. Mỗi snapshot mới sẽ nối thêm một điểm dữ liệu.';
  } else if (points.length > 1) {
    const coords = points.map((p, i) => ({
      x: padL + (i / (points.length - 1)) * plotW,
      y: yFor(p.composite_score),
      p
    }));
    const linePath = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ');
    const areaPath = `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${yFor(0).toFixed(1)} L ${coords[0].x.toFixed(1)} ${yFor(0).toFixed(1)} Z`;

    const bandCoords = coords.filter((c) => c.p.ci_low !== null && c.p.ci_high !== null);
    let corridorSvg = '';
    if (bandCoords.length >= 2) {
      const upper = bandCoords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${yFor(c.p.ci_high).toFixed(1)}`).join(' ');
      const lower = bandCoords.slice().reverse().map((c) => `L ${c.x.toFixed(1)} ${yFor(c.p.ci_low).toFixed(1)}`).join(' ');
      corridorSvg = `<path d="${upper} ${lower} Z" fill="var(--teal)" opacity="0.16" />`;
    }

    const postCoords = coords.filter((c) => c.p.posterior_score !== null);
    const postLineSvg = postCoords.length >= 2
      ? `<path d="${postCoords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${yFor(c.p.posterior_score).toFixed(1)}`).join(' ')}" fill="none" stroke="var(--gold)" stroke-width="1.8" stroke-dasharray="5 4" stroke-linejoin="round" stroke-linecap="round" />`
      : '';

    const step = Math.max(1, Math.ceil(coords.length / 6));
    const xLabels = coords
      .filter((_, i) => i === 0 || i === coords.length - 1 || i % step === 0)
      .map((c) => `<text x="${c.x.toFixed(1)}" y="${h - 10}" text-anchor="middle" class="hist-axis">${escHtml(shortDate(c.p.date))}</text>`)
      .join('');
    const dots = coords.map((c, i) => {
      const lvl = normalizeLevel(null, c.p.composite_score);
      const isLast = i === coords.length - 1;
      return `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="${isLast ? 5 : 3}" fill="var(--surface)" stroke="${lvl.colorVar}" stroke-width="${isLast ? 2.5 : 1.8}"><title>${escHtml(c.p.date)}: ${formatScore(c.p.composite_score)}/100${c.p.posterior_score !== null ? ` (Posterior ${Math.round(c.p.posterior_score)})` : ''}</title></circle>`;
    }).join('');
    seriesSvg = `
      <defs>
        <linearGradient id="ci-hist-grad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="var(--teal)" stop-opacity="0.24" />
          <stop offset="100%" stop-color="var(--teal)" stop-opacity="0.02" />
        </linearGradient>
      </defs>
      <path d="${areaPath}" fill="url(#ci-hist-grad)" />
      ${corridorSvg}
      ${postLineSvg}
      <path d="${linePath}" fill="none" stroke="var(--teal)" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" />
      ${dots}
      ${xLabels}
    `;
    statusNote = `Hiển thị ${points.length} snapshot đã ghi nhận (${points[0].date} → ${points[points.length - 1].date}). Vùng mờ: khoảng bất định 80%; đường đứt nét vàng: Posterior Bayesian.`;
  } else {
    statusNote = 'Chưa có dữ liệu lịch sử.';
  }

  // Compact 7-indicator score strip / heatmap across latest up to 14 dates
  const heatDates = historyList.slice(-14);
  const heatRows = (Array.isArray(indicators) ? indicators : []).map((ind) => {
    const numLabel = String(ind.num || '').padStart(2, '0');
    const shortName = String(ind.name || ind.id || '').split('&')[0].trim();
    const cells = heatDates.map((entry) => {
      const rawScore = entry.scores && entry.scores[ind.id] !== undefined ? Number(entry.scores[ind.id]) : null;
      if (rawScore === null || !Number.isFinite(rawScore)) {
        return `<td class="hm-cell hm-empty" title="${escHtml(entry.date)}: —">—</td>`;
      }
      const lvl = normalizeLevel(null, rawScore);
      return `<td class="hm-cell hm-${lvl.key}" title="${escHtml(entry.date)} · ${escHtml(ind.name)}: ${formatScore(rawScore)}/100">${formatScore(rawScore)}</td>`;
    }).join('');
    return `
      <tr>
        <th scope="row" class="hm-name"><span class="hm-num">${escHtml(numLabel)}</span> ${escHtml(shortName)}</th>
        ${cells}
      </tr>`;
  }).join('');

  return `
  <section class="panel-section" id="history" aria-labelledby="history-heading">
    <div class="section-head">
      <div>
        <div class="section-kicker">CHUỖI THỜI GIAN TỔNG HỢP</div>
        <h2 id="history-heading">Lịch sử điểm rủi ro</h2>
      </div>
      <div class="legend-inline" aria-label="Chú thích ngưỡng màu">
        <span><i class="lg-dot lg-calm"></i>0–39 Ổn định</span>
        <span><i class="lg-dot lg-watch"></i>40–64 Theo dõi</span>
        <span><i class="lg-dot lg-high"></i>65–100 Cao</span>
      </div>
    </div>

    <div class="hist-card">
      <div class="hist-chart-wrap">
        <svg class="hist-svg" viewBox="0 0 ${w} ${h}" role="img" aria-label="Biểu đồ lịch sử điểm rủi ro tổng hợp">
          ${bands}
          ${yGrid}
          ${seriesSvg}
        </svg>
      </div>
      <p class="hist-note">${escHtml(statusNote)}</p>

      ${heatDates.length && heatRows ? `
      <div class="hm-wrap">
        <table class="hm-table">
          <thead>
            <tr>
              <th scope="col" class="hm-col-label">7 Chỉ báo</th>
              ${heatDates.map((d) => `<th scope="col" class="hm-date">${escHtml(shortDate(d.date))}</th>`).join('')}
            </tr>
          </thead>
          <tbody>
            ${heatRows}
          </tbody>
        </table>
      </div>` : ''}
    </div>
  </section>`;
}

function renderMethodology(data, indicators) {
  const sources = Array.isArray(data.sources_status) ? data.sources_status : [];
  const okCount = sources.filter((s) => s && s.ok).length;
  const rowsSource = Array.isArray(indicators) && indicators.length
    ? indicators.map((ind, i) => ({
        num: ind.num !== undefined ? ind.num : i + 1,
        name: ind.name || ind.id,
        weight: Number.isFinite(Number(ind.weight)) ? Number(ind.weight) : 0,
        anchor: ind.book_anchor || '',
        score: formatScore(ind.score),
        level: normalizeLevel(ind.level, ind.score)
      }))
    : DEFAULT_WEIGHTS.map((w) => ({
        num: w.num,
        name: w.name,
        weight: w.weight,
        anchor: w.anchor,
        score: null,
        level: normalizeLevel(null, 0)
      }));

  const weightRows = rowsSource.map((r) => `
    <tr>
      <td data-label="#">${String(r.num).padStart(2, '0')}</td>
      <td data-label="Chỉ báo" class="meth-name">${escHtml(r.name)}</td>
      <td data-label="Trọng số" class="mono">${Math.round(r.weight * 100)}%</td>
      <td data-label="Mỏ neo">${escHtml(r.anchor || '—')}</td>
      <td data-label="Điểm hiện tại" class="mono">${r.score === null ? '—' : `<span class="mini-badge badge-${r.level.key}">${r.score}</span>`}</td>
    </tr>`).join('');

  const chipsHtml = sources.length
    ? `<div class="feed-chips">
        ${sources.map((s) => {
          const isOk = Boolean(s && s.ok);
          return `
          <div class="feed-chip ${isOk ? 'chip-ok' : 'chip-fb'}">
            <span class="chip-status">${isOk ? 'OK' : 'Fallback'}</span>
            <span class="chip-name">${escHtml(s && s.name ? s.name : 'Nguồn dữ liệu')}</span>
            ${s && s.note ? `<span class="chip-note">${escHtml(s.note)}</span>` : ''}
          </div>`;
        }).join('')}
      </div>`
    : '<p class="meth-empty">Chưa có báo cáo trạng thái nguồn dữ liệu.</p>';

  return `
  <section class="panel-section" id="methodology" aria-label="Phương pháp luận và trạng thái nguồn dữ liệu">
    <details class="meth-details">
      <summary class="meth-summary">
        <div class="meth-summary-left">
          <span class="section-kicker">MINH BẠCH HÓA MÔ HÌNH</span>
          <strong>Phương pháp tính điểm, trọng số &amp; sức khỏe nguồn dữ liệu</strong>
        </div>
        <span class="meth-summary-right">
          ${sources.length ? `<span class="health-pill ${okCount === sources.length ? 'hp-ok' : 'hp-warn'}">${okCount}/${sources.length} nguồn OK</span>` : ''}
          <span class="meth-chev" aria-hidden="true">▾</span>
        </span>
      </summary>

      <div class="meth-body">
        <p class="meth-intro">
          Mỗi chỉ báo được chấm trên thang <strong>0–100</strong> từ các biến số thị trường, xác suất tiền thật, dữ liệu an ninh mạng công khai và mật độ tín hiệu OSINT.
          Điểm tổng hợp là trung bình có trọng số của 7 chỉ báo (tổng trọng số = 100%).
          Ngưỡng phân loại: <strong>0–39 (Ổn định)</strong>, <strong>40–64 (Theo dõi)</strong>, <strong>65–100 (Cảnh báo Cao)</strong>.
        </p>

        <div class="meth-table-wrap">
          <table class="meth-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Chỉ báo</th>
                <th>Trọng số</th>
                <th>Mỏ neo lý thuyết / sách</th>
                <th>Điểm</th>
              </tr>
            </thead>
            <tbody>
              ${weightRows}
            </tbody>
          </table>
        </div>

        <div class="meth-principles">
          <div class="card-subhead">Nguyên tắc Dự báo Cáo vs. Nhím (The Signal and the Noise — Nate Silver)</div>
          <div class="mp-grid">
            <div class="mp-item">
              <strong>1. Forecast xác suất thay vì Prediction định mệnh</strong>
              <p>Điểm tổng hợp luôn đi kèm dải bất định 80% tính từ độ phân tán chéo 7 chỉ báo (σ) và tình trạng nguồn dữ liệu, tránh ảo giác chính xác tuyệt đối.</p>
            </div>
            <div class="mp-item">
              <strong>2. Tư duy Bayesian liên tục</strong>
              <p>Mọi phiên mới bắt đầu từ <em>Prior</em> (Posterior phiên trước hoặc mốc trung tính 50), rồi cập nhật có trọng số bằng 4 kênh bằng chứng độc lập.</p>
            </div>
            <div class="mp-item">
              <strong>3. Cộng hưởng &amp; Vòng phản hồi dương</strong>
              <p>Không giả định các rủi ro độc lập như khủng hoảng 2008. Mục <em>Dry-Forest Check</em> cảnh báo khi nhiều nhánh độc lập cùng vượt ngưỡng CAO.</p>
            </div>
            <div class="mp-item">
              <strong>4. Chống Khớp quá mức &amp; Dương tính giả</strong>
              <p>Giữ mô hình chấm điểm đơn giản, tách tỷ lệ dữ liệu cứng vs. báo chí (bộ lọc Ioannidis) và chấm điểm thực tế qua Brier Score để sai ngày càng ít.</p>
            </div>
          </div>
          <blockquote class="meth-quote">“All models are wrong, but some are useful.” — George E. P. Box · “Mục tiêu của dự báo là sai ngày càng ít hơn.” — Nate Silver</blockquote>
        </div>

        <div class="meth-feeds">
          <div class="card-subhead">Trạng thái nguồn dữ liệu (${okCount}/${sources.length} hoạt động trực tiếp)</div>
          ${chipsHtml}
        </div>
      </div>
    </details>
  </section>`;
}

function buildInlineScript() {
  return `(function () {
  var root = document.documentElement;
  var themeBtn = document.getElementById('theme-toggle');
  var themeMeta = document.querySelector('meta[name="theme-color"]');

  function applyTheme(next) {
    var t = next === 'paper' ? 'paper' : 'dark';
    root.setAttribute('data-theme', t);
    if (themeMeta) {
      themeMeta.setAttribute('content', t === 'paper' ? '#F7F4EC' : '#0B1114');
    }
    if (themeBtn) {
      var label = themeBtn.querySelector('.tb-theme-label');
      var icon = themeBtn.querySelector('.tb-theme-icon');
      if (label) label.textContent = t === 'paper' ? 'Dark' : 'Paper';
      if (icon) icon.textContent = t === 'paper' ? '◐' : '☀';
      themeBtn.setAttribute('aria-label', t === 'paper' ? 'Chuyển sang giao diện tối' : 'Chuyển sang giao diện giấy sáng');
    }
    try {
      localStorage.setItem('ci-theme', t);
    } catch (e) {}
  }

  applyTheme(root.getAttribute('data-theme') || 'dark');

  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      var current = root.getAttribute('data-theme') || 'dark';
      applyTheme(current === 'dark' ? 'paper' : 'dark');
    });
  }

  var snapSelect = document.getElementById('snapshot-select');
  if (snapSelect) {
    snapSelect.addEventListener('change', function () {
      var dest = snapSelect.value;
      if (dest) {
        window.location.href = dest;
      }
    });
  }

  // Animate Composite Gauge Arc
  var gaugeArc = document.querySelector('.gauge-arc');
  if (gaugeArc) {
    var targetOffset = gaugeArc.getAttribute('data-target-offset');
    var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced) {
      gaugeArc.style.transition = 'none';
      gaugeArc.style.strokeDashoffset = targetOffset;
    } else {
      window.requestAnimationFrame(function () {
        window.requestAnimationFrame(function () {
          gaugeArc.style.strokeDashoffset = targetOffset;
        });
      });
    }
  }

  // Filter & Sort Indicators
  var grid = document.getElementById('indicators-grid');
  var filterBtns = Array.prototype.slice.call(document.querySelectorAll('.filter-pill'));
  var sortBtn = document.getElementById('sort-toggle');
  var emptyState = document.getElementById('filter-empty');
  var resetBtn = document.getElementById('filter-reset');
  var activeFilter = 'all';
  var sortMode = 'order';

  function updateCards() {
    if (!grid) return;
    var cards = Array.prototype.slice.call(grid.querySelectorAll('.ind-card'));
    var visibleCount = 0;

    cards.sort(function (a, b) {
      if (sortMode === 'risk') {
        var diff = Number(b.getAttribute('data-score') || 0) - Number(a.getAttribute('data-score') || 0);
        if (diff !== 0) return diff;
      }
      return Number(a.getAttribute('data-num') || 0) - Number(b.getAttribute('data-num') || 0);
    });

    cards.forEach(function (card) {
      grid.appendChild(card);
      var match = activeFilter === 'all' || card.getAttribute('data-level') === activeFilter;
      card.hidden = !match;
      if (match) visibleCount++;
    });

    if (emptyState) {
      emptyState.hidden = visibleCount > 0;
    }
  }

  filterBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activeFilter = btn.getAttribute('data-filter') || 'all';
      filterBtns.forEach(function (b) {
        var isActive = b === btn;
        b.classList.toggle('is-active', isActive);
        b.setAttribute('aria-pressed', isActive ? 'true' : 'false');
      });
      updateCards();
    });
  });

  if (resetBtn) {
    resetBtn.addEventListener('click', function () {
      var allBtn = document.querySelector('.filter-pill[data-filter="all"]');
      if (allBtn) allBtn.click();
    });
  }

  if (sortBtn) {
    sortBtn.addEventListener('click', function () {
      sortMode = sortMode === 'order' ? 'risk' : 'order';
      sortBtn.setAttribute('data-sort', sortMode);
      sortBtn.setAttribute('aria-pressed', sortMode === 'risk' ? 'true' : 'false');
      var lbl = sortBtn.querySelector('.sort-label');
      if (lbl) {
        lbl.textContent = sortMode === 'risk' ? 'Rủi ro cao nhất' : 'Thứ tự 1→7';
      }
      updateCards();
    });
  }

  // Noise Toggle Panels
  var noiseBtns = Array.prototype.slice.call(document.querySelectorAll('.noise-toggle'));
  noiseBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var targetId = btn.getAttribute('data-noise-target');
      var panel = targetId ? document.getElementById(targetId) : null;
      if (!panel) return;
      var expanded = btn.getAttribute('aria-expanded') === 'true';
      var next = !expanded;
      btn.setAttribute('aria-expanded', next ? 'true' : 'false');
      panel.hidden = !next;
      var txt = btn.querySelector('.noise-toggle-text');
      if (txt) {
        txt.textContent = next ? 'Ẩn Nhiễu cần bỏ qua' : 'Xem Nhiễu cần bỏ qua (Noise)';
      }
    });
  });

  // Back-to-top button
  var topBtn = document.getElementById('back-to-top');
  if (topBtn) {
    function onScroll() {
      var y = window.scrollY || window.pageYOffset || 0;
      topBtn.classList.toggle('is-visible', y > 420);
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    topBtn.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }
})();`;
}

function buildCss() {
  return `
:root,
[data-theme="dark"] {
  --bg: #0B1114;
  --surface: #121A1E;
  --surface-2: #172228;
  --ink: #EDEAE1;
  --ink-2: #C6CCC7;
  --muted: #8B9BA1;
  --rule: #243239;
  --rule-strong: #374952;
  --signal: #E06455;
  --signal-soft: rgba(224, 100, 85, 0.14);
  --gold: #E0AF4B;
  --gold-soft: rgba(224, 175, 75, 0.14);
  --teal: #58B4C2;
  --teal-soft: rgba(88, 180, 194, 0.14);
  --ok: #47B892;
  --ok-soft: rgba(71, 184, 146, 0.14);
  --nav-bg: rgba(11, 17, 20, 0.88);
  --shadow: 0 14px 36px rgba(0, 0, 0, 0.34);
  --grain-op: 0.045;
  color-scheme: dark;
}

[data-theme="paper"] {
  --bg: #F7F4EC;
  --surface: #FFFFFF;
  --surface-2: #EFEAE0;
  --ink: #152024;
  --ink-2: #35444A;
  --muted: #526066;
  --rule: #DDD5C5;
  --rule-strong: #BEB29B;
  --signal: #A93226;
  --signal-soft: rgba(169, 50, 38, 0.09);
  --gold: #B88324;
  --gold-soft: rgba(184, 131, 36, 0.12);
  --teal: #1A535C;
  --teal-soft: rgba(26, 83, 92, 0.10);
  --ok: #1E6B52;
  --ok-soft: rgba(30, 107, 82, 0.10);
  --nav-bg: rgba(247, 244, 236, 0.90);
  --shadow: 0 10px 28px rgba(21, 32, 36, 0.07);
  --grain-op: 0.032;
  color-scheme: light;
}

*, *::before, *::after { box-sizing: border-box; }

html {
  scroll-behavior: smooth;
  overflow-x: clip;
}

body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: 'Be Vietnam Pro', system-ui, -apple-system, sans-serif;
  font-size: 15.5px;
  line-height: 1.65;
  -webkit-font-smoothing: antialiased;
  -webkit-text-size-adjust: 100%;
  overflow-x: clip;
  position: relative;
}

body::before {
  content: "";
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  opacity: var(--grain-op);
  background-image: radial-gradient(var(--ink) 0.55px, transparent 0.55px);
  background-size: 14px 14px;
}

img, svg { max-width: 100%; height: auto; }
a { color: var(--teal); text-decoration: none; }
a:hover { text-decoration: underline; }
[hidden] { display: none !important; }

.mono {
  font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
  font-variant-numeric: tabular-nums;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

/* Topbar */
.topbar {
  position: sticky;
  top: 0;
  z-index: 50;
  background: var(--nav-bg);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--rule);
}

.topbar-inner {
  max-width: 1180px;
  margin: 0 auto;
  padding: 8px 18px;
  min-height: 54px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.topbar-links {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}

.tb-link {
  color: var(--ink-2);
  font-size: 13.5px;
  font-weight: 500;
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  min-height: 36px;
}

.tb-link:hover {
  color: var(--ink);
  text-decoration: none;
}

.tb-link-primary {
  color: var(--ink);
  font-weight: 600;
}

.tb-sep {
  width: 1px;
  height: 16px;
  background: var(--rule-strong);
  flex-shrink: 0;
}

.topbar-controls {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.snap-select {
  appearance: none;
  -webkit-appearance: none;
  background: var(--surface);
  color: var(--ink);
  border: 1px solid var(--rule-strong);
  border-radius: 8px;
  min-height: 36px;
  padding: 0 28px 0 10px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  background-image: linear-gradient(45deg, transparent 50%, var(--muted) 50%), linear-gradient(135deg, var(--muted) 50%, transparent 50%);
  background-position: calc(100% - 14px) 15px, calc(100% - 9px) 15px;
  background-size: 5px 5px, 5px 5px;
  background-repeat: no-repeat;
}

.tb-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 36px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid var(--rule-strong);
  background: var(--surface);
  color: var(--ink);
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  touch-action: manipulation;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.tb-btn:hover {
  border-color: var(--teal);
  background: var(--surface-2);
}

/* Main container */
.shell {
  position: relative;
  z-index: 1;
  max-width: 1180px;
  margin: 0 auto;
  padding: 26px 18px 68px;
}

/* Hero / Command Strip */
.hero {
  background: var(--surface);
  border: 1px solid var(--rule);
  border-radius: 16px;
  padding: 28px;
  box-shadow: var(--shadow);
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(270px, 0.85fr);
  gap: 24px;
  align-items: center;
}

.hero-eyebrow {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.radar-kicker {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--signal);
  text-transform: uppercase;
}

.pulse-dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: var(--signal);
  box-shadow: 0 0 0 0 var(--signal-soft);
  animation: pulse 2.4s ease-out infinite;
}

@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(224, 100, 85, 0.55); }
  70% { box-shadow: 0 0 0 9px rgba(224, 100, 85, 0); }
  100% { box-shadow: 0 0 0 0 rgba(224, 100, 85, 0); }
}

.snapshot-pill {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--surface-2);
  color: var(--ink-2);
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  font-weight: 500;
}

.archive-banner {
  margin: 0 0 12px;
  padding: 8px 12px;
  border-radius: 10px;
  background: var(--gold-soft);
  border: 1px solid var(--gold);
  font-size: 13px;
  color: var(--ink);
}

.archive-banner a {
  color: var(--gold);
  font-weight: 600;
}

.hero-title {
  margin: 0 0 10px;
  font-family: 'Newsreader', Georgia, serif;
  font-size: clamp(2rem, 4.3vw, 3.05rem);
  font-weight: 600;
  line-height: 1.08;
  letter-spacing: -0.02em;
  color: var(--ink);
}

.hero-sub {
  margin: 0;
  color: var(--ink-2);
  font-size: 15.5px;
  max-width: 58ch;
}

.hero-gauge-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: var(--surface-2);
  border: 1px solid var(--rule);
  border-radius: 14px;
  padding: 14px 16px 16px;
}

.gauge-svg {
  width: 100%;
  max-width: 290px;
  display: block;
}

.gauge-arc {
  transition: stroke-dashoffset 1.05s cubic-bezier(0.22, 1, 0.36, 1);
}

.gauge-score {
  font-family: 'JetBrains Mono', monospace;
  font-size: 46px;
  font-weight: 700;
  fill: var(--ink);
  font-variant-numeric: tabular-nums;
}

.gauge-denom {
  font-family: 'JetBrains Mono', monospace;
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  fill: var(--muted);
}

.gauge-edge {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  fill: var(--muted);
}

.gauge-meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}

/* Badges & Deltas */
.level-badge,
.mini-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid transparent;
  white-space: nowrap;
}

.badge-high {
  background: var(--signal-soft);
  color: var(--signal);
  border-color: var(--signal);
}

.badge-watch {
  background: var(--gold-soft);
  color: var(--gold);
  border-color: var(--gold);
}

.badge-calm {
  background: var(--ok-soft);
  color: var(--ok);
  border-color: var(--ok);
}

.delta-pill {
  display: inline-flex;
  align-items: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--surface);
  color: var(--muted);
  white-space: nowrap;
}

.delta-up {
  color: var(--signal);
  border-color: var(--signal);
  background: var(--signal-soft);
}

.delta-down {
  color: var(--ok);
  border-color: var(--ok);
  background: var(--ok-soft);
}

.delta-flat {
  color: var(--muted);
}

/* Macro Tape */
.macro-tape {
  margin-top: 16px;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.tape-tile {
  background: var(--surface);
  border: 1px solid var(--rule);
  border-radius: 12px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.tape-label {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tape-value {
  font-family: 'JetBrains Mono', monospace;
  font-size: clamp(1.1rem, 2vw, 1.38rem);
  font-weight: 700;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
}

.tape-foot {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 8px;
  margin-top: auto;
}

.tape-delta {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 6px;
  background: var(--surface-2);
  color: var(--ink-2);
}

.tape-delta-up { color: var(--signal); background: var(--signal-soft); }
.tape-delta-down { color: var(--ok); background: var(--ok-soft); }
.tape-delta-live { color: var(--teal); background: var(--teal-soft); }

.tape-sub {
  font-size: 11.5px;
  color: var(--muted);
}

/* Daily Intelligence Brief */
.brief-card {
  margin-top: 16px;
  background: var(--surface);
  border: 1px solid var(--rule);
  border-left: 4px solid var(--gold);
  border-radius: 12px;
  padding: 20px 22px;
}

.brief-kicker,
.section-kicker {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--teal);
  text-transform: uppercase;
  display: block;
  margin-bottom: 6px;
}

.brief-headline {
  margin: 0 0 12px;
  font-family: 'Newsreader', Georgia, serif;
  font-size: clamp(1.22rem, 2.3vw, 1.52rem);
  font-weight: 600;
  line-height: 1.3;
  color: var(--ink);
}

.brief-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 8px;
}

.brief-list li {
  position: relative;
  padding-left: 18px;
  color: var(--ink-2);
  font-size: 15px;
}

.brief-list li::before {
  content: "▸";
  position: absolute;
  left: 0;
  top: 0;
  color: var(--gold);
  font-weight: 700;
}

/* Section Headers */
.panel-section {
  margin-top: 40px;
}

.section-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-end;
  gap: 14px;
  margin-bottom: 18px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--rule);
}

.section-head h2 {
  margin: 0;
  font-family: 'Newsreader', Georgia, serif;
  font-size: clamp(1.5rem, 2.8vw, 2rem);
  font-weight: 600;
  line-height: 1.15;
}

.section-note {
  margin: 0;
  font-size: 13.5px;
  color: var(--muted);
}

/* Filter & Sort Bar */
.controls-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 18px;
}

.filter-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.filter-pill,
.sort-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 42px;
  padding: 0 14px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--surface);
  color: var(--ink-2);
  font-family: 'Be Vietnam Pro', sans-serif;
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  touch-action: manipulation;
  transition: border-color 0.16s ease, background 0.16s ease, color 0.16s ease;
}

.filter-pill:hover,
.sort-btn:hover {
  border-color: var(--teal);
  color: var(--ink);
}

.filter-pill.is-active {
  background: var(--ink);
  color: var(--bg);
  border-color: var(--ink);
  font-weight: 600;
}

.sort-btn {
  border-radius: 10px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
}

.sort-btn[data-sort="risk"] {
  border-color: var(--signal);
  color: var(--signal);
  background: var(--signal-soft);
}

/* Indicators Grid */
.ind-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.ind-card {
  background: var(--surface);
  border: 1px solid var(--rule);
  border-radius: 14px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  position: relative;
  overflow: hidden;
  transition: border-color 0.18s ease, transform 0.18s ease;
}

.ind-card::before {
  content: "";
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: var(--rule);
}

.ind-card.level-high::before { background: var(--signal); }
.ind-card.level-watch::before { background: var(--gold); }
.ind-card.level-calm::before { background: var(--ok); }

.ind-card:hover {
  border-color: var(--rule-strong);
}

.ind-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.ind-ident {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ind-num {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  font-weight: 700;
  color: var(--ink);
  background: var(--surface-2);
  border: 1px solid var(--rule-strong);
  border-radius: 6px;
  padding: 2px 7px;
}

.ind-weight {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  color: var(--muted);
}

.ind-titles {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.ind-name {
  margin: 0;
  font-family: 'Newsreader', Georgia, serif;
  font-size: 1.38rem;
  font-weight: 600;
  line-height: 1.2;
  color: var(--ink);
}

.ind-en {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  color: var(--muted);
}

.ind-score-row {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ind-score-main {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px 10px;
}

.ind-score-val {
  font-family: 'JetBrains Mono', monospace;
  font-size: 2rem;
  font-weight: 700;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}

.ind-score-max {
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  color: var(--muted);
  margin-right: 4px;
}

.score-bar {
  position: relative;
  height: 8px;
  border-radius: 999px;
  background: var(--surface-2);
  overflow: visible;
}

.score-fill {
  display: block;
  height: 100%;
  border-radius: 999px;
  transition: width 0.55s ease;
}

.score-tick {
  position: absolute;
  top: -2px;
  bottom: -2px;
  width: 1.5px;
  background: var(--bg);
  opacity: 0.85;
}

/* Metric Pills */
.metric-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.metric-pill {
  background: var(--surface-2);
  border: 1px solid var(--rule);
  border-radius: 9px;
  padding: 6px 10px;
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 92px;
  flex: 1 1 auto;
}

.mp-label {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10.5px;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.mp-val {
  font-family: 'JetBrains Mono', monospace;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}

.mp-chg {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10.5px;
  color: var(--ink-2);
}

/* Sparkline */
.spark-box {
  background: var(--surface-2);
  border: 1px solid var(--rule);
  border-radius: 10px;
  padding: 10px 12px 9px;
}

.spark-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 6px;
}

.spark-label {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: var(--muted);
}

.spark-latest {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  font-weight: 700;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}

.spark-svg {
  width: 100%;
  height: auto;
  display: block;
}

.spark-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.spark-range strong {
  color: var(--ink-2);
  font-weight: 600;
}

.spark-empty {
  padding: 18px 8px;
  text-align: center;
  font-size: 12.5px;
  color: var(--muted);
}

/* Signal & Noise */
.signal-box p {
  margin: 4px 0 0;
  font-size: 14.5px;
  color: var(--ink-2);
  line-height: 1.62;
}

.signal-kicker {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--teal);
}

.noise-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.noise-toggle {
  width: 100%;
  min-height: 40px;
  padding: 7px 12px;
  border-radius: 9px;
  border: 1px dashed var(--rule-strong);
  background: transparent;
  color: var(--ink-2);
  font-family: 'Be Vietnam Pro', sans-serif;
  font-size: 13px;
  font-weight: 500;
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  touch-action: manipulation;
  text-align: left;
  transition: border-color 0.16s ease, background 0.16s ease, color 0.16s ease;
}

.noise-toggle:hover,
.noise-toggle[aria-expanded="true"] {
  border-color: var(--gold);
  background: var(--gold-soft);
  color: var(--ink);
}

.noise-dot {
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: var(--gold);
  flex-shrink: 0;
}

.noise-chev {
  margin-left: auto;
  transition: transform 0.2s ease;
}

.noise-toggle[aria-expanded="true"] .noise-chev {
  transform: rotate(180deg);
}

.noise-panel {
  padding: 12px 14px;
  border-radius: 9px;
  background: var(--gold-soft);
  border: 1px solid rgba(224, 175, 75, 0.35);
}

.noise-panel-label {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--gold);
  margin-bottom: 4px;
}

.noise-panel p {
  margin: 0;
  font-size: 13.8px;
  color: var(--ink-2);
  line-height: 1.58;
}

/* Headlines */
.card-news {
  padding-top: 10px;
  border-top: 1px solid var(--rule);
}

.card-subhead {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.07em;
  text-transform: uppercase;
  color: var(--muted);
  margin-bottom: 8px;
}

.news-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 8px;
}

.news-list li {
  font-size: 13.5px;
  line-height: 1.45;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.news-list a {
  color: var(--ink);
  font-weight: 500;
  text-decoration: none;
}

.news-list a:hover {
  color: var(--teal);
  text-decoration: underline;
}

.ext-arrow {
  color: var(--muted);
  font-size: 12px;
}

.news-meta {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: var(--muted);
}

.news-empty {
  margin: 0;
  font-size: 13px;
  color: var(--muted);
}

.ind-foot {
  margin-top: auto;
  padding-top: 10px;
  border-top: 1px solid var(--rule);
}

.book-anchor {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  color: var(--muted);
}

/* Filter Empty State */
.filter-empty {
  background: var(--surface);
  border: 1px dashed var(--rule-strong);
  border-radius: 14px;
  padding: 36px 20px;
  text-align: center;
  color: var(--ink-2);
}

.filter-empty p {
  margin: 0 0 14px;
}

/* History Section */
.legend-inline {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  color: var(--muted);
}

.legend-inline span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.lg-dot {
  width: 9px;
  height: 9px;
  border-radius: 3px;
  display: inline-block;
}

.lg-calm { background: var(--ok); }
.lg-watch { background: var(--gold); }
.lg-high { background: var(--signal); }

.hist-card {
  background: var(--surface);
  border: 1px solid var(--rule);
  border-radius: 14px;
  padding: 20px;
}

.hist-chart-wrap {
  width: 100%;
  overflow-x: auto;
}

.hist-svg {
  width: 100%;
  min-width: 300px;
  height: auto;
  display: block;
}

.hist-axis {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  fill: var(--muted);
}

.hist-pin {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  font-weight: 600;
  fill: var(--ink);
}

.hist-note {
  margin: 10px 0 0;
  font-size: 13.5px;
  color: var(--muted);
}

.hm-wrap {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid var(--rule);
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.hm-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 4px;
  font-size: 12.5px;
}

.hm-col-label {
  text-align: left;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: var(--muted);
  padding: 4px 8px 4px 0;
  white-space: nowrap;
}

.hm-date {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10.5px;
  color: var(--muted);
  font-weight: 500;
  padding: 4px 6px;
  text-align: center;
  white-space: nowrap;
}

.hm-name {
  text-align: left;
  font-weight: 500;
  color: var(--ink-2);
  padding: 4px 10px 4px 0;
  white-space: nowrap;
}

.hm-num {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: var(--muted);
  margin-right: 4px;
}

.hm-cell {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  font-weight: 700;
  text-align: center;
  padding: 6px 8px;
  border-radius: 6px;
  min-width: 44px;
  font-variant-numeric: tabular-nums;
}

.hm-high { background: var(--signal-soft); color: var(--signal); border: 1px solid var(--signal); }
.hm-watch { background: var(--gold-soft); color: var(--gold); border: 1px solid var(--gold); }
.hm-calm { background: var(--ok-soft); color: var(--ok); border: 1px solid var(--ok); }
.hm-empty { background: var(--surface-2); color: var(--muted); }

/* Methodology Accordion */
.meth-details {
  background: var(--surface);
  border: 1px solid var(--rule);
  border-radius: 14px;
  overflow: hidden;
}

.meth-summary {
  list-style: none;
  padding: 18px 20px;
  cursor: pointer;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  touch-action: manipulation;
}

.meth-summary::-webkit-details-marker { display: none; }

.meth-summary-left strong {
  font-family: 'Newsreader', Georgia, serif;
  font-size: 1.25rem;
  font-weight: 600;
  color: var(--ink);
}

.meth-summary-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.health-pill {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  font-weight: 600;
  padding: 3px 9px;
  border-radius: 999px;
}

.hp-ok { background: var(--ok-soft); color: var(--ok); border: 1px solid var(--ok); }
.hp-warn { background: var(--gold-soft); color: var(--gold); border: 1px solid var(--gold); }
.hp-neutral { background: var(--surface-2); color: var(--ink-2); border: 1px solid var(--rule-strong); }

/* Silver Framework (Bayesian & Coupling) */
.silver-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.95fr);
  gap: 16px;
}

.silver-card {
  background: var(--surface);
  border: 1px solid var(--rule);
  border-radius: 14px;
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.silver-card-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.silver-card-head .card-subhead { margin-bottom: 0; }

.silver-meta-chip {
  font-size: 11px;
  color: var(--muted);
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--surface-2);
}

.bay-flow {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center;
  gap: 8px;
}

.bay-step {
  background: var(--surface-2);
  border: 1px solid var(--rule);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  min-width: 0;
}

.bay-step.bs-post {
  border-color: var(--gold);
  background: var(--gold-soft);
}

.bs-label {
  font-family: 'JetBrains Mono', monospace;
  font-size: 9.8px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--muted);
}

.bs-val {
  font-size: 1.55rem;
  font-weight: 700;
  line-height: 1.1;
  color: var(--ink);
}

.bs-sub {
  font-size: 11.5px;
  color: var(--ink-2);
  line-height: 1.3;
}

.bay-op {
  font-family: 'JetBrains Mono', monospace;
  font-size: 16px;
  font-weight: 700;
  color: var(--muted);
}

.bay-channels {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.bay-channel {
  background: var(--surface-2);
  border: 1px solid var(--rule);
  border-left: 3px solid var(--rule-strong);
  border-radius: 9px;
  padding: 9px 11px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.bay-channel.dir-up { border-left-color: var(--signal); }
.bay-channel.dir-down { border-left-color: var(--ok); }
.bay-channel.dir-flat { border-left-color: var(--gold); }

.bc-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 4px 8px;
}

.bc-name {
  font-size: 12.2px;
  font-weight: 600;
  color: var(--ink);
}

.bc-arrow { font-style: normal; font-size: 10px; margin-right: 3px; }
.dir-up .bc-arrow { color: var(--signal); }
.dir-down .bc-arrow { color: var(--ok); }
.dir-flat .bc-arrow { color: var(--gold); }

.bc-rel {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10px;
  color: var(--muted);
}

.bc-reading {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
  color: var(--ink-2);
  line-height: 1.4;
}

.tw-bay-bar {
  background: var(--surface-2);
  border: 1px solid var(--rule-strong);
  border-radius: 10px;
  padding: 11px 13px;
}

.tw-bay-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}

.tw-bay-kicker {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--teal);
}

.tw-bay-lr {
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--teal-soft);
  color: var(--teal);
}

.tw-bay-vals {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 5px 8px;
  font-size: 12.5px;
  color: var(--ink);
}

.tw-bay-sep { color: var(--muted); }
.tw-bay-band { color: var(--muted); font-size: 11.5px; }
.tw-bay-note { margin: 5px 0 0; font-size: 12.2px; color: var(--muted); line-height: 1.45; }

/* Dry-Forest Coupling */
.cpl-breadth {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.breadth-dots { display: flex; flex-wrap: wrap; gap: 6px; }

.breadth-dot {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 700;
  border: 1px solid transparent;
}

.bd-high { background: var(--signal-soft); color: var(--signal); border-color: var(--signal); }
.bd-watch { background: var(--gold-soft); color: var(--gold); border-color: var(--gold); }
.bd-calm { background: var(--ok-soft); color: var(--ok); border-color: var(--ok); }

.breadth-stats { display: flex; flex-wrap: wrap; gap: 10px; font-size: 11.5px; color: var(--muted); }
.bst-high strong { color: var(--signal); }
.bst-watch strong { color: var(--gold); }
.bst-calm strong { color: var(--ok); }

.dom-row { display: flex; flex-direction: column; gap: 6px; }
.dom-count { font-size: 11.5px; color: var(--ink-2); font-weight: 600; }
.dom-chips { display: flex; flex-wrap: wrap; gap: 6px; }

.dom-chip {
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--surface-2);
  color: var(--muted);
}

.dom-chip.dom-active {
  background: var(--signal-soft);
  color: var(--signal);
  border-color: var(--signal);
  font-weight: 600;
}

.cpl-summary { margin: 0; font-size: 13.5px; color: var(--ink-2); line-height: 1.58; }

.unc-box {
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--rule);
}

.unc-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 6px; margin-bottom: 8px; }
.unc-head .card-subhead { margin-bottom: 0; }
.unc-disp { font-size: 11px; color: var(--teal); font-weight: 600; }

.unc-metrics { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.unc-metric {
  background: var(--surface-2);
  border: 1px solid var(--rule);
  border-radius: 9px;
  padding: 7px 10px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

/* Signal Quality Strip on Indicator Cards */
.sq-strip {
  background: var(--surface-2);
  border: 1px solid var(--rule);
  border-radius: 9px;
  padding: 9px 11px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.sq-strip.sq-media_noise { border-color: rgba(224, 175, 75, 0.55); background: var(--gold-soft); }
.sq-strip.sq-quiet_stress { border-color: rgba(88, 180, 194, 0.55); background: var(--teal-soft); }

.sq-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
}

.sq-tag {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
  padding: 2px 7px;
  border-radius: 6px;
}

.sq-tag-confirmed { background: var(--ok-soft); color: var(--ok); }
.sq-tag-media_noise { background: rgba(224, 175, 75, 0.24); color: var(--gold); }
.sq-tag-quiet_stress { background: rgba(88, 180, 194, 0.24); color: var(--teal); }
.sq-tag-mixed { background: var(--surface); color: var(--ink-2); border: 1px solid var(--rule-strong); }

.sq-ratio { font-size: 10.8px; color: var(--muted); }

.sq-bar {
  display: flex;
  height: 5px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--rule);
}

.sq-bar-hard { background: var(--teal); display: block; }
.sq-bar-media { background: var(--gold); display: block; }

.sq-note { font-size: 12px; color: var(--ink-2); line-height: 1.45; }

/* Calibration & Brier Section */
.cal-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.cal-card {
  background: var(--surface);
  border: 1px solid var(--rule);
  border-radius: 13px;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.cal-card.is-resolved { border-color: var(--teal); }

.cal-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; }
.cal-id-group { display: flex; align-items: center; gap: 8px; }
.cal-ref { font-family: 'JetBrains Mono', monospace; font-size: 11px; color: var(--muted); }

.cal-status {
  font-family: 'JetBrains Mono', monospace;
  font-size: 10.2px;
  font-weight: 700;
  letter-spacing: 0.05em;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid transparent;
}

.cal-open { background: var(--teal-soft); color: var(--teal); border-color: var(--teal); }
.cal-yes { background: var(--signal-soft); color: var(--signal); border-color: var(--signal); }
.cal-no { background: var(--ok-soft); color: var(--ok); border-color: var(--ok); }

.cal-q { margin: 0; font-family: 'Newsreader', Georgia, serif; font-size: 1.12rem; font-weight: 600; line-height: 1.3; color: var(--ink); }

.cal-prob-row { display: flex; flex-direction: column; gap: 6px; }
.cal-probs { display: flex; flex-wrap: wrap; align-items: baseline; gap: 5px 8px; font-size: 12.2px; color: var(--ink-2); }
.cal-post { color: var(--ink); }
.cal-diff { font-size: 11px; font-weight: 700; padding: 1px 6px; border-radius: 6px; }
.cal-d-up { color: var(--signal); background: var(--signal-soft); }
.cal-d-down { color: var(--ok); background: var(--ok-soft); }
.cal-d-flat { color: var(--muted); background: var(--surface-2); }

.cal-bar { position: relative; height: 7px; border-radius: 999px; background: var(--surface-2); overflow: visible; }
.cal-bar-fill { display: block; height: 100%; border-radius: 999px; background: var(--teal); }
.cal-bar-prior { position: absolute; top: -3px; bottom: -3px; width: 2px; background: var(--gold); border-radius: 1px; }

.cal-meta { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px; font-size: 11.2px; color: var(--muted); }
.cal-meta strong { color: var(--ink-2); }
.cal-rule { font-size: 12px; color: var(--muted); line-height: 1.4; padding-top: 8px; border-top: 1px solid var(--rule); }
.cal-foot { margin: 12px 0 0; font-size: 13px; color: var(--muted); }

/* Methodology Principles Grid */
.meth-principles { margin-top: 20px; padding-top: 16px; border-top: 1px solid var(--rule); }
.mp-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.mp-item { background: var(--surface-2); border: 1px solid var(--rule); border-radius: 10px; padding: 11px 13px; }
.mp-item strong { display: block; font-size: 13px; color: var(--ink); margin-bottom: 4px; }
.mp-item p { margin: 0; font-size: 12.8px; color: var(--ink-2); line-height: 1.5; }
.meth-quote {
  margin: 12px 0 0;
  padding: 9px 13px;
  border-left: 3px solid var(--gold);
  background: var(--surface-2);
  border-radius: 0 8px 8px 0;
  font-family: 'Newsreader', Georgia, serif;
  font-style: italic;
  font-size: 13.8px;
  color: var(--ink-2);
}

.ci-range-pill {
  display: inline-flex;
  align-items: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.2px;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--teal-soft);
  color: var(--teal);
  border: 1px solid var(--teal);
  white-space: nowrap;
}

.meth-chev {
  color: var(--muted);
  transition: transform 0.2s ease;
}

.meth-details[open] .meth-chev {
  transform: rotate(180deg);
}

.meth-body {
  padding: 0 20px 22px;
  border-top: 1px solid var(--rule);
}

.meth-intro {
  margin: 16px 0;
  font-size: 14.5px;
  color: var(--ink-2);
}

.meth-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.8px;
}

.meth-table th {
  text-align: left;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted);
  padding: 10px 10px;
  border-bottom: 1px solid var(--rule-strong);
}

.meth-table td {
  padding: 10px 10px;
  border-bottom: 1px solid var(--rule);
  color: var(--ink-2);
}

.meth-name {
  color: var(--ink);
  font-weight: 500;
}

.meth-feeds {
  margin-top: 20px;
}

.feed-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.feed-chip {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid var(--rule);
  background: var(--surface-2);
  font-family: 'JetBrains Mono', monospace;
  font-size: 11.5px;
}

.chip-status {
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 5px;
  font-size: 10.5px;
}

.chip-ok .chip-status { background: var(--ok-soft); color: var(--ok); }
.chip-fb .chip-status { background: var(--gold-soft); color: var(--gold); }
.chip-name { color: var(--ink); font-weight: 500; }
.chip-note { color: var(--muted); }

/* Footer */
.site-footer {
  margin-top: 44px;
  padding-top: 18px;
  border-top: 1px solid var(--rule);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
  color: var(--muted);
}

.site-footer p {
  margin: 0;
  max-width: 68ch;
}

/* Back-to-top button */
.back-to-top {
  position: fixed;
  right: 18px;
  bottom: calc(18px + env(safe-area-inset-bottom, 0px));
  z-index: 40;
  width: 44px;
  height: 44px;
  border-radius: 999px;
  border: 1px solid var(--rule-strong);
  background: var(--surface);
  color: var(--ink);
  font-size: 18px;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: var(--shadow);
  opacity: 0;
  pointer-events: none;
  transform: translateY(10px);
  transition: opacity 0.2s ease, transform 0.2s ease, border-color 0.16s ease;
  touch-action: manipulation;
}

.back-to-top.is-visible {
  opacity: 1;
  pointer-events: auto;
  transform: translateY(0);
}

.back-to-top:hover {
  border-color: var(--teal);
}

/* Responsive Breakpoints */
@media (max-width: 900px) {
  .hero {
    grid-template-columns: 1fr;
    padding: 22px 20px;
  }
  .silver-grid,
  .cal-grid,
  .mp-grid,
  .ind-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .bay-flow {
    grid-template-columns: 1fr;
  }
  .bay-op {
    text-align: center;
  }
  .bay-channels,
  .unc-metrics {
    grid-template-columns: 1fr;
  }
  .shell {
    padding: 18px 14px 64px;
  }
  .topbar-inner {
    padding: 8px 12px;
    flex-wrap: wrap;
    row-gap: 6px;
  }
  .topbar-links {
    gap: 10px;
  }
  .tb-link {
    font-size: 12.8px;
  }
  .macro-tape {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }
  .tape-tile {
    padding: 12px 12px;
  }
  .brief-card {
    padding: 16px 16px;
  }
  .ind-card {
    padding: 16px;
  }
  .controls-bar {
    align-items: stretch;
  }
  .sort-btn {
    width: 100%;
  }
  .hist-card {
    padding: 14px;
  }

  /* Cardify methodology table on mobile */
  .meth-table thead { display: none; }
  .meth-table, .meth-table tbody, .meth-table tr, .meth-table td {
    display: block;
    width: 100%;
  }
  .meth-table tr {
    border: 1px solid var(--rule);
    border-radius: 10px;
    padding: 10px 12px;
    margin-bottom: 10px;
    background: var(--surface-2);
  }
  .meth-table td {
    border: 0;
    padding: 4px 0;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    text-align: right;
  }
  .meth-table td::before {
    content: attr(data-label);
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.05em;
    text-align: left;
    flex-shrink: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  .pulse-dot { animation: none; }
  .gauge-arc, .score-fill, .back-to-top { transition: none; }
}
`;
}

function renderDocument(data, historyRaw, archiveDates, opts) {
  const isArchive = Boolean(opts.isArchive);
  const rootPrefix = isArchive ? '../../' : '../';
  const snapshotDate = String(data.date || '').trim();
  const compositeScore = formatScore(data.composite_score);
  const compositeLevel = normalizeLevel(data.composite_level, compositeScore);
  const compositeDelta = formatDelta(data.composite_delta);
  const indicators = Array.isArray(data.indicators) ? data.indicators : [];
  const brief = data.daily_brief && typeof data.daily_brief === 'object' ? data.daily_brief : {};
  const briefBullets = Array.isArray(brief.bullets) ? brief.bullets : [];

  const counts = { all: indicators.length, high: 0, watch: 0, calm: 0 };
  for (const ind of indicators) {
    const lvl = normalizeLevel(ind.level, ind.score);
    counts[lvl.key]++;
  }

  const latestArchiveDate = archiveDates.length ? archiveDates[0] : snapshotDate;
  const isHistoricalView = isArchive && latestArchiveDate && snapshotDate !== latestArchiveDate;

  const selectHtml = archiveDates.length > 1 ? `
    <label for="snapshot-select" class="sr-only">Chọn bản lưu theo ngày</label>
    <select id="snapshot-select" class="snap-select" aria-label="Chọn bản lưu theo ngày">
      ${archiveDates.map((d, idx) => {
        const href = idx === 0
          ? (isArchive ? '../critical-indicators.html' : 'critical-indicators.html')
          : (isArchive ? `${d}.html` : `archive/${d}.html`);
        const selected = d === snapshotDate ? ' selected' : '';
        const text = idx === 0 ? `${d} (mới nhất)` : d;
        return `<option value="${escHtml(href)}"${selected}>${escHtml(text)}</option>`;
      }).join('')}
    </select>` : '';

  const historyList = normalizeHistory(historyRaw, data);
  const pageTitle = isArchive
    ? `Critical Indicators Radar · ${snapshotDate} · Nguyễn Đăng Khoa`
    : 'Critical Indicators Radar · Signal and Noise 2027 · Nguyễn Đăng Khoa';
  const pageDesc = `Bảng theo dõi hằng ngày 7 chỉ báo phi-báo-chí đo rủi ro địa chính trị, dòng vàng, hàng hải, đất hiếm, bán dẫn, cáp biển và dòng vốn tinh hoa. Snapshot: ${snapshotDate}.`;
  const canonical = isArchive
    ? `https://nguyendangkhoa.info/tracking/archive/${snapshotDate}.html`
    : CANONICAL_URL;

  const html = `<!doctype html>
<html lang="vi" data-theme="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
  <title>${escHtml(pageTitle)}</title>
  <meta name="description" content="${escHtml(pageDesc)}" />
  <link rel="canonical" href="${escHtml(canonical)}" />
  <meta name="author" content="Nguyễn Đăng Khoa" />
  <meta name="theme-color" content="#0B1114" />
  <meta property="og:type" content="website" />
  <meta property="og:locale" content="vi_VN" />
  <meta property="og:site_name" content="Nguyễn Đăng Khoa" />
  <meta property="og:title" content="Critical Indicators Radar · Snapshot: ${escHtml(snapshotDate)}" />
  <meta property="og:description" content="${escHtml(pageDesc)}" />
  <meta property="og:url" content="${escHtml(canonical)}" />
  <meta property="og:image" content="${escHtml(OG_IMAGE_URL)}" />
  <meta property="og:image:alt" content="Critical Indicators Radar — bảng điều khiển 7 chỉ báo ngầm Signal and Noise 2027." />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="Critical Indicators Radar · Snapshot: ${escHtml(snapshotDate)}" />
  <meta name="twitter:description" content="${escHtml(pageDesc)}" />
  <meta name="twitter:image" content="${escHtml(OG_IMAGE_URL)}" />
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><text y='26' font-size='26'>◈</text></svg>" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:ital,wght@0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500;600;700&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;0,6..72,700;1,6..72,400&display=swap" rel="stylesheet" />
  <script>
    (function () {
      try {
        var saved = localStorage.getItem('ci-theme');
        if (saved === 'paper' || saved === 'dark') {
          document.documentElement.setAttribute('data-theme', saved);
        }
      } catch (e) {}
    })();
  </script>
  <style>${buildCss()}</style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <nav class="topbar-links" aria-label="Điều hướng chính">
        <a class="tb-link tb-link-primary" href="${rootPrefix}blogs/signal-and-noise-2027.html">← Signal and Noise 2027</a>
        <span class="tb-sep" aria-hidden="true"></span>
        <a class="tb-link" href="${rootPrefix}blogs/">Blog</a>
      </nav>
      <div class="topbar-controls">
        ${selectHtml}
        <button type="button" id="theme-toggle" class="tb-btn" aria-label="Chuyển sang giao diện giấy sáng">
          <span class="tb-theme-icon" aria-hidden="true">☀</span>
          <span class="tb-theme-label">Paper</span>
        </button>
      </div>
    </div>
  </header>

  <main class="shell">
    <section class="hero" aria-label="Tổng quan chỉ số rủi ro">
      <div class="hero-copy">
        <div class="hero-eyebrow">
          <span class="radar-kicker"><span class="pulse-dot" aria-hidden="true"></span>Radar chỉ báo ngầm</span>
          <span class="snapshot-pill">Snapshot: ${escHtml(snapshotDate)}</span>
        </div>
        ${isHistoricalView ? `<p class="archive-banner">Bạn đang xem bản lưu lịch sử ngày <strong>${escHtml(snapshotDate)}</strong>. <a href="../critical-indicators.html">Xem bản mới nhất →</a></p>` : ''}
        <h1 class="hero-title">Critical Indicators Radar</h1>
        <p class="hero-sub">Theo dõi 7 chỉ báo phi-báo-chí đo áp lực địa chính trị, dòng vàng, hàng hải, đất hiếm, chuỗi bán dẫn, hạ tầng cáp biển và dòng vốn tinh hoa.</p>
      </div>

      <div class="hero-gauge-col">
        ${renderGaugeSvg(compositeScore, compositeLevel, data.silver_framework && data.silver_framework.uncertainty)}
        <div class="gauge-meta">
          <span class="level-badge badge-${compositeLevel.key}">${escHtml(compositeLevel.label)}</span>
          ${data.silver_framework && data.silver_framework.uncertainty ? `<span class="ci-range-pill">Khoảng 80%: ${escHtml(data.silver_framework.uncertainty.ci_low)}–${escHtml(data.silver_framework.uncertainty.ci_high)} (±${escHtml(data.silver_framework.uncertainty.margin)})</span>` : ''}
          <span class="delta-pill ${compositeDelta.cls}">${compositeDelta.isNull ? 'Mốc cơ sở' : `So với hôm qua: ${escHtml(compositeDelta.text)}`}</span>
        </div>
      </div>
    </section>

    ${renderMacroTape(data.macro_tape)}

    ${brief.headline || briefBullets.length ? `
    <section class="brief-card" aria-label="Nhận định nhanh trong ngày">
      <span class="brief-kicker">Nhận định trong ngày · ${escHtml(snapshotDate)}</span>
      ${brief.headline ? `<h2 class="brief-headline">${escHtml(brief.headline)}</h2>` : ''}
      ${briefBullets.length ? `
      <ul class="brief-list">
        ${briefBullets.map((b) => `<li>${escHtml(b)}</li>`).join('')}
      </ul>` : ''}
    </section>` : ''}

    ${renderSilverFrameworkSection(data, indicators)}

    <section class="panel-section" id="indicators" aria-labelledby="indicators-heading">
      <div class="section-head">
        <div>
          <span class="section-kicker">PHÂN RÃ TÍN HIỆU THỰC ĐỊA</span>
          <h2 id="indicators-heading">7 Chỉ Báo Trọng Yếu</h2>
        </div>
        <p class="section-note">Tách tín hiệu có thể kiểm chứng khỏi nhiễu dư luận ngắn hạn.</p>
      </div>

      <div class="controls-bar">
        <div class="filter-group" role="group" aria-label="Lọc theo mức cảnh báo">
          <button type="button" class="filter-pill is-active" data-filter="all" aria-pressed="true">Tất cả (${counts.all})</button>
          <button type="button" class="filter-pill" data-filter="high" aria-pressed="false">Cảnh báo Cao (${counts.high})</button>
          <button type="button" class="filter-pill" data-filter="watch" aria-pressed="false">Theo dõi (${counts.watch})</button>
          <button type="button" class="filter-pill" data-filter="calm" aria-pressed="false">Ổn định (${counts.calm})</button>
        </div>
        <button type="button" id="sort-toggle" class="sort-btn" data-sort="order" aria-pressed="false">
          <span aria-hidden="true">⇅</span>
          <span class="sort-label">Thứ tự 1→7</span>
        </button>
      </div>

      <div id="indicators-grid" class="ind-grid">
        ${indicators.map((ind, i) => renderIndicatorCard(ind, i)).join('')}
      </div>

      <div id="filter-empty" class="filter-empty" hidden>
        <p>Không có chỉ báo nào thuộc mức cảnh báo này trong bản Snapshot: ${escHtml(snapshotDate)}.</p>
        <button type="button" id="filter-reset" class="filter-pill is-active">Hiển thị tất cả (${counts.all})</button>
      </div>
    </section>

    ${renderCalibrationSection(data)}
    ${renderHistorySection(historyList, indicators)}
    ${renderMethodology(data, indicators)}

    <footer class="site-footer">
      <p>Ghi chú: Bảng điều khiển tổng hợp dữ liệu thị trường và nguồn OSINT công khai phục vụ phân tích độc lập cùng bài viết <em>Signal and Noise 2027</em>. Không phải khuyến nghị đầu tư hay tư vấn chính sách.</p>
      <div class="mono">Snapshot: ${escHtml(snapshotDate)}</div>
    </footer>
  </main>

  <button type="button" id="back-to-top" class="back-to-top" aria-label="Cuộn lên đầu trang">↑</button>

  <script>${buildInlineScript()}</script>
</body>
</html>
`;

  for (const re of FORBIDDEN_PATTERNS) {
    if (re.test(html)) {
      throw new Error(`Redaction guard failed: forbidden pattern ${re} found in rendered HTML.`);
    }
  }
  return html;
}

function main() {
  const { targetDate } = parseArgs(process.argv);
  const inputPath = targetDate
    ? path.join(DATA_DIR, `${targetDate}.json`)
    : path.join(DATA_DIR, 'latest.json');

  const data = readJson(inputPath, true);
  if (!data || !DATE_RE.test(String(data.date || ''))) {
    throw new Error(`Invalid or missing "date" field in ${inputPath}`);
  }
  const history = readJson(path.join(DATA_DIR, 'history.json'), false) || [];

  fs.mkdirSync(TRACKING_DIR, { recursive: true });
  fs.mkdirSync(ARCHIVE_DIR, { recursive: true });

  const archiveDates = getArchiveDates(String(data.date));
  const liveHtml = renderDocument(data, history, archiveDates, { isArchive: false });
  const archiveHtml = renderDocument(data, history, archiveDates, { isArchive: true });

  const liveOut = path.join(TRACKING_DIR, 'critical-indicators.html');
  const archiveOut = path.join(ARCHIVE_DIR, `${data.date}.html`);

  fs.writeFileSync(liveOut, liveHtml, 'utf8');
  fs.writeFileSync(archiveOut, archiveHtml, 'utf8');

  console.log(`Rendered live dashboard: ${liveOut} (${Buffer.byteLength(liveHtml, 'utf8')} bytes)`);
  console.log(`Rendered archive snapshot: ${archiveOut} (${Buffer.byteLength(archiveHtml, 'utf8')} bytes)`);
  console.log(`Snapshot: ${data.date} | Composite: ${formatScore(data.composite_score)} (${normalizeLevel(data.composite_level, data.composite_score).label}) | Archive count: ${archiveDates.length}`);
}

main();
