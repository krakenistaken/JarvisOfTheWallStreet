"""
Multi-Agent AI Analysis Engine for Air & Maritime Intelligence (100% English, Wall Street focus).
Runs 3 specialized agents in parallel + 1 Macro Chief Strategist synthesizer
using existing backend/llm_client.py.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from llm_client import generate_json, get_active_model, get_active_provider  # noqa: E402


def build_compact_telemetry_summary(
    aviation: dict[str, Any],
    maritime: dict[str, Any],
    deltas: dict[str, Any],
) -> dict[str, Any]:
    """Compress aviation, maritime, benchmark, and 7d delta telemetry into token-efficient JSON."""
    hotspots_compact = {}
    for hid, h in (aviation.get("hotspots") or {}).items():
        hd = (deltas.get("hotspots") or {}).get(hid, {})
        hotspots_compact[hid] = {
            "name": h.get("name"),
            "military_count": h.get("count", 0),
            "avg_7d": hd.get("avg_7d"),
            "delta_7d_pct": hd.get("delta_7d_pct"),
            "status": hd.get("status", "baseline"),
            "sample_types": list(
                dict.fromkeys(
                    a.get("type", "MIL")
                    for a in (h.get("sample_aircraft") or [])
                    if a.get("type")
                )
            )[:5],
        }

    cargo_compact = [
        {
            "fleet": f.get("name"),
            "ticker": f.get("ticker"),
            "active_count": f.get("active_count", 0),
        }
        for f in (aviation.get("cargo_fleets") or [])
    ]

    jets_compact = [
        {
            "owner": j.get("owner"),
            "company": j.get("company"),
            "ticker": j.get("ticker"),
            "registration": j.get("registration"),
            "status": j.get("status"),
            "lat": j.get("lat"),
            "lon": j.get("lon"),
            "alt_ft": j.get("alt_ft"),
            "speed_kt": j.get("speed_kt"),
        }
        for j in (aviation.get("corporate_jets_active") or [])[:12]
    ]

    chokepoints_compact = [
        {
            "name": cp.get("name"),
            "status": cp.get("status"),
            "share_note": cp.get("share_note"),
            "headlines": [h.get("title") for h in (cp.get("headlines") or [])[:3]],
        }
        for cp in (maritime.get("chokepoints") or [])
    ]

    benchmarks_compact = {
        sym: {
            "label": b.get("label"),
            "price": b.get("price"),
            "change_1d_pct": b.get("change_1d_pct"),
            "change_7d_pct": b.get("change_7d_pct"),
        }
        for sym, b in (maritime.get("benchmarks") or {}).items()
    }

    return {
        "military_total_global": aviation.get("military_total_global", 0),
        "military_delta_7d_pct": deltas.get("military_delta_7d_pct"),
        "is_baseline_history": deltas.get("is_baseline", True),
        "hotspots": hotspots_compact,
        "cargo_total_active": aviation.get("cargo_total_active", 0),
        "cargo_delta_7d_pct": deltas.get("cargo_delta_7d_pct"),
        "cargo_fleets": cargo_compact,
        "corporate_jets_active_count": len(jets_compact),
        "corporate_jets_active": jets_compact,
        "ladd_private_jets_global": aviation.get("ladd_private_jets_global", 0),
        "ais_live": maritime.get("ais_live", {}),
        "chokepoints": chokepoints_compact,
        "benchmarks": benchmarks_compact,
    }


async def _run_geopolitics_agent(summary: dict[str, Any]) -> dict[str, Any]:
    """Agent 1: Geopolitics & Defense Specialist (Gold + US Defense)."""
    focused = {
        "military_total_global": summary["military_total_global"],
        "military_delta_7d_pct": summary["military_delta_7d_pct"],
        "is_baseline_history": summary["is_baseline_history"],
        "hotspots": summary["hotspots"],
        "gold_and_defense_benchmarks": {
            k: summary["benchmarks"].get(k)
            for k in ("GC=F", "ITA", "BZ=F")
            if k in summary["benchmarks"]
        },
        "chokepoint_security_headlines": [
            {"corridor": cp["name"], "status": cp["status"], "headlines": cp["headlines"][:2]}
            for cp in summary["chokepoints"]
        ],
    }

    prompt = f"""You are the Geopolitics & Defense Intelligence Specialist Agent.
