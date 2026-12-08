"""
Analysis pipeline – US Equity (SEC EDGAR + Finviz) parallel 5-branch analysis with SSE streaming
and 45-minute RAM caching.
Step 0 (Root) & Step 1 (Management) emit immediately, then Steps 2–5 (Competitors, Subsidiaries,
Revenue, Costs) execute IN PARALLEL via asyncio.as_completed and stream live as each completes.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure backend directory is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import asyncio
import json
import re
import time
import traceback
from typing import Any, AsyncGenerator

from llm_client import generate_json
from market_data import get_full_market_data, get_wikipedia_subsidiaries
from sec_fetcher import get_10k_sections
from ticker_router import route_ticker, verify_cross_market_ticker
from web_search import search_competitors, search_subsidiaries

# 45-minute RAM cache for completed Knowledge Graph branch payloads (0 extra tokens on revisit)
_GRAPH_CACHE: dict[str, tuple[float, list[tuple[int, str, dict[str, Any]]]]] = {}
_GRAPH_CACHE_TTL = 2700.0  # 45 minutes


def _parse_number_from_text(s: str) -> float | None:
    """Parse numeric dollar amounts from LLM or table text strings."""
    if not s:
        return None
    cleaned = re.sub(r"[\$,]", "", str(s)).strip().lower()
    mult = 1.0
    if cleaned.endswith("t") or "trillion" in cleaned:
        mult = 1e12
        cleaned = re.sub(r"[^\d\.]", "", cleaned)
    elif cleaned.endswith("b") or "billion" in cleaned:
        mult = 1e9
        cleaned = re.sub(r"[^\d\.]", "", cleaned)
    elif cleaned.endswith("m") or "million" in cleaned:
        mult = 1e6
        cleaned = re.sub(r"[^\d\.]", "", cleaned)
    elif cleaned.endswith("k") or "thousand" in cleaned:
        mult = 1e3
        cleaned = re.sub(r"[^\d\.]", "", cleaned)
    else:
        cleaned = re.sub(r"[^\d\.]", "", cleaned)
    try:
        return float(cleaned) * mult if cleaned else None
    except Exception:
        return None


def _format_number(value, is_currency: bool = True, is_percent: bool = False) -> str:
    """Format large numbers for US display."""
    if value is None:
        return "N/A"
    if is_percent:
        val = value * 100.0 if abs(value) <= 1.0 else value
        return f"{val:.2f}%"
    if is_currency and isinstance(value, (int, float)):
        if abs(value) >= 1e12:
            return f"${value / 1e12:.2f}T"
        elif abs(value) >= 1e9:
            return f"${value / 1e9:.2f}B"
        elif abs(value) >= 1e6:
            return f"${value / 1e6:.2f}M"
        else:
            return f"${value:,.0f}"
    return str(value)


def _flatten_items(raw_data) -> list[dict]:
    """Recursively flatten LLM responses to a clean list of dicts."""
    if isinstance(raw_data, list):
        items = []
        for el in raw_data:
            if isinstance(el, dict):
                nested = next((v for v in el.values() if isinstance(v, list)), None)
                if nested:
                    items.extend(_flatten_items(nested))
                else:
                    items.append(el)
        return items
    elif isinstance(raw_data, dict):
        nested = next((v for v in raw_data.values() if isinstance(v, list)), None)
        if nested:
            return _flatten_items(nested)
        return [raw_data]
    return []


def _sse_event(step: int, branch: str, status: str, data: dict) -> str:
    """Format data as an SSE event string."""
    payload = {
        "step": step,
        "branch": branch,
        "status": status,
        "data": data,
    }
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


# ══════════════════════════════════════════════════════════════
# MAIN DISPATCHER: US EQUITY PIPELINE
# ══════════════════════════════════════════════════════════════

async def analyze_ticker(ticker_symbol: str, force_refresh: bool = False) -> AsyncGenerator[str, None]:
    """Main analysis entrypoint for US Wall Street equities."""
    route_info = route_ticker(ticker_symbol)
    target_ticker = route_info.get("ticker", ticker_symbol)
    async for event in analyze_us_ticker(target_ticker, force_refresh=force_refresh):
        yield event


async def analyze_us_ticker(ticker_symbol: str, force_refresh: bool = False) -> AsyncGenerator[str, None]:
    """
    Complete 6-step fundamental analysis pipeline for US stocks (SEC EDGAR + Finviz).
    Runs branches 2–5 in parallel and caches successful results in RAM for 45 minutes.
    """
    clean_ticker = ticker_symbol.upper().strip()

    # Instant 0-token replay from RAM cache if fresh
    if not force_refresh and clean_ticker in _GRAPH_CACHE:
        ts, cached_events = _GRAPH_CACHE[clean_ticker]
        if (time.time() - ts) < _GRAPH_CACHE_TTL and cached_events:
            for step_idx, branch_name, branch_data in cached_events:
                yield _sse_event(step_idx, branch_name, "done", branch_data)
                await asyncio.sleep(0.02)
            yield _sse_event(-1, "complete", "done", {"message": "Loaded from cache (0 tokens).", "cached": True})
            return

    cache_recorder: list[tuple[int, str, dict[str, Any]]] = []
    any_llm_offline = False

    # ─────────────────────────────────────────────
    # STEP 0: Root Node – US Company Core Metrics
    # ─────────────────────────────────────────────
    yield _sse_event(0, "root", "loading", {"message": "Loading official SEC filings and live market data..."})

    try:
        market_task = asyncio.create_task(asyncio.to_thread(get_full_market_data, clean_ticker, force_refresh))
        sec_task = asyncio.create_task(asyncio.to_thread(get_10k_sections, clean_ticker, force_refresh))

        core_metrics, officers = await market_task
        sec_data = await sec_task

        if not core_metrics or not core_metrics.get("current_price"):
            yield _sse_event(0, "root", "error", {"message": f"No market data found for '{clean_ticker}'."})
            return

        company_name = core_metrics.get("company_name", clean_ticker)
        sector = core_metrics.get("sector", "N/A")
        industry = core_metrics.get("industry", "N/A")

        sec_filing_url = sec_data.get("filing_url", "")
        sec_browse_url = sec_data.get("browse_url", "")
        item1_text = sec_data.get("item1", "")
        item1a_text = sec_data.get("item1a", "")
        item7_text = sec_data.get("item7", "")
        filing_date = sec_data.get("filing_date", "N/A")

        primary_source_url = sec_filing_url or sec_browse_url or f"https://finance.yahoo.com/quote/{clean_ticker}"

        root_data = {
            "ticker": clean_ticker,
            "company_name": company_name,
            "sector": sector,
            "industry": industry,
            "current_price": core_metrics.get("current_price", 0),
            "currency": core_metrics.get("currency", "USD"),
            "currency_symbol": "$",
            "is_bist": False,
            "market_cap": core_metrics.get("market_cap"),
            "market_cap_fmt": _format_number(core_metrics.get("market_cap")),
            "trailing_pe": core_metrics.get("trailing_pe"),
            "forward_pe": core_metrics.get("forward_pe"),
            "price_to_book": core_metrics.get("price_to_book"),
            "ev_to_ebitda": core_metrics.get("ev_to_ebitda"),
            "roe": core_metrics.get("roe"),
            "roe_fmt": _format_number(core_metrics.get("roe"), is_currency=False, is_percent=True),
            "total_debt": core_metrics.get("total_debt"),
            "total_debt_fmt": _format_number(core_metrics.get("total_debt")),
            "free_cash_flow": core_metrics.get("free_cash_flow"),
            "free_cash_flow_fmt": _format_number(core_metrics.get("free_cash_flow")),
            "gross_margins": core_metrics.get("gross_margins"),
            "gross_margins_fmt": _format_number(core_metrics.get("gross_margins"), is_currency=False, is_percent=True),
            "profit_margins": core_metrics.get("profit_margins"),
            "profit_margins_fmt": _format_number(core_metrics.get("profit_margins"), is_currency=False, is_percent=True),
            "ebitda": core_metrics.get("ebitda"),
            "ebitda_fmt": _format_number(core_metrics.get("ebitda")),
            "revenue": core_metrics.get("revenue"),
            "revenue_fmt": _format_number(core_metrics.get("revenue")),
            "filing_date": filing_date,
            "source_url": primary_source_url,
            "source_name": f"SEC EDGAR 10-K ({filing_date}) & Live Market Data",
            "sources": [
                {"title": f"SEC EDGAR 10-K Official Filing ({filing_date})", "url": sec_filing_url or sec_browse_url},
                {"title": f"Yahoo Finance Live Quote ({clean_ticker})", "url": f"https://finance.yahoo.com/quote/{clean_ticker}"},
                {"title": f"SEC EDGAR Company Filings (CIK: {sec_data.get('cik', 'N/A')})", "url": sec_browse_url},
            ],
        }
        cache_recorder.append((0, "root", root_data))
        yield _sse_event(0, "root", "done", root_data)

    except Exception as e:
        yield _sse_event(0, "root", "error", {"message": str(e), "traceback": traceback.format_exc()})
        return

    # ─────────────────────────────────────────────
    # STEP 1: Management / Key Executives
    # ─────────────────────────────────────────────
    yield _sse_event(1, "management", "loading", {"message": "Verifying board directors, executives, and founders..."})

    try:
        for o in officers:
            if not o.get("source_url"):
                o["source_url"] = sec_filing_url or f"https://en.wikipedia.org/wiki/{o.get('name', '').replace(' ', '_')}"
                o["source_name"] = "Wikipedia / SEC EDGAR"
            if not o.get("sources"):
                o["sources"] = [
                    {"title": f"Executive Profile ({o.get('name')})", "url": o.get("source_url")},
                    {"title": f"SEC EDGAR 10-K ({filing_date})", "url": sec_filing_url or sec_browse_url},
                ]

        mgmt_payload = {"officers": officers}
        cache_recorder.append((1, "management", mgmt_payload))
        yield _sse_event(1, "management", "done", mgmt_payload)
    except Exception as e:
        yield _sse_event(1, "management", "error", {"message": str(e)})

    # Prepare shared MD&A context once for Revenue & Costs branches
    quarter_data = sec_data.get("quarter", {})
    has_newer_quarter = quarter_data.get("is_newer", False)
    if has_newer_quarter and quarter_data.get("quarter_mda"):
        mda_text = (
            f"LATEST QUARTERLY FILING (10-Q: {quarter_data.get('quarter_date')}):\n"
            f"{quarter_data.get('quarter_mda')[:3600]}\n\n"
            f"ANNUAL 10-K MD&A:\n{item7_text[:2200]}"
        )
        rev_source_url = quarter_data.get("quarter_url") or sec_filing_url
        rev_source_name = f"SEC EDGAR 10-Q ({quarter_data.get('quarter_date')}) & 10-K MD&A"
    else:
        mda_text = item7_text[:4800] if item7_text else "No MD&A data available."
        rev_source_url = sec_filing_url or sec_browse_url
        rev_source_name = f"SEC EDGAR 10-K (Item 7 MD&A {filing_date})"

    # ─────────────────────────────────────────────
    # STEPS 2–5: RUN ALL 4 AI BRANCHES IN PARALLEL!
    # ─────────────────────────────────────────────
    yield _sse_event(2, "competitors", "loading", {"message": "Analyzing SEC 10-K (Item 1) & market peers..."})
    yield _sse_event(3, "subsidiaries", "loading", {"message": "Scanning SEC 10-K Exhibit 21 & strategic holdings..."})
    yield _sse_event(4, "revenue", "loading", {"message": "Analyzing SEC MD&A & quarterly revenue segments..."})
    yield _sse_event(5, "costs", "loading", {"message": "Analyzing costs, R&D, CapEx & Risk Factors..."})

    async def _branch_competitors() -> tuple[int, str, str, dict[str, Any], bool]:
        try:
            web_results = await asyncio.to_thread(search_competitors, company_name, sector)
            web_context = "\n".join(
                [f"- {r.get('title', '')} (URL: {r.get('href', '')}): {r.get('body', '')}" for r in web_results[:6]]
            )
            known_peers = core_metrics.get("peers", [])
            peers_str = ", ".join(known_peers) if known_peers else "Not listed"

            competitor_prompt = f"""Company: {company_name} ({clean_ticker})
