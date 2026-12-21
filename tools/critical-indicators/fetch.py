#!/usr/bin/env python3
"""Live OSINT & market data fetcher for the 7 Critical Indicators dashboard.

Uses only the Python 3 standard library. Outputs daily snapshot JSON,
latest.json, and rolling history.json under tracking/data/.
"""

from __future__ import annotations

import argparse
import datetime
import email.utils
import html
import json
import math
import pathlib
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

REPO_ROOT = pathlib.Path("/Users/khoanguyen/Documents/blog")
DATA_DIR = REPO_ROOT / "tracking" / "data"
LATEST_PATH = DATA_DIR / "latest.json"
HISTORY_PATH = DATA_DIR / "history.json"
CALIBRATION_PATH = DATA_DIR / "calibration.json"

LOCAL_TZ = datetime.timezone(datetime.timedelta(hours=7))
HTTP_TIMEOUT = 10
USER_AGENT = "Mozilla/5.0"

YAHOO_SYMBOLS = [
    ("GC=F", "Gold"),
    ("BZ=F", "Brent"),
    ("DX-Y.NYB", "DXY"),
    ("CNY=X", "USD/CNY"),
    ("VND=X", "USD/VND"),
    ("^TNX", "US 10Y"),
    ("^VIX", "VIX"),
    ("BDRY", "Dry Bulk"),
    ("BOAT", "Global Shipping"),
    ("ZIM", "Container Shipping"),
    ("REMX", "Rare Earths"),
    ("XLE", "Energy ETF"),
    ("TSM", "TSMC"),
    ("SMH", "Semis ETF"),
    ("EWT", "Taiwan ETF"),
    ("VNM", "Vietnam ETF"),
    ("ILS=X", "USD/ILS (Israel)"),
    ("EIS", "Israel ETF"),
    ("EPOL", "Poland/NATO ETF"),
    ("TWD=X", "USD/TWD (Taiwan)"),
]

RSS_FEEDS = {
    "sanction-gold": (
        "RSS Gold/PBOC",
        "https://news.google.com/rss/search?q=PBOC+gold+reserves+OR+central+bank+gold&hl=en-US&gl=US&ceid=US:en",
    ),
    "maritime-risk": (
        "RSS Maritime",
        "https://news.google.com/rss/search?q=%22war+risk%22+shipping+OR+%22Strait+of+Hormuz%22+OR+%22Red+Sea%22+shipping&hl=en-US&gl=US&ceid=US:en",
    ),
    "strategic-stockpile": (
        "RSS Rare Earths",
        "https://news.google.com/rss/search?q=%22rare+earth%22+export+controls+China+OR+%22strategic+reserve%22&hl=en-US&gl=US&ceid=US:en",
    ),
    "dual-use-logistics": (
        "RSS Taiwan Strait",
        "https://news.google.com/rss/search?q=%22Taiwan+Strait%22+PLA+OR+%22South+China+Sea%22+military&hl=en-US&gl=US&ceid=US:en",
    ),
    "semi-supply-chain": (
        "RSS TSMC/Semis",
        "https://news.google.com/rss/search?q=TSMC+OR+semiconductor+supply+chain+Taiwan&hl=en-US&gl=US&ceid=US:en",
    ),
    "cyber-subsea": (
        "RSS Cyber/Subsea",
        "https://news.google.com/rss/search?q=%22subsea+cable%22+OR+%22undersea+cable%22+cut+OR+%22critical+infrastructure%22+cyberattack&hl=en-US&gl=US&ceid=US:en",
    ),
    "language-elite-flow": (
        "RSS Sanctions/Flow",
        "https://news.google.com/rss/search?q=Taiwan+sanctions+OR+decoupling+OR+%22capital+flight%22+China&hl=en-US&gl=US&ceid=US:en",
    ),
    "global-stasis-me-eu": (
        "RSS Global Stasis (ME/EU/US)",
        "https://news.google.com/rss/search?q=(%22general+strike%22+OR+%22anti-government+protests%22+OR+%22political+crisis%22)+(Israel+OR+Europe+OR+Iran+OR+France+OR+US)&hl=en-US&gl=US&ceid=US:en",
    ),
    "global-flashpoints": (
        "RSS Global Flashpoints",
        "https://news.google.com/rss/search?q=(NATO+Russia+OR+Israel+Iran+OR+Middle+East+escalation+OR+Red+Sea)&hl=en-US&gl=US&ceid=US:en",
    ),
}

INDICATOR_META = [
    {
        "id": "sanction-gold",
        "num": 1,
        "name": "Miễn dịch trừng phạt & Dòng vàng",
        "en_name": "Sanction-Proofing & Bullion",
        "weight": 0.15,
        "book_anchor": "Chiến Tranh Tiền Tệ · Thucydides 2.13",
    },
    {
        "id": "maritime-risk",
        "num": 2,
        "name": "Rủi ro Hàng hải & Bảo hiểm",
        "en_name": "Maritime & War-Risk Insurance",
        "weight": 0.15,
        "book_anchor": "Mahan (Sức Mạnh Trên Biển)",
    },
    {
        "id": "strategic-stockpile",
        "num": 3,
        "name": "Kho dự trữ Chiến lược & Đất hiếm",
        "en_name": "Strategic Stockpiles & Rare Earths",
        "weight": 0.14,
        "book_anchor": "The Rare Metals War · Yergin",
    },
    {
        "id": "dual-use-logistics",
        "num": 4,
        "name": "Hậu cần Lưỡng dụng & Răn đe Eo biển",
        "en_name": "Dual-Use Logistics & Strait Deterrence",
        "weight": 0.16,
        "book_anchor": "Kissinger · Tuchman (1914)",
    },
    {
        "id": "semi-supply-chain",
        "num": 5,
        "name": "Chuỗi cung ứng Bán dẫn & Đệm Việt Nam",
        "en_name": "Semiconductor Chain & VN Buffer",
        "weight": 0.14,
        "book_anchor": "Tôn Tử Ch. 13 (Hiện trường)",
    },
    {
        "id": "cyber-subsea",
        "num": 6,
        "name": "Hạ tầng Ngầm & Không gian Mạng",
        "en_name": "Subsea Cables & Cyber Readiness",
        "weight": 0.13,
        "book_anchor": "Countdown to Zero Day",
    },
    {
        "id": "language-elite-flow",
        "num": 7,
        "name": "Ngôn ngữ, Bất ổn Toàn cầu & Dòng vốn",
        "en_name": "Global Domestic Stasis, Rhetoric & Capital Flow",
        "weight": 0.13,
        "book_anchor": "Thucydides 3.82 (Stasis) · Le Bon · Frankl (#93)",
    },
]

# Structural PBOC baseline (reported reserves & streak anchored to verified data).
PBOC_GOLD_TONNES = 2455.3
PBOC_STREAK_MONTHS = 25
PBOC_FX_SHARE_PCT = 8.0


def clamp(val: float, lo: float = 0.0, hi: float = 100.0) -> float:
    if not math.isfinite(val):
        return lo
    return max(lo, min(hi, val))


def level_from_score(score: int) -> str:
    if score >= 65:
        return "CAO"
    if score >= 40:
        return "THEO DÕI"
    return "ỔN ĐỊNH"


def fmt_pct(val: float | None, decimals: int = 1) -> str:
    if val is None or not math.isfinite(val):
        return "N/A"
    sign = "+" if val >= 0 else ""
    return f"{sign}{val:.{decimals}f}%"


def fmt_usd(val: float | None, decimals: int = 1) -> str:
    if val is None or not math.isfinite(val):
        return "N/A"
    if decimals == 0:
        return f"${round(val):,}"
    return f"${val:,.{decimals}f}"


def fmt_num(val: float | None, decimals: int = 1) -> str:
    if val is None or not math.isfinite(val):
        return "N/A"
    if decimals == 0:
        return f"{round(val):,}"
    return f"{val:,.{decimals}f}"


def http_get_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        raw = resp.read()
        return raw.decode("utf-8", errors="replace")