Review the live ADS-B military sortie telemetry across the 4 global hotspots and market benchmarks below:

{json.dumps(focused, ensure_ascii=False, indent=2)}

Evaluate:
1. How military air activity and regional tensions impact the geopolitical risk premium.
2. Directional outlook and thesis for Gold (GC=F / XAU).
3. Impact on US aerospace & defense equities (e.g. LMT, RTX, NOC, GD, ITA).

Return strictly this JSON structure in English:
{{
  "agent_title": "Geopolitics & Defense Agent",
  "risk_level": "HIGH" | "MEDIUM" | "LOW",
  "gold_outlook": "BULLISH" | "BEARISH" | "NEUTRAL",
  "defense_outlook": "BULLISH" | "BEARISH" | "NEUTRAL",
  "summary": "2-3 sentence institutional geopolitics & defense brief in English",
  "key_observations": ["Observation 1", "Observation 2", "Observation 3"],
  "top_tickers": ["LMT", "RTX", "NOC"]
}}"""

    try:
        res = await generate_json(
            prompt,
            system="You are a senior Wall Street Geopolitical Risk & Defense Analyst. Return strictly valid JSON in English.",
        )
        if isinstance(res, dict) and not res.get("error"):
            return res
    except Exception as e:
        print(f"[logistics.agents] Geopolitics agent error: {e}")

    return {
        "agent_title": "Geopolitics & Defense Agent",
        "risk_level": "MEDIUM",
        "gold_outlook": "NEUTRAL",
        "defense_outlook": "NEUTRAL",
        "summary": (
            f"Detected {summary['military_total_global']} active military flights across the global ADS-B feed. "
            "Hotspot sortie tempo is being monitored for gold and defense risk premiums."
        ),
        "key_observations": [
            f"Global military ADS-B traffic: {summary['military_total_global']} active aircraft.",
            "Regional security developments remain the primary catalyst for safe-haven flows.",
        ],
        "top_tickers": ["LMT", "RTX", "ITA"],
    }


async def _run_energy_maritime_agent(summary: dict[str, Any]) -> dict[str, Any]:
    """Agent 2: Energy & Maritime Corridors Specialist (Brent/WTI + US Energy & Tankers)."""
    focused = {
        "ais_live": summary["ais_live"],
        "chokepoints": summary["chokepoints"],
        "hormuz_and_red_sea_air": {
            k: summary["hotspots"].get(k)
            for k in ("middle_east_hormuz", "red_sea_suez")
            if k in summary["hotspots"]
        },
        "energy_and_shipping_benchmarks": {
            k: summary["benchmarks"].get(k)
            for k in ("BZ=F", "CL=F", "FRO", "BDRY")
            if k in summary["benchmarks"]
        },
    }

    prompt = f"""You are the Energy & Maritime Corridors Specialist Agent.
Review the critical global maritime chokepoints (Strait of Hormuz, Suez Canal/Red Sea, Panama Canal, Strait of Malacca), open AIS telemetry, and crude/freight benchmarks below:

{json.dumps(focused, ensure_ascii=False, indent=2)}

Evaluate:
1. How maritime congestion, rerouting, or security threats impact global crude & LNG supply.
2. Directional outlook for Brent & WTI Crude Oil.
3. Impact on US-listed energy & shipping equities (e.g. XOM, CVX, FRO, ZIM, SLB, BDRY).