Sector: {sector} / {industry}
Official Market & Sector Peers: {peers_str}

SEC 10-K Business & Competition Section (Item 1):
{item1_text[:3200] if item1_text else 'No SEC text available.'}

Web & Market Search Results (Competitors):
{web_context if web_context else 'No web results available.'}

Based on the filings and sector peers above, identify the 5-7 most important direct competitors of {company_name}.
Return strictly a JSON array in English:
[
  {{
    "name": "Competitor Company Name",
    "ticker": "TICKER (if public, e.g. MSFT, AMZN, AAPL; otherwise null)",
    "competition_front": "Primary area of competition in English (e.g. Cloud Infrastructure & Generative AI)",
    "threat_level": "High / Medium / Low",
    "description": "Concise competitive analysis, market share dynamics, and strategic pressure (English, 2-3 sentences)",
    "evidence_quote": "1-2 sentence direct evidence quote from SEC 10-K or market coverage"
  }}
]

List only real companies. Return valid JSON array."""

            competitor_system = (
                "You are a senior Wall Street corporate strategy and competitive analysis specialist. "
                "Synthesize the SEC 10-K and market data into real global competitors. Return strictly a JSON array in English."
            )

            offline = False
            try:
                raw_comp = await generate_json(competitor_prompt, system=competitor_system)
                competitors_result = _flatten_items(raw_comp)
                if not competitors_result:
                    competitors_result = [raw_comp] if isinstance(raw_comp, dict) else []
            except Exception as llm_err:
                offline = True
                competitors_result = [{
                    "name": "AI Provider Offline",
                    "ticker": None,
                    "competition_front": f"Configure your API key in the top-right model selector. SEC 10-K Filing: {filing_date}",
                    "threat_level": "Medium",
                    "description": str(llm_err),
                    "evidence_quote": "LLM provider unavailable or API key missing.",
                }]

            for c in competitors_result:
                comp_name = c.get("name", "")
                comp_ticker = c.get("ticker")
                reg = verify_cross_market_ticker(comp_ticker or "", comp_name)
                c["is_public"] = reg["is_public"]
                c["market"] = reg["market"]
                if reg["is_public"]:
                    c["ticker"] = reg["ticker"]
                    c["source_url"] = f"https://finance.yahoo.com/quote/{reg['ticker']}"
                    c["source_name"] = f"SEC Listed Equity: {reg['company_name']} ({reg['ticker']})"
                else:
                    c["ticker"] = None
                    c["source_url"] = sec_filing_url or f"https://en.wikipedia.org/wiki/{comp_name.replace(' ', '_')}"
                    c["source_name"] = f"SEC 10-K Item 1 / Market Research: {comp_name}"

                if not c.get("evidence_quote"):
                    c["evidence_quote"] = f"{comp_name} competes directly with {company_name} in {c.get('competition_front', sector)}."

                c["sources"] = [
                    {"title": "SEC EDGAR 10-K (Item 1 — Competition)", "url": sec_filing_url or sec_browse_url},
                    {"title": f"Company Profile ({comp_name})", "url": c["source_url"]},
                ]

            return (
                2,
                "competitors",
                "done",
                {
                    "competitors": competitors_result,
                    "filing_date": filing_date,
                    "source_url": sec_filing_url or sec_browse_url,
                    "source_name": "SEC EDGAR 10-K (Item 1) & Market Data",
                },
                offline,
            )
        except Exception as e:
            return (2, "competitors", "error", {"message": str(e), "traceback": traceback.format_exc()}, True)

    async def _branch_subsidiaries() -> tuple[int, str, str, dict[str, Any], bool]:
        try:
            wiki_subs, sub_web_results = await asyncio.gather(
                asyncio.to_thread(get_wikipedia_subsidiaries, company_name, clean_ticker),
                asyncio.to_thread(search_subsidiaries, company_name),
            )
            wiki_context = "\n".join([f"- {s['name']}: {s['relationship']} ({s.get('equity_share', '')})" for s in wiki_subs])
            sub_web_context = "\n".join(
                [f"- {r.get('title', '')} (URL: {r.get('href', '')}): {r.get('body', '')}" for r in sub_web_results[:6]]
            )

            exhibit21_filtered = sec_data.get("exhibit21_filtered") or sec_data.get("exhibit21", "")
            strategic_investments = sec_data.get("strategic_investments", "")

            subsidiaries_prompt = f"""Company: {company_name} ({clean_ticker})

