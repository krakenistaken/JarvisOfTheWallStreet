"""
Maritime Chokepoints, Open AIS Telemetry, and Live Macro Commodity Benchmarks.
Uses:
- Open AIS endpoint (meri.digitraffic.fi) for live vessel density sample (no API key)
- Existing backend/web_search.py (Google News RSS) for chokepoint & freight disruptions
- yfinance for live commodity/sector prices & 7-day percentage changes
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import yfinance as yf

# Ensure backend root is importable so we reuse web_search.py directly
_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from web_search import search_google_news  # noqa: E402

from .registry import MARITIME_CHOKEPOINTS, MARKET_BENCHMARKS

DIGITRAFFIC_AIS_URL = "https://meri.digitraffic.fi/api/ais/v1/locations"
_AIS_HEADERS = {
    "User-Agent": "JarvisWallStreet-LogisticsRadar/1.0",
    "Accept": "application/json",
    "Accept-Encoding": "gzip",
}

RISK_KEYWORDS_HIGH = (
    "attack", "missile", "drone", "seize", "blockade", "closure", "closed",
    "suspend", "reroute", "strike", "war", "crisis", "surge", "spike",
)
RISK_KEYWORDS_WATCH = (
    "delay", "congestion", "drought", "tension", "restriction", "slowdown",
    "backlog", "warning", "sanction", "insurance", "freight", "tariff",
)


async def _fetch_open_ais_sample() -> dict[str, Any]:
    """
    Fetch live open AIS vessel positions from Finnish Digitraffic API (Baltic/North Sea corridor).
    No API key required; gracefully degrades if unreachable.
    """
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(12.0, connect=6.0)) as client:
            resp = await client.get(DIGITRAFFIC_AIS_URL, headers=_AIS_HEADERS)
            if resp.status_code != 200:
                return {
                    "status": "degraded",
                    "source": "Digitraffic Open AIS (Baltic / North Corridor)",
                    "vessels_total": 0,
                    "vessels_underway": 0,
                    "vessels_anchored": 0,
                    "avg_speed_knots": None,
                    "note": f"AIS HTTP {resp.status_code}",
                }
            data = resp.json()
            features = data.get("features", []) if isinstance(data, dict) else []
            total = len(features)
            underway = 0
            anchored = 0
            speeds: list[float] = []
            for feat in features[:2500]:
                props = feat.get("properties") or {}
                sog = props.get("sog")
                if isinstance(sog, (int, float)):
                    if sog > 1.0:
                        underway += 1
                        if sog < 40.0:
                            speeds.append(float(sog))
                    else:
                        anchored += 1
            avg_spd = round(sum(speeds) / len(speeds), 1) if speeds else None
            return {
                "status": "online",
                "source": "Digitraffic Open AIS (Baltic / North Corridor)",
                "vessels_total": total,
                "vessels_underway": underway,
                "vessels_anchored": anchored,
                "avg_speed_knots": avg_spd,
                "note": "Live open AIS stream (Baltic / Northern Europe corridor sample)",
            }
    except Exception as e:
        return {
            "status": "degraded",
            "source": "Digitraffic Open AIS",
            "vessels_total": 0,
            "vessels_underway": 0,
            "vessels_anchored": 0,
            "avg_speed_knots": None,
            "note": f"Open AIS stream temporarily unavailable: {str(e)[:120]}",
        }


def _classify_chokepoint_status(news_items: list[dict[str, Any]]) -> str:
    combined = " ".join((n.get("title", "") + " " + n.get("body", "")).lower() for n in news_items)
    high_hits = sum(1 for kw in RISK_KEYWORDS_HIGH if kw in combined)
    watch_hits = sum(1 for kw in RISK_KEYWORDS_WATCH if kw in combined)
    if high_hits >= 2:
        return "ELEVATED"
    if high_hits >= 1 or watch_hits >= 2:
        return "WATCH"
    return "NORMAL"


def _fetch_chokepoint_news_sync(cp: dict[str, Any]) -> dict[str, Any]:
    try:
        articles = search_google_news(cp["news_query"], max_results=4, lang="en")
    except Exception as e:
        print(f"[logistics.maritime] News fetch failed for {cp['id']}: {e}")
        articles = []

    clean_news = [
        {
            "title": a.get("title", ""),
            "url": a.get("url") or a.get("href", ""),
            "source": a.get("source") or "Google News",
            "published": a.get("published", ""),
        }
        for a in articles
        if a.get("title") and (a.get("url") or a.get("href"))
    ][:4]

    return {
        "id": cp["id"],
        "name": cp["name"],
        "share_note": cp["share_note"],
        "related_tickers": cp["related_tickers"],
        "status": _classify_chokepoint_status(articles),
        "news_count": len(clean_news),
        "headlines": clean_news,
    }


_TV_SYMBOL_MAP: dict[str, str] = {
    "BZ=F": "TVC:UKOIL",
    "CL=F": "TVC:USOIL",
    "GC=F": "TVC:GOLD",
    "BDRY": "AMEX:BDRY",
    "FRO": "NYSE:FRO",
    "FDX": "NYSE:FDX",
    "UPS": "NYSE:UPS",
    "ITA": "CBOE:ITA",
}


def _fetch_yahoo_chart_fallback(sym: str) -> list[float]:
    """Direct Yahoo Finance v8 chart API (query2 then query1)."""
    import urllib.parse
    import requests

    enc = urllib.parse.quote(sym, safe="")
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
    }
    for host in ("query2.finance.yahoo.com", "query1.finance.yahoo.com"):
        url = f"https://{host}/v8/finance/chart/{enc}?range=14d&interval=1d"
        try:
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code != 200:
                continue
            data = resp.json()
            results = data.get("chart", {}).get("result") or []
            if not results:
                continue
            quote = results[0].get("indicators", {}).get("quote", [{}])[0]
            raw_closes = quote.get("close") or []
            closes = [float(x) for x in raw_closes if isinstance(x, (int, float))]
            if closes:
                return closes
        except Exception:
            continue
    return []


def _fetch_tradingview_benchmarks_sync() -> dict[str, dict[str, float | None]]:
    """Single-shot TradingView global scanner fallback for live price + 7d/1d % change."""
    import requests

    tv_to_sym = {v: k for k, v in _TV_SYMBOL_MAP.items()}
    payload = {
        "symbols": {"tickers": list(_TV_SYMBOL_MAP.values())},
        "columns": ["close", "Perf.W", "change"],
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Accept": "application/json",
    }
    out: dict[str, dict[str, float | None]] = {}
    try:
        resp = requests.post(
            "https://scanner.tradingview.com/global/scan",
            json=payload,
            headers=headers,
            timeout=8,
        )
        if resp.status_code == 200:
            for row in (resp.json().get("data") or []):
                tv_sym = row.get("s")
                cols = row.get("d") or []
                orig_sym = tv_to_sym.get(tv_sym)
                if orig_sym and len(cols) >= 3 and isinstance(cols[0], (int, float)):
                    out[orig_sym] = {
                        "price": round(float(cols[0]), 2),
                        "change_7d_pct": round(float(cols[1]), 2) if isinstance(cols[1], (int, float)) else None,
                        "change_1d_pct": round(float(cols[2]), 2) if isinstance(cols[2], (int, float)) else None,
                    }
    except Exception as e:
        print(f"[logistics.maritime] TradingView benchmark fallback error: {e}")
    return out


def _fetch_single_benchmark_sync(item: dict[str, str]) -> dict[str, Any]:
    sym = item["symbol"]
    # Try direct Yahoo v8 chart first (fast & reliable), then yfinance fallback
    closes: list[float] = _fetch_yahoo_chart_fallback(sym)
    if not closes:
        try:
            hist = yf.Ticker(sym).history(period="14d", interval="1d", auto_adjust=False)
            if hist is not None and not hist.empty and "Close" in hist.columns:
                closes = [float(x) for x in hist["Close"].dropna().tolist()]
        except Exception:
            pass

    if not closes:
        return {
            **item,
            "price": None,
            "change_1d_pct": None,
            "change_7d_pct": None,
            "status": "unavailable",
        }

    latest = closes[-1]
    prev_1d = closes[-2] if len(closes) >= 2 else latest
    ref_7d = closes[-6] if len(closes) >= 6 else closes[0]

    chg_1d = round(((latest - prev_1d) / prev_1d) * 100.0, 2) if prev_1d else None
    chg_7d = round(((latest - ref_7d) / ref_7d) * 100.0, 2) if ref_7d else None

    return {
        **item,
        "price": round(latest, 2),
        "change_1d_pct": chg_1d,
        "change_7d_pct": chg_7d,
        "status": "ok",
    }


async def fetch_maritime_and_market_telemetry() -> dict[str, Any]:
    """Fetch open AIS sample, chokepoint news, and yfinance/fallback macro commodity benchmarks."""
    fetched_at = datetime.now(timezone.utc).isoformat()

    ais_task = _fetch_open_ais_sample()
    cp_tasks = [asyncio.to_thread(_fetch_chokepoint_news_sync, cp) for cp in MARITIME_CHOKEPOINTS]
    mkt_tasks = [asyncio.to_thread(_fetch_single_benchmark_sync, b) for b in MARKET_BENCHMARKS]

    all_results = await asyncio.gather(ais_task, *cp_tasks, *mkt_tasks, return_exceptions=True)

    ais_sample = (
        all_results[0]
        if isinstance(all_results[0], dict)
        else {"status": "degraded", "vessels_total": 0}
    )

    n_cp = len(MARITIME_CHOKEPOINTS)
    chokepoints: list[dict[str, Any]] = []
    for res in all_results[1 : 1 + n_cp]:
        if isinstance(res, dict):
            chokepoints.append(res)

    benchmarks: dict[str, dict[str, Any]] = {}
    missing_any = False
    for res in all_results[1 + n_cp :]:
        if isinstance(res, dict) and res.get("symbol"):
            benchmarks[res["symbol"]] = res
            if res.get("price") is None:
                missing_any = True

    if missing_any:
        tv_map = await asyncio.to_thread(_fetch_tradingview_benchmarks_sync)
        for sym, b in benchmarks.items():
            if b.get("price") is None and sym in tv_map:
                b.update(tv_map[sym])
                b["status"] = "ok"

    return {
        "fetched_at": fetched_at,
        "ais_live": ais_sample,
        "chokepoints": chokepoints,
        "benchmarks": benchmarks,
    }