Return strictly this JSON structure in English:
{{
  "agent_title": "Energy & Maritime Agent",
  "chokepoint_stress": "HIGH" | "MEDIUM" | "LOW",
  "oil_outlook": "BULLISH" | "BEARISH" | "NEUTRAL",
  "shipping_outlook": "BULLISH" | "BEARISH" | "NEUTRAL",
  "summary": "2-3 sentence institutional energy & maritime corridor brief in English",
  "key_observations": ["Observation 1", "Observation 2", "Observation 3"],
  "top_tickers": ["XOM", "CVX", "FRO"]
}}"""

    try:
        res = await generate_json(
            prompt,
            system="You are a senior Wall Street Energy Commodities & Maritime Shipping Analyst. Return strictly valid JSON in English.",
        )
        if isinstance(res, dict) and not res.get("error"):
            return res
    except Exception as e:
        print(f"[logistics.agents] Energy & maritime agent error: {e}")

    return {
        "agent_title": "Energy & Maritime Agent",
        "chokepoint_stress": "MEDIUM",
        "oil_outlook": "NEUTRAL",
        "shipping_outlook": "NEUTRAL",
        "summary": "Critical global maritime chokepoints and crude/freight benchmarks indicate balanced energy corridor risk.",
        "key_observations": [
            f"Open AIS vessel sample: {summary.get('ais_live', {}).get('vessels_total', 0)} active ships.",
            "Strait of Hormuz and Red Sea transit headlines remain key drivers for crude and tanker rates.",
        ],
        "top_tickers": ["XOM", "CVX", "FRO"],
    }


async def _run_trade_jets_agent(summary: dict[str, Any]) -> dict[str, Any]:
    """Agent 3: Global Trade & Corporate Jet Intelligence Specialist."""
    focused = {
        "cargo_total_active": summary["cargo_total_active"],
        "cargo_delta_7d_pct": summary["cargo_delta_7d_pct"],
        "cargo_fleets": summary["cargo_fleets"],
        "corporate_jets_active_count": summary["corporate_jets_active_count"],
        "corporate_jets_active": summary["corporate_jets_active"],
        "ladd_private_jets_global": summary["ladd_private_jets_global"],
        "cargo_benchmarks": {
            k: summary["benchmarks"].get(k)
            for k in ("FDX", "UPS", "BDRY")
            if k in summary["benchmarks"]
        },
    }

    prompt = f"""You are the Global Trade & Corporate Jet Intelligence Specialist Agent.
Review the active air cargo freighter fleets (FedEx, UPS, Atlas Air, Cargolux, DHL, Kalitta) and live corporate/billionaire jet telemetry below:

{json.dumps(focused, ensure_ascii=False, indent=2)}

Evaluate:
1. Global trade and supply-chain momentum based on freighter volume and FDX/UPS/BDRY price action.
2. Any detected corporate/VIP jet movements and their potential business/stock significance (if zero curated jets are currently airborne, comment on global LADD private jet volume and never fabricate flights).