SEC 10-K Exhibit 21 (Filtered Operating Subsidiaries):
{exhibit21_filtered[:3000] if exhibit21_filtered else 'Exhibit 21 text unavailable.'}

SEC 10-K/10-Q Strategic & Minority Investments:
{strategic_investments[:1800] if strategic_investments else 'No strategic investment footnotes found.'}

Wikipedia & Official Sources:
{wiki_context if wiki_context else 'No infobox data found.'}

Web Search Results (Subsidiaries & Investments):
{sub_web_context if sub_web_context else 'No web results available.'}

Identify the 5-9 most important operating subsidiaries, flagship acquired brands, strategic investments, and holdings of {company_name} (exclude generic legal/tax shell entities).
Return strictly a JSON array in English:
[
  {{
    "name": "Subsidiary / Investment Name",
    "relationship": "Wholly Owned Subsidiary / Strategic Investment / Joint Venture / Venture Arm",
    "is_public": true or false,
    "ticker": "TICKER if public, else null",
    "equity_share": "Ownership share (e.g. 100%, 14%, or Undisclosed)",
    "description": "Core business activity and strategic significance to parent company (English, 2-3 sentences)",
    "significance": "High / Medium / Low",
    "evidence_quote": "1-2 sentence direct evidence quote from Exhibit 21 or official filings"
  }}
]