def _err_label(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    return type(exc).__name__


def load_json_safe(path: pathlib.Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def pct_change(current: float, previous: float | None) -> float | None:
    if previous is None or previous == 0 or not math.isfinite(previous):
        return None
    return ((current - previous) / previous) * 100.0


def fetch_yahoo_symbol(symbol: str) -> dict[str, Any]:
    encoded = urllib.request.quote(symbol, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?range=1mo&interval=1d"
    payload = json.loads(http_get_text(url))
    chart_results = payload.get("chart", {}).get("result") or []
    if not chart_results:
        raise ValueError("empty chart result")
    res = chart_results[0]
    meta = res.get("meta") or {}
    timestamps = res.get("timestamp") or []
    quotes = (res.get("indicators", {}).get("quote") or [{}])[0]
    closes = quotes.get("close") or []

    by_day: dict[str, float] = {}
    ordered_days: list[str] = []
    for ts, cl in zip(timestamps, closes):
        if ts is None or cl is None:
            continue
        fcl = float(cl)
        if not math.isfinite(fcl) or fcl <= 0:
            continue
        dt_str = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime("%m-%d")
        if dt_str not in by_day:
            ordered_days.append(dt_str)
        by_day[dt_str] = fcl

    points = [{"d": d, "v": round(by_day[d], 4 if by_day[d] < 20 else 2)} for d in ordered_days[-30:]]
    if not points:
        rmp = meta.get("regularMarketPrice")
        if rmp is None:
            raise ValueError("no valid price points")
        today_md = datetime.datetime.now(LOCAL_TZ).strftime("%m-%d")
        points = [{"d": today_md, "v": float(rmp)}]

    series = [p["v"] for p in points]
    last = float(meta.get("regularMarketPrice") or series[-1])
    prev_1d = series[-2] if len(series) >= 2 else meta.get("chartPreviousClose")
    prev_5d = series[-6] if len(series) >= 6 else series[0]
    prev_20d = series[-21] if len(series) >= 21 else (meta.get("chartPreviousClose") or series[0])

    # Daily realized volatility (annualized proxy from simple abs returns).
    rets = [
        abs((series[i] - series[i - 1]) / series[i - 1]) * 100.0
        for i in range(1, len(series))
        if series[i - 1] > 0
    ]
    avg_abs_ret = sum(rets) / len(rets) if rets else 0.0
    max_pt = max(series) if series else last
    drawdown_pct = ((last - max_pt) / max_pt) * 100.0 if max_pt > 0 else 0.0

    # Round sparkline values neatly for display
    if symbol in ("CNY=X", "^TNX"):
        disp_points = [{"d": p["d"], "v": round(p["v"], 3)} for p in points]
    elif symbol == "VND=X":
        disp_points = [{"d": p["d"], "v": round(p["v"], 0)} for p in points]
    else:
        disp_points = [{"d": p["d"], "v": round(p["v"], 2)} for p in points]

    return {
        "symbol": symbol,
        "last": last,
        "chg_1d": pct_change(last, float(prev_1d) if prev_1d is not None else None),
        "chg_5d": pct_change(last, float(prev_5d) if prev_5d is not None else None),
        "chg_20d": pct_change(last, float(prev_20d) if prev_20d is not None else None),
        "drawdown_pct": drawdown_pct,
        "avg_abs_ret": avg_abs_ret,
        "points": disp_points,
        "ok": True,
    }


def _parse_yes_price(market: dict[str, Any]) -> float | None:
    outcomes_raw = market.get("outcomes")
    prices_raw = market.get("outcomePrices")
    if not prices_raw:
        return None
    try:
        outcomes = json.loads(outcomes_raw) if isinstance(outcomes_raw, str) else list(outcomes_raw or [])
        prices = json.loads(prices_raw) if isinstance(prices_raw, str) else list(prices_raw)
    except Exception:
        return None
    if not prices:
        return None
    yes_idx = 0
    for idx, label in enumerate(outcomes):
        if str(label).strip().lower() == "yes":
            yes_idx = idx
            break
    if yes_idx >= len(prices):
        return None
    val = float(prices[yes_idx])
    if not math.isfinite(val):
        return None
    return val * 100.0


def fetch_polymarket_taiwan() -> dict[str, Any]:
    slug_url = "https://gamma-api.polymarket.com/events?slug=will-china-invade-taiwan-by-december-31-2027"
    events: list[dict[str, Any]] = []
    source_note = "slug API"
    try:
        data = json.loads(http_get_text(slug_url))
        if isinstance(data, list) and data:
            events = data
    except Exception:
        events = []

    if not events:
        source_note = "public-search"
        search_url = "https://gamma-api.polymarket.com/public-search?q=china+invade+taiwan+2027"
        payload = json.loads(http_get_text(search_url))
        events = payload.get("events") or []

    for ev in events:
        markets = ev.get("markets") or []
        for m in markets:
            pct = _parse_yes_price(m)
            if pct is not None:
                vol = float(m.get("volume") or ev.get("volume") or 0.0)
                return {
                    "title": m.get("question") or ev.get("title") or "China invade Taiwan by 2027",
                    "yes_pct": round(pct, 2),
                    "volume_usd": round(vol, 0),
                    "url": f"https://polymarket.com/event/{ev.get('slug', '')}" if ev.get("slug") else "https://polymarket.com",
                    "note": source_note,
                    "ok": True,
                }
    raise ValueError("no matching Taiwan 2027 market")


def fetch_polymarket_hormuz() -> dict[str, Any]:
    search_url = "https://gamma-api.polymarket.com/public-search?q=strait+of+hormuz"
    payload = json.loads(http_get_text(search_url))
    events = payload.get("events") or []

    candidates: list[dict[str, Any]] = []
    for ev in events:
        if ev.get("closed"):
            continue
        ev_title = str(ev.get("title") or "")
        for m in ev.get("markets") or []:
            if m.get("closed"):
                continue
            pct = _parse_yes_price(m)
            if pct is None:
                continue
            # Skip unresolved exact 50/50 placeholder markets (often expired pending resolution)
            if abs(pct - 50.0) < 0.01:
                continue
            vol = float(m.get("volume") or ev.get("volume") or 0.0)
            q = str(m.get("question") or ev_title)
            ql = q.lower()
            is_normalization = any(
                kw in ql
                for kw in (
                    "return to normal",
                    "returns to normal",
                    "reopen",
                    "end of",
                    "ceasefire",
                    "normal traffic",
                )
            )
            disruption_pct = (100.0 - pct) if is_normalization else pct
            candidates.append(
                {
                    "title": q,
                    "yes_pct": round(pct, 2),
                    "disruption_pct": round(disruption_pct, 2),
                    "is_normalization": is_normalization,
                    "volume_usd": round(vol, 0),
                    "ok": True,
                }
            )

    if not candidates:
        raise ValueError("no active Hormuz markets")
    candidates.sort(key=lambda x: x["volume_usd"], reverse=True)
    return candidates[0]


def fetch_cisa_kev(ref_date: datetime.date) -> dict[str, Any]:
    url = "https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json"
    payload = json.loads(http_get_text(url))
    vulns = payload.get("vulnerabilities") or []
    total = int(payload.get("count") or len(vulns))
    version = str(payload.get("catalogVersion") or "unknown")

    counts_by_date: dict[str, int] = {}
    parsed_vulns: list[tuple[datetime.date, dict[str, Any]]] = []
    cutoff_7d = ref_date - datetime.timedelta(days=6)
    cutoff_30d = ref_date - datetime.timedelta(days=29)
    added_7d = 0
    added_30d = 0

    for v in vulns:
        da = str(v.get("dateAdded") or "").strip()
        if not da:
            continue
        counts_by_date[da] = counts_by_date.get(da, 0) + 1
        try:
            d_obj = datetime.date.fromisoformat(da[:10])
        except ValueError:
            continue
        if d_obj <= ref_date:
            if d_obj >= cutoff_7d:
                added_7d += 1
            if d_obj >= cutoff_30d:
                added_30d += 1
        parsed_vulns.append((d_obj, v))

    parsed_vulns.sort(key=lambda item: (item[0], str(item[1].get("cveID") or "")), reverse=True)
    top3 = [
        {
            "cve": str(v.get("cveID") or ""),
            "title": str(v.get("vulnerabilityName") or ""),
            "date": str(v.get("dateAdded") or ""),
            "vendor": str(v.get("vendorProject") or ""),
        }
        for _, v in parsed_vulns[:3]
    ]

    spark_points: list[dict[str, Any]] = []
    for offset in range(29, -1, -1):
        day = ref_date - datetime.timedelta(days=offset)
        iso = day.isoformat()
        spark_points.append({"d": day.strftime("%m-%d"), "v": counts_by_date.get(iso, 0)})

    return {
        "total": total,
        "catalog_version": version,
        "added_7d": added_7d,
        "added_30d": added_30d,
        "top3": top3,
        "points": spark_points,
        "ok": True,
    }


def _clean_headline_title(raw_title: str, source_name: str) -> str:
    title = html.unescape(raw_title or "").strip()
    title = re.sub(r"\s+", " ", title)
    if source_name:
        suffix = f" - {source_name}"
        if title.endswith(suffix):
            title = title[: -len(suffix)].strip()
    # Strip trailing " - SourceName" fallback if Google News appended a slightly different variant
    if " - " in title:
        head, tail = title.rsplit(" - ", 1)
        if 2 <= len(tail) <= 45 and len(head) >= 24:
            title = head.strip()
    return title


def _parse_rss_date(pub_date: str) -> tuple[str, int]:
    if not pub_date:
        return ("", 0)
    try:
        dt = email.utils.parsedate_to_datetime(pub_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        dt_local = dt.astimezone(LOCAL_TZ)
        return (dt_local.strftime("%Y-%m-%d"), int(dt.timestamp()))
    except Exception:
        return ("", 0)


def fetch_rss_feed(url: str, max_items: int = 4) -> tuple[list[dict[str, str]], int]:
    xml_text = http_get_text(url)
    root = ET.fromstring(xml_text)
    raw_items = root.findall("./channel/item")
    total_count = len(raw_items)

    parsed: list[tuple[int, dict[str, str]]] = []
    seen_titles: set[str] = set()
    now_ts = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    recent_7d_count = 0

    for item in raw_items[:40]:
        raw_title = item.findtext("title") or ""
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        source_el = item.find("source")
        source_name = html.unescape((source_el.text if source_el is not None and source_el.text else "")).strip()
        title = _clean_headline_title(raw_title, source_name)
        if not title or not link:
            continue
        norm_key = re.sub(r"[^a-z0-9]+", "", title.lower())[:48]
        if norm_key in seen_titles:
            continue
        seen_titles.add(norm_key)

        date_str, ts = _parse_rss_date(pub_date)
        if ts and (now_ts - ts) <= 7 * 86400:
            recent_7d_count += 1
        if not source_name:
            source_name = "Google News"

        parsed.append(
            (
                ts,
                {
                    "title": title,
                    "url": link,
                    "source": source_name,
                    "date": date_str or datetime.datetime.now(LOCAL_TZ).strftime("%Y-%m-%d"),
                },
            )
        )

    parsed.sort(key=lambda x: x[0], reverse=True)
    return ([p[1] for p in parsed[:max_items]], recent_7d_count if total_count else 0)


def _prev_indicator_map(prev_data: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not prev_data or not isinstance(prev_data, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for ind in prev_data.get("indicators") or []:
        if isinstance(ind, dict) and ind.get("id"):
            out[ind["id"]] = ind
    return out


def _prev_metric_number(prev_ind: dict[str, Any] | None, label_prefix: str) -> float | None:
    if not prev_ind:
        return None
    for m in prev_ind.get("metrics") or []:
        lbl = str(m.get("label") or "")
        if lbl.startswith(label_prefix):
            val_str = str(m.get("value") or "").replace(",", "").replace("$", "").replace("%", "").strip()
            match = re.search(r"-?\d+(?:\.\d+)?", val_str)
            if match:
                return float(match.group(0))
    return None


def _parse_change_pct(change_str: str | None) -> float | None:
    if not change_str:
        return None
    match = re.search(r"([+-]?\d+(?:\.\d+)?)\s*%", change_str)
    return float(match.group(1)) if match else None


def fallback_yahoo(symbol: str, prev_inds: dict[str, dict[str, Any]], ind_id: str) -> dict[str, Any] | None:
    prev_ind = prev_inds.get(ind_id)
    if not prev_ind:
        return None
    val = _prev_metric_number(prev_ind, symbol)
    pts = (prev_ind.get("sparkline") or {}).get("points") or []
    if val is None and pts:
        val = float(pts[-1]["v"])
    if val is None:
        return None
    return {
        "symbol": symbol,
        "last": val,
        "chg_1d": None,
        "chg_5d": None,
        "chg_20d": None,
        "drawdown_pct": 0.0,
        "avg_abs_ret": 1.0,
        "points": pts if ind_id and symbol in (prev_ind.get("sparkline") or {}).get("label", "") else [],
        "ok": False,
    }


def score_taiwan_odds(odds_pct: float) -> float:
    # Piecewise linear anchor:
    # 0% -> 10, 8% -> 48 (watch baseline), 20% -> 75 (high), 40%+ -> 95
    if odds_pct <= 0:
        return 10.0
    if odds_pct <= 8.0:
        return 10.0 + (odds_pct / 8.0) * 38.0
    if odds_pct <= 20.0:
        return 48.0 + ((odds_pct - 8.0) / 12.0) * 27.0
    if odds_pct <= 40.0:
        return 75.0 + ((odds_pct - 20.0) / 20.0) * 20.0
    return 95.0


def build_signal_quality(score: int, media_pts: float, rec_7d: int) -> dict[str, Any]:
    media_pct = int(round(clamp((media_pts / max(score, 1)) * 100.0, 0.0, 100.0)))
    hard_pct = 100 - media_pct
    if media_pct >= 28 and score < 65:
        tag_key = "media_noise"
        tag_label = "Cảnh báo dương tính giả"
        tag_note = "Mật độ tin tức đóng góp lớn nhưng thị trường tài sản/tỷ giá chưa xác nhận đồng pha (bộ lọc Ioannidis)."
    elif score >= 60 and rec_7d <= 2:
        tag_key = "quiet_stress"
        tag_label = "Áp lực ngầm · Ít tin báo chí"
        tag_note = "Tín hiệu cứng (giá/hạ tầng/tiền thật) đang cao trong khi mật độ báo chí thấp — vùng dễ bị bỏ sót ngoài mẫu."
    elif hard_pct >= 80:
        tag_key = "confirmed"
        tag_label = "Tín hiệu cứng xác nhận"
        tag_note = "Điểm số được neo chủ yếu bởi dữ liệu thị trường, xác suất tiền thật hoặc hạ tầng kiểm chứng."
    else:
        tag_key = "mixed"
        tag_label = "Hỗn hợp · Đang xác thực"
        tag_note = "Cả dữ liệu cứng và mật độ OSINT cùng đóng góp; tiếp tục theo dõi xác nhận đa nguồn."
    return {
        "hard_pct": hard_pct,
        "media_pct": media_pct,
        "rec_7d": int(rec_7d),
        "tag_key": tag_key,
        "tag_label": tag_label,
        "tag_note": tag_note,
    }


def build_indicators(
    ymap: dict[str, dict[str, Any]],
    pm_tw: dict[str, Any] | None,
    pm_hz: dict[str, Any] | None,
    kev: dict[str, Any] | None,
    rss_map: dict[str, tuple[list[dict[str, str]], int]],
    prev_inds: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    def yval(sym: str, key: str = "last", default: float = 0.0) -> float:
        d = ymap.get(sym)
        if not d:
            return default
        v = d.get(key)
        return float(v) if v is not None and math.isfinite(float(v)) else default

    def ypts(sym: str, fallback_ind: str) -> list[dict[str, Any]]:
        d = ymap.get(sym)
        if d and d.get("points"):
            return d["points"]
        prev = prev_inds.get(fallback_ind)
        return (prev.get("sparkline") or {}).get("points", []) if prev else []

    def headlines(ind_id: str) -> tuple[list[dict[str, str]], int]:
        hl, recent = rss_map.get(ind_id, ([], 0))
        if hl:
            return hl, recent
        prev = prev_inds.get(ind_id)
        if prev and prev.get("headlines"):
            return prev["headlines"], len(prev["headlines"])
        return [], 0

    results: list[dict[str, Any]] = []

    # 1. Sanction-Proofing & Bullion
    gc_last = yval("GC=F", "last", 0.0)
    gc_1d = ymap.get("GC=F", {}).get("chg_1d")
    gc_20d = yval("GC=F", "chg_20d", 0.0)
    dxy_last = yval("DX-Y.NYB", "last", 100.0)
    dxy_20d = yval("DX-Y.NYB", "chg_20d", 0.0)
    cny_last = yval("CNY=X", "last", 7.2)
    cny_20d = yval("CNY=X", "chg_20d", 0.0)
    hl1, rec1 = headlines("sanction-gold")

    # Structural floor ~52 driven by PBOC 2,455.3t / 25-mo streak / ~8% FX share,
    # adjusted by gold momentum, level, and USD/CNY stress.
    media_pts1 = clamp(rec1 * 0.4, 0, 4)
    s1 = (
        50.0
        + clamp((PBOC_STREAK_MONTHS - 12) * 0.6, 0, 10)
        + clamp((gc_last - 2800.0) / 140.0, 0, 10)
        + clamp(gc_20d * 1.1, -8, 12)
        + clamp(max(0.0, dxy_20d) * 1.2 + max(0.0, cny_20d) * 2.0, 0, 10)
        + media_pts1
    )
    score1 = int(round(clamp(s1)))
    results.append(
        {
            **INDICATOR_META[0],
            "score": score1,
            "delta": None,
            "level": level_from_score(score1),
            "signal_quality": build_signal_quality(score1, media_pts1, rec1),
            "metrics": [
                {"label": "GC=F", "value": fmt_usd(gc_last, 1), "change": f"{fmt_pct(gc_1d)} 1D"},
                {"label": "DXY", "value": fmt_num(dxy_last, 2), "change": f"{fmt_pct(dxy_20d)} 20D"},
                {"label": "USD/CNY", "value": fmt_num(cny_last, 3), "change": f"{fmt_pct(cny_20d)} 20D"},
                {"label": "PBOC Gold", "value": f"{PBOC_GOLD_TONNES:,.1f}t", "change": f"{PBOC_STREAK_MONTHS}T liên tiếp"},
            ],
            "sparkline": {"label": "GC=F (30 ngày)", "unit": "$", "points": ypts("GC=F", "sanction-gold")},
            "signal_summary": (
                f"Nền cấu trúc PBOC ở mức {PBOC_GOLD_TONNES:,.1f} tấn (chuỗi {PBOC_STREAK_MONTHS} tháng mua ròng, ~{PBOC_FX_SHARE_PCT:.0f}% dự trữ). "
                f"Vàng COMEX giao dịch {fmt_usd(gc_last, 1)} ({fmt_pct(gc_20d)} 20D) trong khi DXY ở {fmt_num(dxy_last, 2)} ({fmt_pct(dxy_20d)} 20D)."
            ),
            "noise_note": "Bỏ qua các bản tin giật tít về dao động kỹ thuật từng phiên của vàng giao ngay; theo dõi nhịp tích lũy ròng của NHTW và tỷ trọng dự trữ.",
            "headlines": hl1,
        }
    )

    # 2. Maritime & War-Risk Insurance
    bz_last = yval("BZ=F", "last", 75.0)
    bz_1d = ymap.get("BZ=F", {}).get("chg_1d")
    bz_20d = yval("BZ=F", "chg_20d", 0.0)
    bdry_last = yval("BDRY", "last", 0.0)
    bdry_20d = yval("BDRY", "chg_20d", 0.0)
    boat_last = yval("BOAT", "last", 0.0)
    boat_20d = yval("BOAT", "chg_20d", 0.0)
    zim_last = yval("ZIM", "last", 0.0)
    zim_20d = yval("ZIM", "chg_20d", 0.0)
    hz_disrupt = pm_hz.get("disruption_pct") if pm_hz else None
    hl2, rec2 = headlines("maritime-risk")

    ship_surge = max(0.0, bdry_20d) * 0.4 + max(0.0, boat_20d) * 0.4 + max(0.0, zim_20d) * 0.4
    ship_vol = (
        yval("BDRY", "avg_abs_ret", 0.0)
        + yval("BOAT", "avg_abs_ret", 0.0)
        + yval("ZIM", "avg_abs_ret", 0.0)
    ) / 3.0
    hz_component = (hz_disrupt / 100.0) * 26.0 if hz_disrupt is not None else 10.0
    media_pts2 = clamp(rec2 * 0.3, 0, 4)
    s2 = (
        18.0
        + clamp((bz_last - 62.0) * 0.65, 0, 22)
        + clamp(max(0.0, bz_20d) * 0.9, 0, 14)
        + clamp(ship_surge + ship_vol * 2.0, 0, 18)
        + clamp(hz_component, 0, 26)
        + media_pts2
    )
    score2 = int(round(clamp(s2)))
    m2_metrics = [
        {"label": "BZ=F", "value": fmt_usd(bz_last, 1), "change": f"{fmt_pct(bz_1d)} 1D"},
        {"label": "BDRY", "value": fmt_usd(bdry_last, 2), "change": f"{fmt_pct(bdry_20d)} 20D"},
        {"label": "BOAT", "value": fmt_usd(boat_last, 2), "change": f"{fmt_pct(boat_20d)} 20D"},
        {"label": "ZIM", "value": fmt_usd(zim_last, 2), "change": f"{fmt_pct(zim_20d)} 20D"},
    ]
    if pm_hz and hz_disrupt is not None:
        hz_label = (
            f"Hormuz chưa bình thường hóa {hz_disrupt:.1f}% (YES 'bình thường': {pm_hz['yes_pct']:.1f}%)"
            if pm_hz.get("is_normalization")
            else f"Polymarket Hormuz ở mức {pm_hz['yes_pct']:.1f}%"
        )
        m2_metrics.append({"label": "Hormuz Odds", "value": f"{hz_disrupt:.1f}%", "change": "Rủi ro gián đoạn"})
    else:
        hz_label = "Chưa có kèo Polymarket Hormuz khả dụng"

    results.append(
        {
            **INDICATOR_META[1],
            "score": score2,
            "delta": None,
            "level": level_from_score(score2),
            "signal_quality": build_signal_quality(score2, media_pts2, rec2),
            "metrics": m2_metrics,
            "sparkline": {"label": "BZ=F (30 ngày)", "unit": "$", "points": ypts("BZ=F", "maritime-risk")},
            "signal_summary": (
                f"Dầu Brent neo ở {fmt_usd(bz_last, 1)} ({fmt_pct(bz_20d)} 20D), cước vận tải BDRY {fmt_pct(bdry_20d)} và ZIM {fmt_pct(zim_20d)} trong 20 phiên. "
                f"{hz_label}."
            ),
            "noise_note": "Phân biệt phát biểu răn đe trên eo biển với giá bảo hiểm thân tàu (war-risk premium) và cước container giao ngay thực tế.",
            "headlines": hl2,
        }
    )

    # 3. Strategic Stockpiles & Rare Earths
    remx_last = yval("REMX", "last", 0.0)
    remx_1d = ymap.get("REMX", {}).get("chg_1d")
    remx_20d = yval("REMX", "chg_20d", 0.0)
    remx_vol = yval("REMX", "avg_abs_ret", 0.0)
    xle_last = yval("XLE", "last", 0.0)
    xle_20d = yval("XLE", "chg_20d", 0.0)
    tnx_last = yval("^TNX", "last", 4.0)
    hl3, rec3 = headlines("strategic-stockpile")

    media_pts3 = clamp(rec3 * 1.1, 0, 14)
    s3 = (
        28.0
        + clamp(abs(remx_20d) * 1.1 + remx_vol * 3.0, 0, 24)
        + clamp(max(0.0, xle_20d) * 0.9, 0, 14)
        + clamp((bz_last - 65.0) * 0.45, 0, 16)
        + media_pts3
    )
    score3 = int(round(clamp(s3)))
    results.append(
        {
            **INDICATOR_META[2],
            "score": score3,
            "delta": None,
            "level": level_from_score(score3),
            "signal_quality": build_signal_quality(score3, media_pts3, rec3),
            "metrics": [
                {"label": "REMX", "value": fmt_usd(remx_last, 2), "change": f"{fmt_pct(remx_1d)} 1D"},
                {"label": "XLE", "value": fmt_usd(xle_last, 2), "change": f"{fmt_pct(xle_20d)} 20D"},
                {"label": "US 10Y", "value": f"{tnx_last:.2f}%", "change": "Lợi suất neo"},
                {"label": "Tin 7 ngày", "value": f"{rec3}", "change": "Đất hiếm/Dự trữ"},
            ],
            "sparkline": {"label": "REMX (30 ngày)", "unit": "$", "points": ypts("REMX", "strategic-stockpile")},
            "signal_summary": (
                f"ETF đất hiếm REMX đạt {fmt_usd(remx_last, 2)} ({fmt_pct(remx_20d)} 20D, biên độ TB {remx_vol:.2f}%/ngày) "
                f"trong khi XLE biến động {fmt_pct(xle_20d)} 20D. Ghi nhận {rec3} bản tin mới trong 7 ngày quanh kiểm soát xuất khẩu và kho dự trữ chiến lược."
            ),
            "noise_note": "Các thông báo mở rộng khai thác mỏ mới mất 5–10 năm mới đi vào tinh luyện; ngắn hạn chỉ nhìn hạn ngạch xuất khẩu và tồn kho thực.",
            "headlines": hl3,
        }
    )

    # 4. Dual-Use Logistics & Strait Deterrence
    ewt_last = yval("EWT", "last", 0.0)
    ewt_1d = ymap.get("EWT", {}).get("chg_1d")
    ewt_20d = yval("EWT", "chg_20d", 0.0)
    ewt_dd = yval("EWT", "drawdown_pct", 0.0)
    tw_odds = pm_tw["yes_pct"] if pm_tw else 8.0
    tw_vol_m = (pm_tw["volume_usd"] / 1e6) if pm_tw else 0.0
    hl4, rec4 = headlines("dual-use-logistics")

    media_pts4 = clamp(rec4 * 0.5, 0, 6)
    s4 = (
        score_taiwan_odds(tw_odds)
        + clamp(abs(min(0.0, ewt_dd)) * 1.4, 0, 14)
        + clamp(abs(min(0.0, ewt_20d)) * 0.7, 0, 8)
        + media_pts4
    )
    score4 = int(round(clamp(s4)))
    results.append(
        {
            **INDICATOR_META[3],
            "score": score4,
            "delta": None,
            "level": level_from_score(score4),
            "signal_quality": build_signal_quality(score4, media_pts4, rec4),
            "metrics": [
                {"label": "Polymarket TW'27", "value": f"{tw_odds:.1f}%", "change": f"${tw_vol_m:.1f}M vol" if tw_vol_m else "Fallback"},
                {"label": "EWT", "value": fmt_usd(ewt_last, 2), "change": f"{fmt_pct(ewt_1d)} 1D"},
                {"label": "EWT 20D", "value": fmt_pct(ewt_20d), "change": f"DD {fmt_pct(ewt_dd)}"},
                {"label": "Tin 7 ngày", "value": f"{rec4}", "change": "Eo biển/Biển Đông"},
            ],
            "sparkline": {"label": "EWT (30 ngày)", "unit": "$", "points": ypts("EWT", "dual-use-logistics")},
            "signal_summary": (
                f"Thị trường tiền thật Polymarket định giá kịch bản xung đột Đài Loan trước hết 2027 ở mức {tw_odds:.1f}% "
                f"(thanh khoản ${tw_vol_m:.1f}M). ETF Đài Loan EWT ở {fmt_usd(ewt_last, 2)} ({fmt_pct(ewt_20d)} 20D, drawdown {fmt_pct(ewt_dd)})."
            ),
            "noise_note": "Các cuộc tập trận thường niên và hình ảnh lan truyền trên mạng xã hội tạo nhiễu cao; theo dõi thanh khoản tiền thật và định giá tài sản Đài Loan.",
            "headlines": hl4,
        }
    )

    # 5. Semiconductor Chain & VN Buffer
    tsm_last = yval("TSM", "last", 0.0)
    tsm_1d = ymap.get("TSM", {}).get("chg_1d")
    tsm_20d = yval("TSM", "chg_20d", 0.0)
    tsm_dd = yval("TSM", "drawdown_pct", 0.0)
    tsm_vol = yval("TSM", "avg_abs_ret", 0.0)
    smh_last = yval("SMH", "last", 0.0)
    smh_20d = yval("SMH", "chg_20d", 0.0)
    vnm_last = yval("VNM", "last", 0.0)
    vnm_20d = yval("VNM", "chg_20d", 0.0)
    hl5, rec5 = headlines("semi-supply-chain")

    semi_dd = abs(min(0.0, tsm_dd)) * 0.6 + abs(min(0.0, yval("SMH", "drawdown_pct", 0.0))) * 0.4
    divergence = abs(tsm_20d - vnm_20d)
    media_pts5 = clamp(rec5 * 0.3, 0, 4)
    s5 = (
        22.0
        + clamp(semi_dd * 1.4, 0, 22)
        + clamp(tsm_vol * 4.5, 0, 18)
        + clamp(divergence * 0.7, 0, 14)
        + clamp(max(0.0, zim_20d) * 0.45, 0, 12)
        + media_pts5
    )
    score5 = int(round(clamp(s5)))
    results.append(
        {
            **INDICATOR_META[4],
            "score": score5,
            "delta": None,
            "level": level_from_score(score5),
            "signal_quality": build_signal_quality(score5, media_pts5, rec5),
            "metrics": [
                {"label": "TSM", "value": fmt_usd(tsm_last, 2), "change": f"{fmt_pct(tsm_1d)} 1D"},
                {"label": "SMH", "value": fmt_usd(smh_last, 2), "change": f"{fmt_pct(smh_20d)} 20D"},
                {"label": "VNM", "value": fmt_usd(vnm_last, 2), "change": f"{fmt_pct(vnm_20d)} 20D"},
                {"label": "Phân kỳ TSM/VNM", "value": f"{divergence:.1f}pt", "change": f"ZIM {fmt_pct(zim_20d)}"},
            ],
            "sparkline": {"label": "TSM (30 ngày)", "unit": "$", "points": ypts("TSM", "semi-supply-chain")},
            "signal_summary": (
                f"TSM giao dịch {fmt_usd(tsm_last, 2)} ({fmt_pct(tsm_20d)} 20D, DD {fmt_pct(tsm_dd)}), SMH {fmt_pct(smh_20d)} 20D. "
                f"So với vùng đệm Việt Nam (VNM {fmt_usd(vnm_last, 2)}, {fmt_pct(vnm_20d)} 20D), độ phân kỳ đạt {divergence:.1f} điểm %."
            ),
            "noise_note": "Đừng đánh đồng một phiên điều chỉnh định giá AI/chip với đứt gãy chuỗi cung ứng vật lý tại Tân Trúc hay chậm trễ giao hàng wafer.",
            "headlines": hl5,
        }
    )

    # 6. Cyber & Subsea Cables
    kev_total = kev["total"] if kev else 0
    kev_7d = kev["added_7d"] if kev else 0
    kev_30d = kev["added_30d"] if kev else 0
    kev_ver = kev["catalog_version"] if kev else "N/A"
    kev_points = kev["points"] if kev else ((prev_inds.get("cyber-subsea") or {}).get("sparkline") or {}).get("points", [])
    hl6, rec6 = headlines("cyber-subsea")

    top_cve = kev["top3"][0]["cve"] if (kev and kev.get("top3")) else "N/A"
    media_pts6 = clamp(rec6 * 1.4, 0, 18)
    s6 = (
        20.0
        + clamp(kev_7d * 3.2, 0, 26)
        + clamp(kev_30d * 0.75, 0, 24)
        + media_pts6
    )
    score6 = int(round(clamp(s6)))
    results.append(
        {
            **INDICATOR_META[5],
            "score": score6,
            "delta": None,
            "level": level_from_score(score6),
            "signal_quality": build_signal_quality(score6, media_pts6, rec6),
            "metrics": [
                {"label": "KEV 7D", "value": f"{kev_7d}", "change": f"{kev_30d} lỗ hổng/30D"},
                {"label": "KEV Tổng", "value": f"{kev_total:,}", "change": f"v{kev_ver}"},
                {"label": "Mới nhất", "value": top_cve, "change": "CISA Active"},
                {"label": "Tin cáp/mạng", "value": f"{rec6}", "change": "7 ngày qua"},
            ],
            "sparkline": {"label": "CISA KEV mới/ngày (30 ngày)", "unit": "", "points": kev_points},
            "signal_summary": (
                f"CISA KEV (v{kev_ver}) ghi nhận tổng {kev_total:,} lỗ hổng đang bị khai thác thực tế, thêm {kev_7d} trong 7 ngày và {kev_30d} trong 30 ngày qua. "
                f"CVE mới nhất: {top_cve}. Có {rec6} bài báo gần đây về cáp ngầm/hạ tầng trọng yếu."
            ),
            "noise_note": "Các bản tin tấn công DDoS ồn ào hay lộ dữ liệu thương mại không quan trọng bằng tốc độ lỗ hổng hạ tầng lõi (KEV) và đứt cáp biển lặp lại.",
            "headlines": hl6,
        }
    )

    # 7. Global Domestic Stasis, Language, Volatility & Capital Flow
    vix_last = yval("^VIX", "last", 18.0)
    vix_1d = ymap.get("^VIX", {}).get("chg_1d")
    vix_20d = yval("^VIX", "chg_20d", 0.0)
    vnd_last = yval("VND=X", "last", 25400.0)
    vnd_20d = yval("VND=X", "chg_20d", 0.0)
    twd_last = yval("TWD=X", "last", 32.0)
    twd_20d = yval("TWD=X", "chg_20d", 0.0)
    ils_last = yval("ILS=X", "last", 3.6)
    ils_20d = yval("ILS=X", "chg_20d", 0.0)
    eis_last = yval("EIS", "last", 70.0)
    eis_20d = yval("EIS", "chg_20d", 0.0)
    epol_last = yval("EPOL", "last", 25.0)
    epol_20d = yval("EPOL", "chg_20d", 0.0)

    hl7_ea, rec7_ea = headlines("language-elite-flow")
    hl7_st, rec7_st = headlines("global-stasis-me-eu")
    hl7_fp, rec7_fp = headlines("global-flashpoints")
    rec7_total = rec7_ea + rec7_st + rec7_fp

    # Merge & deduplicate top 4 headlines across global stasis, flashpoints & East Asia
    merged_hl7: list[dict[str, str]] = []
    seen_titles: set[str] = set()
    for bucket in (hl7_st[:2], hl7_fp[:1], hl7_ea[:1], hl7_st[2:], hl7_fp[1:], hl7_ea[1:]):
        for item in bucket:
            key = item.get("title", "").strip().lower()
            if key and key not in seen_titles:
                seen_titles.add(key)
                merged_hl7.append(item)
            if len(merged_hl7) >= 4:
                break
        if len(merged_hl7) >= 4:
            break

    media_pts7 = clamp(rec7_st * 0.9 + rec7_fp * 0.7 + rec7_ea * 0.8, 0, 20)
    s7 = (
        10.0
        + clamp((vix_last - 12.0) * 1.9, 0, 30)
        + clamp(max(0.0, vnd_20d) * 4.0 + max(0.0, cny_20d) * 3.5 + max(0.0, twd_20d) * 3.5, 0, 18)
        + clamp(max(0.0, ils_20d) * 2.5 + max(0.0, -eis_20d) * 1.1 + max(0.0, -epol_20d) * 1.0, 0, 22)
        + media_pts7
    )
    score7 = int(round(clamp(s7)))
    results.append(
        {
            **INDICATOR_META[6],
            "score": score7,
            "delta": None,
            "level": level_from_score(score7),
            "signal_quality": build_signal_quality(score7, media_pts7, rec7_total),
            "metrics": [
                {"label": "^VIX", "value": fmt_num(vix_last, 1), "change": f"{fmt_pct(vix_1d)} 1D"},
                {"label": "USD/VND", "value": fmt_num(vnd_last, 0), "change": f"{fmt_pct(vnd_20d)} 20D"},
                {"label": "USD/ILS · EIS", "value": f"{fmt_num(ils_last, 2)} · ${fmt_num(eis_last, 1)}", "change": f"EIS {fmt_pct(eis_20d)} 20D"},
                {"label": "EPOL (NATO)", "value": f"${fmt_num(epol_last, 1)}", "change": f"{fmt_pct(epol_20d)} 20D"},
                {"label": "Stasis/Điểm nóng", "value": f"{rec7_total}", "change": "Tin 7 ngày (ĐA/TĐ/EU)"},
            ],
            "sparkline": {"label": "^VIX (30 ngày)", "unit": "", "points": ypts("^VIX", "language-elite-flow")},
            "signal_summary": (
                f"VIX ở {fmt_num(vix_last, 1)} ({fmt_pct(vix_20d)} 20D). "
                f"Áp lực tỷ giá & điểm nóng toàn cầu: USD/VND {fmt_num(vnd_last, 0)} ({fmt_pct(vnd_20d)} 20D), "
                f"USD/TWD {fmt_num(twd_last, 2)} ({fmt_pct(twd_20d)} 20D), "
                f"Israel USD/ILS {fmt_num(ils_last, 2)} ({fmt_pct(ils_20d)} 20D) / EIS {fmt_pct(eis_20d)} 20D, "
                f"sườn NATO EPOL {fmt_pct(epol_20d)} 20D. "
                f"Mật độ 7 ngày: {rec7_st} tin bất ổn nội bộ (ME/EU/US), {rec7_fp} tin leo thang điểm nóng, {rec7_ea} tin trừng phạt/dòng vốn Đông Á."
            ),
            "noise_note": (
                "Bộ lọc Thucydides (Stasis): biểu tình chuyển giao quyền lực 1–2 ngày tại nền dân chủ đa đảng là nhiễu nếu chuỗi chỉ huy an ninh, "
                "cảng biển và tỷ giá (USD/ILS, EIS, EPOL, USD/VND) không rạn nứt đồng thời."
            ),
            "headlines": merged_hl7,
        }
    )

    return results


def get_prev_history_entry(date_str: str) -> dict[str, Any] | None:
    raw_history = load_json_safe(HISTORY_PATH, [])
    if not isinstance(raw_history, list):
        return None
    prev_entry = None
    for entry in sorted(
        (e for e in raw_history if isinstance(e, dict) and e.get("date")),
        key=lambda x: str(x["date"]),
    ):
        if str(entry["date"]) < date_str:
            prev_entry = entry
        else:
            break
    return prev_entry


def compute_silver_framework(
    indicators: list[dict[str, Any]],
    composite_score: int,
    ymap: dict[str, dict[str, Any]],
    pm_tw: dict[str, Any] | None,
    pm_hz: dict[str, Any] | None,
    kev: dict[str, Any] | None,
    rss_map: dict[str, tuple[list[dict[str, str]], int]],
    sources_status: list[dict[str, Any]],
    prev_entry: dict[str, Any] | None,
) -> dict[str, Any]:
    def yval(sym: str, key: str = "last", default: float = 0.0) -> float:
        d = ymap.get(sym)
        if not d:
            return default
        v = d.get(key)
        return float(v) if v is not None and math.isfinite(float(v)) else default

    ind_by_id = {ind["id"]: ind for ind in indicators}
    score1 = int(ind_by_id["sanction-gold"]["score"])
    score2 = int(ind_by_id["maritime-risk"]["score"])
    score3 = int(ind_by_id["strategic-stockpile"]["score"])
    score4 = int(ind_by_id["dual-use-logistics"]["score"])
    score5 = int(ind_by_id["semi-supply-chain"]["score"])
    score6 = int(ind_by_id["cyber-subsea"]["score"])
    score7 = int(ind_by_id["language-elite-flow"]["score"])

    # 1. Ensemble Uncertainty & Dispersion
    weighted_mean = sum(ind["score"] * ind["weight"] for ind in indicators)
    weighted_var = sum(ind["weight"] * ((ind["score"] - weighted_mean) ** 2) for ind in indicators)
    weighted_std = round(math.sqrt(weighted_var), 1)
    ok_count = sum(1 for s in sources_status if s.get("ok"))
    total_sources = max(1, len(sources_status))
    missing_ratio = 1.0 - (ok_count / total_sources)
    margin = int(round(clamp(0.75 * weighted_std + missing_ratio * 18.0 + 2.5, 4.0, 22.0)))
    ci_low = int(clamp(composite_score - margin, 0, 100))
    ci_high = int(clamp(composite_score + margin, 0, 100))
    if weighted_std <= 7.0:
        dispersion_label = "Đồng thuận cao"
    elif weighted_std <= 13.0:
        dispersion_label = "Phân tán trung bình"
    else:
        dispersion_label = "Phân kỳ mạnh"

    uncertainty = {
        "ci_low": ci_low,
        "ci_high": ci_high,
        "margin": margin,
        "weighted_std": weighted_std,
        "dispersion_label": dispersion_label,
        "score_min": min(ind["score"] for ind in indicators),
        "score_max": max(ind["score"] for ind in indicators),
        "missing_sources": total_sources - ok_count,
    }

    # 2. Bayesian Update (Prior -> Evidence -> Posterior)
    if prev_entry is not None:
        raw_prior = prev_entry.get("posterior_score")
        if raw_prior is None:
            raw_prior = prev_entry.get("composite_score", 50)
        prior_score = int(round(clamp(float(raw_prior), 0, 100)))
        prior_source = f"Posterior phiên {prev_entry['date']}"
    else:
        prior_score = 50
        prior_source = "Mỏ neo cơ sở ban đầu (trung tính 50/100)"

    hard_feeds = [s for s in sources_status if not str(s.get("name") or "").startswith("RSS")]
    total_hard = max(1, len(hard_feeds))
    ok_hard = sum(1 for s in hard_feeds if s.get("ok"))
    hard_ok_ratio = ok_hard / total_hard
    evidence_weight = round(0.35 + 0.30 * hard_ok_ratio, 2)
    posterior_score = int(round(clamp(prior_score * (1.0 - evidence_weight) + composite_score * evidence_weight, 0, 100)))
    posterior_shift = posterior_score - prior_score

    # 4 Independent Evidence Channels
    tw_odds = float(pm_tw["yes_pct"]) if pm_tw else 8.0
    hz_disrupt = float(pm_hz["disruption_pct"]) if (pm_hz and pm_hz.get("disruption_pct") is not None) else None
    hz_dir_text = f"Hormuz {hz_disrupt:.1f}% chưa ổn" if hz_disrupt is not None else "Hormuz fallback"
    pm_dir = "up" if ((hz_disrupt is not None and hz_disrupt >= 70.0) or tw_odds >= 12.0) else ("down" if tw_odds < 5.0 and (hz_disrupt or 0.0) < 30.0 else "flat")

    gc_20d = yval("GC=F", "chg_20d", 0.0)
    bz_last = yval("BZ=F", "last", 0.0)
    bdry_20d = yval("BDRY", "chg_20d", 0.0)
    zim_20d = yval("ZIM", "chg_20d", 0.0)
    ewt_dd = yval("EWT", "drawdown_pct", 0.0)
    vix_last = yval("^VIX", "last", 18.0)
    mkt_avg = (score1 + score2 + score3 + score4 + score5) / 5.0
    mkt_dir = "up" if mkt_avg >= 65.0 else ("flat" if mkt_avg >= 45.0 else "down")

    kev_7d = int(kev["added_7d"]) if kev else 0
    kev_30d = int(kev["added_30d"]) if kev else 0
    kev_dir = "up" if kev_7d >= 15 else ("flat" if kev_7d >= 5 else "down")

    total_rss_7d = sum(int(v[1]) for v in rss_map.values())
    rec7_st = int(rss_map.get("global-stasis-me-eu", ([], 0))[1])
    noise_inds = [f"#{i['num']}" for i in indicators if (i.get("signal_quality") or {}).get("tag_key") == "media_noise"]
    quiet_inds = [f"#{i['num']}" for i in indicators if (i.get("signal_quality") or {}).get("tag_key") == "quiet_stress"]
    if noise_inds:
        rss_reading = f"{total_rss_7d} tin/7D · Nghi nhiễu ở {', '.join(noise_inds)}"
        if rec7_st >= 15 and vix_last < 20.0:
            rss_reading = f"{total_rss_7d} tin/7D ({rec7_st} stasis) · VIX {vix_last:.1f} chưa xác nhận"
        rss_dir = "flat"
    else:
        rss_reading = f"{total_rss_7d} tin/7D" + (f" · Ít tin ở {', '.join(quiet_inds)}" if quiet_inds else "")
        rss_dir = "up" if (mkt_dir == "up" and total_rss_7d >= 60) else "flat"

    channels = [
        {
            "name": "Thị trường tiền thật (Polymarket)",
            "reliability": "Tin cậy cao · Tiền thật",
            "reading": f"TW '27 {tw_odds:.1f}% · {hz_dir_text}",
            "direction": pm_dir,
        },
        {
            "name": "Thị trường tài sản & Cước (Yahoo)",
            "reliability": "Tin cậy cao · Định giá thực",
            "reading": f"Vàng {fmt_pct(gc_20d)} · Brent {fmt_usd(bz_last, 1)} · BDRY {fmt_pct(bdry_20d)} · EWT DD {fmt_pct(ewt_dd)}",
            "direction": mkt_dir,
        },
        {
            "name": "Hạ tầng vật lý & Mạng (CISA KEV)",
            "reliability": "Kiểm chứng thực địa",
            "reading": f"+{kev_7d} CVE/7D · +{kev_30d} CVE/30D",
            "direction": kev_dir,
        },
        {
            "name": "Mật độ báo chí & OSINT (9 RSS)",
            "reliability": "Khấu trừ nhiễu (Ioannidis)",
            "reading": rss_reading,
            "direction": rss_dir,
        },
    ]

    # Scenario Taiwan '27 log-odds structural Bayesian adjustment
    p_mkt = clamp(tw_odds / 100.0, 0.005, 0.995)
    lo = math.log(p_mkt / (1.0 - p_mkt))
    delta_lo = clamp(
        (ewt_dd * -0.015)
        + ((score1 - 60) * 0.006)
        + ((score6 - 60) * 0.005)
        + ((vix_last - 20.0) * 0.01),
        -0.35,
        0.45,
    )
    lr = round(math.exp(delta_lo), 2)
    post_p = 1.0 / (1.0 + math.exp(-(lo + delta_lo)))
    post_pct = round(post_p * 100.0, 1)
    band_low_pct = round(max(1.0, post_pct * 0.7), 1)
    band_high_pct = round(min(95.0, post_pct * 1.4), 1)

    scenario_taiwan_27 = {
        "market_prior_pct": round(tw_odds, 1),
        "likelihood_ratio": lr,
        "posterior_pct": post_pct,
        "band_low_pct": band_low_pct,
        "band_high_pct": band_high_pct,
        "note": "Polymarket là mỏ neo đồng thuận đám đông; điều chỉnh Bayesian cấu trúc (EWT DD, Vàng, KEV, VIX) giữ biên thận trọng thay vì tuyên bố điểm đơn lẻ.",
    }

    bayesian = {
        "prior_score": prior_score,
        "prior_source": prior_source,
        "evidence_score": composite_score,
        "evidence_weight": evidence_weight,
        "posterior_score": posterior_score,
        "posterior_shift": posterior_shift,
        "hard_feeds_ok": ok_hard,
        "hard_feeds_total": len(hard_feeds),
        "channels": channels,
        "scenario_taiwan_27": scenario_taiwan_27,
    }

    # 3. Systemic Coupling / Dry-Forest Check
    high_count = sum(1 for i in indicators if i["score"] >= 65)
    watch_count = sum(1 for i in indicators if 40 <= i["score"] < 65)
    calm_count = sum(1 for i in indicators if i["score"] < 40)

    domains = {
        "finance": score1 >= 65,
        "physical": any(s >= 65 for s in (score2, score3, score5)),
        "security": any(s >= 65 for s in (score4, score7)),
        "cyber": score6 >= 65,
    }
    domains_elevated = sum(1 for active in domains.values() if active)

    if high_count >= 5 or (high_count >= 4 and domains_elevated == 4):
        c_key, c_label = "high", "CỘNG HƯỞNG CAO"
    elif high_count >= 3:
        c_key, c_label = "watch", "RỪNG ĐANG KHÔ"
    elif high_count >= 1:
        c_key, c_label = "calm", "CỤC BỘ"
    else:
        c_key, c_label = "calm", "ỔN ĐỊNH"

    coupling_summary = (
        f"{high_count}/7 chỉ báo ở mức CAO trên {domains_elevated}/4 lĩnh vực độc lập "
        "(Tài chính, Vật lý/Vận tải, An ninh, Hạ tầng mạng). "
        "Trung bình tuyến tính dễ che khuất rủi ro tương quan: khi nhiều nhánh cùng đỏ, "
        "hệ thống chuyển từ phản hồi âm ổn định sang vòng phản hồi dương (bài học 2008)."
    )

    coupling = {
        "high_count": high_count,
        "watch_count": watch_count,
        "calm_count": calm_count,
        "domains": domains,
        "domains_elevated": domains_elevated,
        "level_key": c_key,
        "level_label": c_label,
        "summary": coupling_summary,
    }

    return {
        "uncertainty": uncertainty,
        "bayesian": bayesian,
        "coupling": coupling,
    }


def _default_hypotheses(date_str: str) -> list[dict[str, Any]]:
    base_d = datetime.date.fromisoformat(date_str)
    d30 = (base_d + datetime.timedelta(days=30)).isoformat()
    d_q1 = "2027-03-31"
    return [
        {
            "id": "H1",
            "indicator_ref": "#2 Hàng hải",
            "question": "Dầu Brent (BZ=F) chạm hoặc vượt $100/thùng trước hạn?",
            "resolution_rule": "Đóng cửa / giá giao dịch BZ=F ≥ $100.0",
            "created_date": date_str,
            "deadline": d30,
            "initial_prior_pct": 22.0,
            "posterior_pct": 22.0,
            "current_metric": "",
            "status": "open",
            "outcome": None,
            "brier_score": None,
            "history": [],
        },
        {
            "id": "H2",
            "indicator_ref": "#4 Đài Loan",
            "question": "Polymarket Đài Loan '27 vượt mốc 15% xác suất trước hết Q1/2027?",
            "resolution_rule": "Polymarket YES ≥ 15.0% bất kỳ phiên nào trước hạn",
            "created_date": date_str,
            "deadline": d_q1,
            "initial_prior_pct": 12.0,
            "posterior_pct": 12.0,
            "current_metric": "",
            "status": "open",
            "outcome": None,
            "brier_score": None,
            "history": [],
        },
        {
            "id": "H3",
            "indicator_ref": "#6 Mạng/KEV",
            "question": "CISA KEV ghi nhận ≥ 50 lỗ hổng khai thác mới trong cửa sổ 30 ngày?",
            "resolution_rule": "Tại ngày chốt hạn, chỉ số KEV 30D ≥ 50",
            "created_date": date_str,
            "deadline": d30,
            "initial_prior_pct": 55.0,
            "posterior_pct": 55.0,
            "current_metric": "",
            "status": "open",
            "outcome": None,
            "brier_score": None,
            "history": [],
        },
        {
            "id": "H4",
            "indicator_ref": "#7 Stasis",
            "question": "Bất ổn nội bộ lan sang tài sản: VIX ≥ 25 hoặc USD/ILS ≥ 3.60?",
            "resolution_rule": "^VIX ≥ 25.0 hoặc USD/ILS ≥ 3.60 bất kỳ phiên nào trước hạn",
            "created_date": date_str,
            "deadline": d30,
            "initial_prior_pct": 30.0,
            "posterior_pct": 30.0,
            "current_metric": "",
            "status": "open",
            "outcome": None,
            "brier_score": None,
            "history": [],
        },
    ]


def _logodds_shift(prior_pct: float, delta_lo: float) -> float:
    p = clamp(prior_pct / 100.0, 0.01, 0.99)
    lo = math.log(p / (1.0 - p))
    post = 1.0 / (1.0 + math.exp(-(lo + clamp(delta_lo, -1.6, 1.6))))
    return round(clamp(post * 100.0, 1.0, 99.0), 1)


def update_calibration(
    date_str: str,
    ymap: dict[str, dict[str, Any]],
    pm_tw: dict[str, Any] | None,
    pm_hz: dict[str, Any] | None,
    kev: dict[str, Any] | None,
    indicators: list[dict[str, Any]],
) -> dict[str, Any]:
    def yval(sym: str, key: str = "last", default: float = 0.0) -> float:
        d = ymap.get(sym)
        if not d:
            return default
        v = d.get(key)
        return float(v) if v is not None and math.isfinite(float(v)) else default

    raw_cal = load_json_safe(CALIBRATION_PATH, None)
    if not isinstance(raw_cal, dict) or not isinstance(raw_cal.get("hypotheses"), list) or not raw_cal["hypotheses"]:
        hypotheses = _default_hypotheses(date_str)
    else:
        hypotheses = raw_cal["hypotheses"]

    bz_last = yval("BZ=F", "last", 0.0)
    hz_disrupt = float(pm_hz["disruption_pct"]) if (pm_hz and pm_hz.get("disruption_pct") is not None) else 50.0
    tw_odds = float(pm_tw["yes_pct"]) if pm_tw else 8.0
    ewt_dd = yval("EWT", "drawdown_pct", 0.0)
    kev_30d = int(kev["added_30d"]) if kev else 0
    kev_7d = int(kev["added_7d"]) if kev else 0
    vix_last = yval("^VIX", "last", 18.0)
    ils_last = yval("ILS=X", "last", 3.3)
    ind_by_id = {i["id"]: i for i in indicators}
    rec7_total = int((ind_by_id.get("language-elite-flow", {}).get("signal_quality") or {}).get("rec_7d", 0))

    live_specs = {
        "H1": (
            _logodds_shift(22.0, ((bz_last - 85.0) * 0.06) + ((hz_disrupt - 70.0) * 0.012)),
            f"Brent {fmt_usd(bz_last, 1)} · Hormuz {hz_disrupt:.1f}%",
            bz_last >= 100.0,
            False,
        ),
        "H2": (
            _logodds_shift(12.0, ((tw_odds - 8.0) * 0.22) + (abs(min(0.0, ewt_dd)) * 0.02)),
            f"Polymarket {tw_odds:.1f}% · EWT DD {fmt_pct(ewt_dd)}",
            tw_odds >= 15.0,
            False,
        ),
        "H3": (
            _logodds_shift(55.0, ((kev_30d - 45.0) * 0.04) + ((kev_7d - 10.0) * 0.03)),
            f"KEV 30D: {kev_30d} · 7D: {kev_7d}",
            False,
            kev_30d >= 50,
        ),
        "H4": (
            _logodds_shift(30.0, ((vix_last - 19.0) * 0.14) + ((ils_last - 3.35) * 2.2) + (min(rec7_total, 40) * 0.005)),
            f"VIX {vix_last:.1f} · USD/ILS {ils_last:.2f} · {rec7_total} tin",
            (vix_last >= 25.0 or ils_last >= 3.60),
            False,
        ),
    }

    for h in hypotheses:
        hid = str(h.get("id") or "")
        spec = live_specs.get(hid)
        if not spec:
            continue
        post_pct, metric_str, hit_anytime, hit_at_deadline = spec
        h["current_metric"] = metric_str

        if h.get("status") == "open":
            prior_hist = [pt for pt in (h.get("history") or []) if isinstance(pt, dict) and str(pt.get("d", "")) < date_str]
            forecast_for_brier = float(prior_hist[-1]["p"]) if prior_hist else float(h.get("initial_prior_pct", post_pct))

            h["posterior_pct"] = post_pct
            # Upsert today's entry without compounding on same-day re-runs
            hist_map: dict[str, float] = {
                str(pt["d"]): float(pt["p"])
                for pt in (h.get("history") or [])
                if isinstance(pt, dict) and pt.get("d")
            }
            hist_map[date_str] = post_pct
            h["history"] = [{"d": d, "p": hist_map[d]} for d in sorted(hist_map.keys())][-60:]

            deadline = str(h.get("deadline") or "")
            resolved_outcome: int | None = None
            if hit_anytime:
                resolved_outcome = 1
            elif deadline and date_str >= deadline:
                resolved_outcome = 1 if hit_at_deadline else 0

            if resolved_outcome is not None:
                h["status"] = "resolved"
                h["outcome"] = resolved_outcome
                h["resolved_date"] = date_str
                h["brier_score"] = round(((forecast_for_brier / 100.0) - resolved_outcome) ** 2, 4)

    open_count = sum(1 for h in hypotheses if h.get("status") == "open")
    resolved_briers = [float(h["brier_score"]) for h in hypotheses if h.get("status") == "resolved" and h.get("brier_score") is not None]
    avg_brier = round(sum(resolved_briers) / len(resolved_briers), 4) if resolved_briers else None

    cal_obj = {
        "updated_date": date_str,
        "hypotheses": hypotheses,
        "brier_summary": {
            "open_count": open_count,
            "resolved_count": len(resolved_briers),
            "avg_brier_score": avg_brier,
            "reference_random": 0.25,
        },
    }
    CALIBRATION_PATH.write_text(json.dumps(cal_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return cal_obj


def update_history(
    date_str: str,
    composite_score: int,
    indicators: list[dict[str, Any]],
    silver_framework: dict[str, Any] | None = None,
) -> tuple[int | None, dict[str, int | None]]:
    raw_history = load_json_safe(HISTORY_PATH, [])
    if not isinstance(raw_history, list):
        raw_history = []

    by_date: dict[str, dict[str, Any]] = {}
    for entry in raw_history:
        if isinstance(entry, dict) and entry.get("date"):
            by_date[str(entry["date"])] = entry

    scores_map = {ind["id"]: int(ind["score"]) for ind in indicators}
    entry_obj: dict[str, Any] = {
        "date": date_str,
        "composite_score": int(composite_score),
        "scores": scores_map,
    }
    if silver_framework:
        unc = silver_framework.get("uncertainty") or {}
        bay = silver_framework.get("bayesian") or {}
        cpl = silver_framework.get("coupling") or {}
        entry_obj["ci_low"] = unc.get("ci_low")
        entry_obj["ci_high"] = unc.get("ci_high")
        entry_obj["posterior_score"] = bay.get("posterior_score")
        entry_obj["high_count"] = cpl.get("high_count")

    by_date[date_str] = entry_obj

    sorted_history = [by_date[d] for d in sorted(by_date.keys())]
    HISTORY_PATH.write_text(json.dumps(sorted_history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Find strictly previous entry before date_str
    prev_entry = None
    for entry in sorted_history:
        if entry["date"] < date_str:
            prev_entry = entry
        else:
            break

    if not prev_entry:
        return None, {ind["id"]: None for ind in indicators}

    comp_delta = int(composite_score) - int(prev_entry.get("composite_score", composite_score))
    prev_scores = prev_entry.get("scores") or {}
    ind_deltas = {
        ind["id"]: (int(ind["score"]) - int(prev_scores[ind["id"]])) if ind["id"] in prev_scores else None
        for ind in indicators
    }
    return comp_delta, ind_deltas


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch live data for Critical Indicators dashboard.")
    parser.add_argument("--date", dest="target_date", default=None, help="Target date YYYY-MM-DD (default: UTC+7 today)")
    args = parser.parse_args()

    now_local = datetime.datetime.now(LOCAL_TZ)
    date_str = args.target_date or now_local.strftime("%Y-%m-%d")
    try:
        ref_date = datetime.date.fromisoformat(date_str)
    except ValueError:
        raise SystemExit(f"Invalid --date format: {date_str} (expected YYYY-MM-DD)")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    prev_data = load_json_safe(LATEST_PATH, None)
    prev_inds = _prev_indicator_map(prev_data)

    sources_status: list[dict[str, Any]] = []

    # 1. Yahoo Finance symbols
    sym_to_ind = {
        "GC=F": "sanction-gold",
        "DX-Y.NYB": "sanction-gold",
        "CNY=X": "sanction-gold",
        "BZ=F": "maritime-risk",
        "BDRY": "maritime-risk",
        "BOAT": "maritime-risk",
        "ZIM": "maritime-risk",
        "REMX": "strategic-stockpile",
        "XLE": "strategic-stockpile",
        "^TNX": "strategic-stockpile",
        "EWT": "dual-use-logistics",
        "TSM": "semi-supply-chain",
        "SMH": "semi-supply-chain",
        "VNM": "semi-supply-chain",
        "^VIX": "language-elite-flow",
        "VND=X": "language-elite-flow",
        "ILS=X": "language-elite-flow",
        "EIS": "language-elite-flow",
        "EPOL": "language-elite-flow",
        "TWD=X": "language-elite-flow",
    }

    ymap: dict[str, dict[str, Any]] = {}
    for sym, _label in YAHOO_SYMBOLS:
        try:
            d = fetch_yahoo_symbol(sym)
            ymap[sym] = d
            sources_status.append({"name": f"Yahoo {sym}", "ok": True, "note": f"{len(d['points'])} pts"})
        except Exception as exc:
            fb = fallback_yahoo(sym, prev_inds, sym_to_ind.get(sym, ""))
            if fb:
                ymap[sym] = fb
                sources_status.append({"name": f"Yahoo {sym}", "ok": False, "note": f"fallback: {_err_label(exc)}"})
            else:
                sources_status.append({"name": f"Yahoo {sym}", "ok": False, "note": f"error: {_err_label(exc)}"})

    # 2. Polymarket Taiwan & Hormuz
    pm_tw: dict[str, Any] | None = None
    try:
        pm_tw = fetch_polymarket_taiwan()
        sources_status.append(
            {"name": "Polymarket Taiwan '27", "ok": True, "note": f"{pm_tw['yes_pct']:.1f}% ({pm_tw['note']})"}
        )
    except Exception as exc:
        prev_odds = _prev_metric_number(prev_inds.get("dual-use-logistics"), "Polymarket")
        if prev_odds is not None:
            pm_tw = {"yes_pct": prev_odds, "volume_usd": 0.0, "ok": False}
        sources_status.append({"name": "Polymarket Taiwan '27", "ok": False, "note": f"fallback: {_err_label(exc)}"})

    pm_hz: dict[str, Any] | None = None
    try:
        pm_hz = fetch_polymarket_hormuz()
        sources_status.append(
            {"name": "Polymarket Hormuz", "ok": True, "note": f"disrupt {pm_hz['disruption_pct']:.1f}%"}
        )
    except Exception as exc:
        prev_hz = _prev_metric_number(prev_inds.get("maritime-risk"), "Hormuz")
        if prev_hz is not None:
            pm_hz = {"yes_pct": 100.0 - prev_hz, "disruption_pct": prev_hz, "is_normalization": True, "volume_usd": 0.0, "ok": False}
        sources_status.append({"name": "Polymarket Hormuz", "ok": False, "note": f"fallback: {_err_label(exc)}"})

    # 3. CISA KEV
    kev: dict[str, Any] | None = None
    try:
        kev = fetch_cisa_kev(ref_date)
        sources_status.append(
            {"name": "CISA KEV", "ok": True, "note": f"{kev['total']:,} CVEs · v{kev['catalog_version']}"}
        )
    except Exception as exc:
        prev_kev = prev_inds.get("cyber-subsea")
        if prev_kev:
            kev = {
                "total": int(_prev_metric_number(prev_kev, "KEV Tổng") or 0),
                "added_7d": int(_prev_metric_number(prev_kev, "KEV 7D") or 0),
                "added_30d": 0,
                "catalog_version": "fallback",
                "top3": [],
                "points": (prev_kev.get("sparkline") or {}).get("points", []),
                "ok": False,
            }
        sources_status.append({"name": "CISA KEV", "ok": False, "note": f"fallback: {_err_label(exc)}"})

    # 4. Google News RSS feeds
    rss_map: dict[str, tuple[list[dict[str, str]], int]] = {}
    for ind_id, (feed_name, url) in RSS_FEEDS.items():
        try:
            items, recent = fetch_rss_feed(url, max_items=4)
            rss_map[ind_id] = (items, recent)
            sources_status.append({"name": feed_name, "ok": True, "note": f"{len(items)} items / {recent} 7d"})
        except Exception as exc:
            rss_map[ind_id] = ([], 0)
            sources_status.append({"name": feed_name, "ok": False, "note": f"fallback: {_err_label(exc)}"})

    # 5. Build indicators & composite score
    indicators = build_indicators(ymap, pm_tw, pm_hz, kev, rss_map, prev_inds)
    weighted_sum = sum(ind["score"] * ind["weight"] for ind in indicators)
    composite_score = int(round(clamp(weighted_sum)))
    composite_level = level_from_score(composite_score)

    # 5b. Nate Silver Signal & Noise framework (uncertainty, Bayesian update, coupling, calibration)
    prev_hist_entry = get_prev_history_entry(date_str)
    silver_framework = compute_silver_framework(
        indicators,
        composite_score,
        ymap,
        pm_tw,
        pm_hz,
        kev,
        rss_map,
        sources_status,
        prev_hist_entry,
    )
    calibration = update_calibration(date_str, ymap, pm_tw, pm_hz, kev, indicators)

    # 6. History & day-over-day deltas
    composite_delta, ind_deltas = update_history(date_str, composite_score, indicators, silver_framework)
    for ind in indicators:
        ind["delta"] = ind_deltas.get(ind["id"])

    # 7. Macro tape (exact 4 tiles)
    gc = ymap.get("GC=F")
    bz = ymap.get("BZ=F")
    vnd = ymap.get("VND=X")
    vix = ymap.get("^VIX")

    macro_tape = [
        {
            "id": "gold",
            "label": "Vàng (COMEX)",
            "value": fmt_usd(gc["last"], 0) if gc else "N/A",
            "delta": fmt_pct(gc["chg_1d"]) if gc else "N/A",
            "sub": "GC=F · 1D",
        },
        {
            "id": "brent",
            "label": "Dầu Brent",
            "value": fmt_usd(bz["last"], 1) if bz else "N/A",
            "delta": fmt_pct(bz["chg_1d"]) if bz else "N/A",
            "sub": "BZ=F · 1D",
        },
        {
            "id": "taiwan_odds",
            "label": "Polymarket Đài Loan '27",
            "value": f"{pm_tw['yes_pct']:.1f}%" if pm_tw else "N/A",
            "delta": "Live" if (pm_tw and pm_tw.get("ok")) else "Fallback",
            "sub": "Thị trường tiền thật",
        },
        {
            "id": "vnd_vix",
            "label": "USD/VND · VIX",
            "value": f"{fmt_num(vnd['last'], 0) if vnd else 'N/A'} · {fmt_num(vix['last'], 1) if vix else 'N/A'}",
            "delta": f"VIX {fmt_pct(vix['chg_1d'])}" if vix else "N/A",
            "sub": "Tỷ giá & Biến động",
        },
    ]

    # 8. Daily intelligence brief
    top_ind = max(indicators, key=lambda x: x["score"])
    tw_str = f"{pm_tw['yes_pct']:.1f}%" if pm_tw else "N/A"
    gc_str = fmt_usd(gc["last"], 0) if gc else "N/A"
    bz_str = fmt_usd(bz["last"], 1) if bz else "N/A"
    vix_str = fmt_num(vix["last"], 1) if vix else "N/A"
    vnd_str = fmt_num(vnd["last"], 0) if vnd else "N/A"
    kev_7d_str = f"{kev['added_7d']}" if kev else "N/A"
    hz_note = (
        f", Polymarket Hormuz chưa bình thường hóa {pm_hz['disruption_pct']:.1f}%"
        if (pm_hz and pm_hz.get("disruption_pct") is not None)
        else ""
    )

    unc = silver_framework["uncertainty"]
    bay = silver_framework["bayesian"]
    cpl = silver_framework["coupling"]
    noise_flags = [f"#{i['num']}" for i in indicators if (i.get("signal_quality") or {}).get("tag_key") == "media_noise"]
    quiet_flags = [f"#{i['num']}" for i in indicators if (i.get("signal_quality") or {}).get("tag_key") == "quiet_stress"]
    sq_parts: list[str] = []
    if noise_flags:
        sq_parts.append(f"cảnh báo dương tính giả ở {', '.join(noise_flags)}")
    if quiet_flags:
        sq_parts.append(f"áp lực ngầm ít tin ở {', '.join(quiet_flags)}")
    sq_note = ("; bộ lọc Signal/Noise: " + ", ".join(sq_parts)) if sq_parts else ""

    daily_brief = {
        "headline": (
            f"Tổng hợp {composite_score}/100 (khoảng 80%: {unc['ci_low']}–{unc['ci_high']}, "
            f"Posterior {bay['posterior_score']}) — điểm nóng lớn nhất: {top_ind['name']} ({top_ind['score']}/100)."
        ),
        "bullets": [
            f"Tín hiệu cứng & Cộng hưởng ({cpl['high_count']}/7 CAO · {cpl['level_label']}): vàng {gc_str} ({fmt_pct(gc['chg_20d']) if gc else 'N/A'} 20D) nền PBOC {PBOC_GOLD_TONNES:,.1f}t; Brent {bz_str}{hz_note}.",
            f"Mỏ neo tiền thật & Vĩ mô: Polymarket Đài Loan '27 ở {tw_str} (Bayesian cấu trúc {bay['scenario_taiwan_27']['posterior_pct']:.1f}%); VIX {vix_str}, USD/VND {vnd_str}.",
            (
                f"Hạ tầng mạng: CISA KEV +{kev_7d_str} lỗ hổng/7D ({kev['total']:,} tổng){sq_note}."
                if kev
                else f"Hạ tầng mạng đang dùng dữ liệu dự phòng KEV{sq_note}."
            ),
        ],
    }

    output = {
        "date": date_str,
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
        "composite_score": composite_score,
        "composite_level": composite_level,
        "composite_delta": composite_delta,
        "daily_brief": daily_brief,
        "macro_tape": macro_tape,
        "silver_framework": silver_framework,
        "calibration": calibration,
        "indicators": indicators,
        "sources_status": sources_status,
    }

    day_path = DATA_DIR / f"{date_str}.json"
    serialized = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    day_path.write_text(serialized, encoding="utf-8")
    LATEST_PATH.write_text(serialized, encoding="utf-8")

    ok_count = sum(1 for s in sources_status if s["ok"])
    print(f"[fetch.py] date={date_str} composite={composite_score} ({composite_level}) sources={ok_count}/{len(sources_status)}")
    for ind in indicators:
        print(f"  #{ind['num']} {ind['id']}: {ind['score']} ({ind['level']}) | {len(ind['sparkline']['points'])} pts | {len(ind['headlines'])} news")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