Return strictly this JSON structure in English:
{{
  "agent_title": "Global Trade & Corporate Jets Agent",
  "trade_momentum": "BULLISH" | "BEARISH" | "NEUTRAL",
  "summary": "2-3 sentence institutional trade & air cargo summary in English",
  "key_observations": ["Observation 1", "Observation 2", "Observation 3"],
  "jet_signals": [
    {{
      "owner": "Executive / Company",
      "ticker": "TICKER",
      "signal": "Potential business or market interpretation in English"
    }}
  ],
  "top_tickers": ["FDX", "UPS", "AMZN"]
}}"""

    try:
        res = await generate_json(
            prompt,
            system="You are a senior Wall Street Supply Chain & Alternative Data Analyst. Never fabricate jet flights not present in the data. Return valid JSON in English.",
        )
        if isinstance(res, dict) and not res.get("error"):
            return res
    except Exception as e:
        print(f"[logistics.agents] Trade & jets agent error: {e}")

    return {
        "agent_title": "Global Trade & Corporate Jets Agent",
        "trade_momentum": "NEUTRAL",
        "summary": (
            f"Tracked {summary['cargo_total_active']} active air freighters across major cargo hubs and "
            f"{summary['corporate_jets_active_count']} curated corporate jets on live ADS-B."
        ),
        "key_observations": [
            f"Active global air cargo fleet sample: {summary['cargo_total_active']} flights.",
            f"Global LADD private executive aviation volume: {summary['ladd_private_jets_global']} aircraft.",
        ],
        "jet_signals": [],
        "top_tickers": ["FDX", "UPS", "AMZN"],
    }


async def _run_macro_synthesizer(
    summary: dict[str, Any],
    geo_report: dict[str, Any],
    energy_report: dict[str, Any],
    trade_report: dict[str, Any],
) -> dict[str, Any]:
    """Agent 4: Macro Chief Strategist synthesizing all 3 specialist reports (US/Wall Street only)."""
    synth_input = {
        "benchmarks": summary["benchmarks"],
        "military_total_global": summary["military_total_global"],
        "cargo_total_active": summary["cargo_total_active"],
        "corporate_jets_active": summary["corporate_jets_active"],
        "agent_1_geopolitics": geo_report,
        "agent_2_energy_maritime": energy_report,
        "agent_3_trade_jets": trade_report,
    }

    prompt = f"""You are the Chief Macro Strategist at a Wall Street alternative-data hedge fund.
Synthesize the 3 specialist intelligence reports below into an actionable institutional brief:

{json.dumps(synth_input, ensure_ascii=False, indent=2)}

REQUIREMENTS:
- In `macro_signals`, provide `gold`, `oil`, `global_trade`, and `geopolitical_risk`, each with `direction` ("BULLISH" | "BEARISH" | "NEUTRAL"), `confidence` (integer 1-100), and a concise 1-2 sentence English `summary`.
- In `affected_stocks`, list 6-10 US-listed Wall Street equities (NYSE/NASDAQ tickers ONLY, e.g. LMT, RTX, XOM, CVX, FRO, FDX, UPS, NVDA, TSM, AAPL, AMZN, WMT, ZIM) with `impact` ("POSITIVE" | "NEGATIVE" | "WATCH") and a concrete English `reason`.
- `executive_brief` must be a crisp 1-paragraph institutional summary grounded strictly in the telemetry above.
- `corporate_jet_alerts`: include ONLY corporate jets actually present in `corporate_jets_active`; return `[]` if none are active (never invent flights).