List only real entities. Return valid JSON array."""

            subsidiaries_system = (
                "You are a corporate structure analyst. Synthesize SEC Exhibit 21 and verified web records into key operating subsidiaries and strategic holdings. "
                "Return strictly a JSON array in English."
            )

            offline = False
            try:
                raw_sub = await generate_json(subsidiaries_prompt, system=subsidiaries_system)
                subsidiaries_result = _flatten_items(raw_sub)
                if not subsidiaries_result:
                    subsidiaries_result = [raw_sub] if isinstance(raw_sub, dict) else []
            except Exception as llm_err:
                offline = True
                subsidiaries_result = wiki_subs if wiki_subs else [{
                    "name": "AI Provider Offline",
                    "relationship": "Analysis Pending",
                    "is_public": False,
                    "ticker": None,
                    "equity_share": "N/A",
                    "description": f"Configure your API key in the top-right model selector: {str(llm_err)}",
                    "significance": "Medium",
                    "evidence_quote": "LLM provider unavailable or API key missing.",
                }]

            existing_names = {s.get("name", "").lower() for s in subsidiaries_result}
            for ws in wiki_subs:
                if ws.get("name", "").lower() not in existing_names:
                    existing_names.add(ws.get("name", "").lower())
                    subsidiaries_result.append(ws)

            for s in subsidiaries_result:
                s_name = s.get("name", "")
                s_ticker = s.get("ticker")
                reg = verify_cross_market_ticker(s_ticker or "", s_name)
                s["is_public"] = reg["is_public"]
                s["market"] = reg["market"]
                if reg["is_public"]:
                    s["ticker"] = reg["ticker"]
                    s["source_url"] = f"https://finance.yahoo.com/quote/{reg['ticker']}"
                    s["source_name"] = f"Public US Subsidiary ({reg['ticker']})"
                else:
                    s["ticker"] = None
                    s["source_url"] = sec_filing_url or f"https://en.wikipedia.org/wiki/{s_name.replace(' ', '_')}"
                    s["source_name"] = f"SEC 10-K Exhibit 21 & Wikipedia ({s_name})"

                if not s.get("evidence_quote"):
                    s["evidence_quote"] = f"{s_name} is a {s.get('relationship', 'subsidiary')} of {company_name}."

                s["sources"] = [
                    {"title": "SEC EDGAR 10-K (Exhibit 21 — Subsidiaries)", "url": sec_filing_url or sec_browse_url},
                    {"title": f"Subsidiary Profile ({s_name})", "url": s["source_url"]},
                ]

            return (
                3,
                "subsidiaries",
                "done",
                {
                    "subsidiaries": subsidiaries_result[:10],
                    "source_url": sec_filing_url or sec_browse_url,
                    "source_name": "SEC 10-K Exhibit 21 & Wikipedia",
                },
                offline,
            )
        except Exception as e:
            return (3, "subsidiaries", "error", {"message": str(e), "traceback": traceback.format_exc()}, True)

    async def _branch_revenue() -> tuple[int, str, str, dict[str, Any], bool]:
        try:
            revenue_prompt = f"""Company: {company_name} ({clean_ticker})