Return strictly this JSON schema:
{{
  "macro_signals": {{
    "gold": {{ "direction": "BULLISH", "confidence": 74, "summary": "Concise thesis" }},
    "oil": {{ "direction": "BULLISH", "confidence": 72, "summary": "Concise thesis" }},
    "global_trade": {{ "direction": "NEUTRAL", "confidence": 65, "summary": "Concise thesis" }},
    "geopolitical_risk": {{ "direction": "BULLISH", "confidence": 78, "summary": "Concise thesis" }}
  }},
  "affected_stocks": [
    {{
      "ticker": "LMT",
      "company": "Lockheed Martin",
      "sector": "Defense",
      "impact": "POSITIVE",
      "reason": "Concrete telemetry-backed rationale"
    }}
  ],
  "executive_brief": "1-paragraph Wall Street executive macro brief in English",
  "corporate_jet_alerts": [
    {{
      "owner": "Owner / Company",
      "ticker": "TICKER",
      "registration": "Tail Number",
      "status": "AIRBORNE",
      "interpretation": "Potential business or market signal"
    }}
  ]
}}"""

    try:
        res = await generate_json(
            prompt,
            system="You are a Wall Street Chief Macro Strategist. Never fabricate data or jet flights. Return strictly valid JSON in English.",
        )
        if isinstance(res, dict) and "macro_signals" in res:
            return res
    except Exception as e:
        print(f"[logistics.agents] Synthesizer error: {e}")

    return {
        "macro_signals": {
            "gold": {
                "direction": geo_report.get("gold_outlook", "NEUTRAL"),
                "confidence": 60,
                "summary": geo_report.get("summary", "Monitoring geopolitical flight telemetry."),
            },
            "oil": {
                "direction": energy_report.get("oil_outlook", "NEUTRAL"),
                "confidence": 60,
                "summary": energy_report.get("summary", "Monitoring maritime chokepoints and crude benchmarks."),
            },
            "global_trade": {
                "direction": trade_report.get("trade_momentum", "NEUTRAL"),
                "confidence": 58,
                "summary": trade_report.get("summary", "Air cargo and freight indicators remain balanced."),
            },
            "geopolitical_risk": {
                "direction": "BULLISH" if geo_report.get("risk_level") == "HIGH" else "NEUTRAL",
                "confidence": 62,
                "summary": f"Recorded {summary['military_total_global']} active global military ADS-B flights.",
            },
        },
        "affected_stocks": [
            {"ticker": "LMT", "company": "Lockheed Martin", "sector": "Defense", "impact": "WATCH", "reason": "Direct exposure to global defense spending and military sortie tempo."},
            {"ticker": "RTX", "company": "RTX Corp.", "sector": "Defense", "impact": "WATCH", "reason": "Missile defense and radar demand tied to regional geopolitical risk."},
            {"ticker": "XOM", "company": "Exxon Mobil", "sector": "Energy", "impact": "WATCH", "reason": "Sensitive to Strait of Hormuz supply risk premiums and Brent crude."},
            {"ticker": "CVX", "company": "Chevron", "sector": "Energy", "impact": "WATCH", "reason": "Global upstream oil & LNG pricing exposure."},
            {"ticker": "FRO", "company": "Frontline", "sector": "Shipping", "impact": "WATCH", "reason": "VLCC tanker day-rates respond directly to maritime rerouting."},
            {"ticker": "FDX", "company": "FedEx", "sector": "Logistics", "impact": "WATCH", "reason": "Leading barometer for global air freight volume and trade health."},
            {"ticker": "UPS", "company": "UPS", "sector": "Logistics", "impact": "WATCH", "reason": "Global parcel and air cargo demand indicator."},
        ],
        "executive_brief": (
            f"Live alternative data captured {summary['military_total_global']} active military flights, "
            f"{summary['cargo_total_active']} air freighters across major hubs, and "
            f"{summary['corporate_jets_active_count']} tracked corporate jets. Combined with maritime chokepoint "
            "news flow and live commodity benchmarks, defense, energy, and tanker shipping remain the primary "
            "sectors to monitor."
        ),
        "corporate_jet_alerts": [
            {
                "owner": j["owner"],
                "ticker": j["ticker"],
                "registration": j["registration"],
                "status": j["status"],
                "interpretation": f"Aircraft registered to {j['company']} ({j['ticker']}) detected active on live ADS-B.",
            }
            for j in (summary.get("corporate_jets_active") or [])[:6]
        ],
    }


async def run_logistics_ai_pipeline(
    aviation: dict[str, Any],
    maritime: dict[str, Any],
    deltas: dict[str, Any],
    on_phase: Any = None,
) -> dict[str, Any]:
    """Execute 3 parallel specialist agents + Macro Chief Strategist."""
    summary = build_compact_telemetry_summary(aviation, maritime, deltas)

    geo_res, energy_res, trade_res = await asyncio.gather(
        _run_geopolitics_agent(summary),
        _run_energy_maritime_agent(summary),
        _run_trade_jets_agent(summary),
    )

    if on_phase:
        await on_phase("Synthesizing global macro strategy...")

    final_report = await _run_macro_synthesizer(summary, geo_res, energy_res, trade_res)

    return {
        **final_report,
        "specialist_reports": {
            "geopolitics": geo_res,
            "energy_maritime": energy_res,
            "trade_jets": trade_res,
        },
        "meta": {
            "provider": get_active_provider(),
            "model": get_active_model(),
        },
    }