Sector: {sector}
Total Revenue: {root_data.get('revenue_fmt', 'N/A')}
Gross Margin: {root_data.get('gross_margins_fmt', 'N/A')}
Net Margin: {root_data.get('profit_margins_fmt', 'N/A')}
EBITDA: {root_data.get('ebitda_fmt', 'N/A')}

SEC 10-K/10-Q MD&A & Segment Tables (Item 7 / Item 2):
{mda_text}

Analyze the primary revenue segments of {company_name} based on the official filings above.
Identify 3-5 core revenue segments. Return strictly a JSON array in English:
[
  {{
    "segment_name": "Revenue Segment Name (English)",
    "description": "Products/services offered and strategic role in total revenue (English, 2-3 sentences)",
    "segment_amount": "Approximate dollar revenue (e.g. $82,410M or $10.5B)",
    "revenue_share": "Share of total revenue (e.g. 58%)",
    "growth_trend": "Growing / Stable / Declining",
    "margin_quality": "High Margin / Medium Margin / Low Margin",
    "evidence_quote": "Direct 1-2 sentence evidence quote from Item 7 MD&A or quarterly filing"
  }}
]

Use only factual data supported by SEC filings. Return valid JSON array."""

            revenue_system = (
                "You are a senior Wall Street equity research analyst specializing in revenue segmentation and margin structure. "
                "Return strictly a JSON array in English."
            )

            offline = False
            try:
                raw_rev = await generate_json(revenue_prompt, system=revenue_system)
                revenue_result = _flatten_items(raw_rev)
                if not revenue_result:
                    revenue_result = [raw_rev] if isinstance(raw_rev, dict) else []
            except Exception:
                offline = True
                revenue_result = [{
                    "segment_name": "Core Revenue Segments",
                    "description": f"Total Revenue: {root_data.get('revenue_fmt', 'N/A')}. Configure your API key in the top-right model selector for AI breakdown.",
                    "revenue_share": "100%",
                    "growth_trend": "Stable",
                    "margin_quality": "High Margin",
                    "evidence_quote": f"Official SEC GAAP Revenue: {root_data.get('revenue_fmt', 'N/A')}.",
                }]

            total_rev_num = core_metrics.get("revenue")
            for rev in revenue_result:
                rev["source_url"] = rev_source_url
                rev["source_name"] = rev_source_name
                rev["sources"] = [
                    {"title": "SEC MD&A Financial Segment Table", "url": rev_source_url},
                    {"title": "SEC EDGAR Company Financials (GAAP)", "url": sec_browse_url},
                ]

                amt_str = rev.get("segment_amount") or rev.get("description", "")
                parsed_amt = _parse_number_from_text(amt_str)
                if parsed_amt and total_rev_num and total_rev_num > 0:
                    calc_share = (parsed_amt / total_rev_num) * 100.0
                    if 0.5 <= calc_share <= 100.0:
                        rev["revenue_share"] = f"{calc_share:.1f}%"

                share_val = str(rev.get("revenue_share", "")).strip()
                if share_val and not share_val.endswith("%"):
                    rev["revenue_share"] = share_val.replace("%", "").strip() + "%"

                if not rev.get("evidence_quote"):
                    rev["evidence_quote"] = f"{rev.get('segment_name', '')} accounts for {rev.get('revenue_share', '')} of total revenue."

            return (
                4,
                "revenue",
                "done",
                {
                    "revenue_sources": revenue_result,
                    "source_url": rev_source_url,
                    "source_name": rev_source_name,
                },
                offline,
            )
        except Exception as e:
            return (4, "revenue", "error", {"message": str(e), "traceback": traceback.format_exc()}, True)

    async def _branch_costs() -> tuple[int, str, str, dict[str, Any], bool]:
        try:
            costs_prompt = f"""Company: {company_name} ({clean_ticker})
Sector: {sector}
Total Revenue: {root_data.get('revenue_fmt', 'N/A')}
Gross Margin: {root_data.get('gross_margins_fmt', 'N/A')}
Net Margin: {root_data.get('profit_margins_fmt', 'N/A')}
EBITDA: {root_data.get('ebitda_fmt', 'N/A')}
Total Debt: {root_data.get('total_debt_fmt', 'N/A')}
Free Cash Flow: {root_data.get('free_cash_flow_fmt', 'N/A')}

SEC 10-K/10-Q MD&A Section (Item 7 / Item 2 — CapEx & Operating Costs):
{mda_text[:3400]}

SEC 10-K Item 1A Risk Factors (Legal / Regulatory / Structural Cost Risks):
{item1a_text[:2000] if item1a_text else 'Unavailable.'}

Analyze the primary cost, CapEx, and loss drivers of {company_name}.
Identify 3-5 core cost items. Return strictly a JSON array in English:
[
  {{
    "cost_name": "Cost / Expense Driver Name (e.g. AI & Data Center CapEx, Traffic Acquisition Costs, R&D, Regulatory Fines)",
    "description": "What this expense covers and its cash flow / margin impact (English, 2-3 sentences)",
    "category": "Strategic Investment / R&D / CapEx" or "Operating Cost / Risk",
    "magnitude": "Very High / High / Medium / Low",
    "trend": "Rising / Stable / Falling",
    "strategic_assessment": "Is this a growth investment or margin pressure / structural risk? (English)",
    "evidence_quote": "1-2 sentence direct quote from Item 7 MD&A or Item 1A Risk Factors"
  }}
]

Use only factual data supported by SEC filings. Return valid JSON array."""

            costs_system = (
                "You are a capital allocation and cost structure analyst. Classify official R&D, CapEx, operating expenses, and regulatory cost risks. "
                "Return strictly a JSON array in English."
            )

            offline = False
            try:
                raw_costs = await generate_json(costs_prompt, system=costs_system)
                costs_result = _flatten_items(raw_costs)
                if not costs_result:
                    costs_result = [raw_costs] if isinstance(raw_costs, dict) else []
            except Exception:
                offline = True
                costs_result = [{
                    "cost_name": "Total Debt & Operating Obligations",
                    "description": f"Total Debt: {root_data.get('total_debt_fmt', 'N/A')}. Configure your API key in the top-right model selector for AI breakdown.",
                    "category": "Operating Cost / Risk",
                    "magnitude": "High",
                    "trend": "Stable",
                    "strategic_assessment": "Official balance sheet obligations and operating expenditures.",
                    "evidence_quote": f"Official total debt reported: {root_data.get('total_debt_fmt', 'N/A')}.",
                }]

            for cost in costs_result:
                cost["source_url"] = sec_filing_url or sec_browse_url
                cost["source_name"] = f"SEC EDGAR (Item 7 & 1A — Costs & CapEx {filing_date})"
                cost["sources"] = [
                    {"title": "SEC EDGAR (Item 7 MD&A & Expenses)", "url": sec_filing_url or sec_browse_url},
                    {"title": "SEC EDGAR Company Financials (GAAP)", "url": sec_browse_url},
                ]
                if not cost.get("evidence_quote"):
                    cost["evidence_quote"] = f"{cost.get('cost_name', '')} represents a {cost.get('magnitude', 'major')} component of the company's cost structure."

            return (
                5,
                "costs",
                "done",
                {
                    "cost_sources": costs_result,
                    "source_url": sec_filing_url or sec_browse_url,
                    "source_name": "SEC EDGAR 10-K (Item 7 Costs & CapEx)",
                },
                offline,
            )
        except Exception as e:
            return (5, "costs", "error", {"message": str(e), "traceback": traceback.format_exc()}, True)

    branch_tasks = [
        asyncio.create_task(_branch_competitors()),
        asyncio.create_task(_branch_subsidiaries()),
        asyncio.create_task(_branch_revenue()),
        asyncio.create_task(_branch_costs()),
    ]

    for finished in asyncio.as_completed(branch_tasks):
        step_idx, branch_name, status, payload, offline = await finished
        if offline or status == "error":
            any_llm_offline = True
        else:
            cache_recorder.append((step_idx, branch_name, payload))
        yield _sse_event(step_idx, branch_name, status, payload)

    # Save complete 6-branch snapshot to RAM cache only when all AI branches succeeded cleanly
    if not any_llm_offline and len(cache_recorder) == 6:
        cache_recorder.sort(key=lambda item: item[0])
        _GRAPH_CACHE[clean_ticker] = (time.time(), cache_recorder)

    yield _sse_event(-1, "complete", "done", {"message": "Analysis complete."})
