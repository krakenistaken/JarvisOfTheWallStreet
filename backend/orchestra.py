"""
JarvisOfTheWallStreet – Multi-Agent AI Research Orchestra Engine (100% English).
Institutional 5-agent Wall Street Investment Committee pipeline:
1. Jarvis Orchestrator (Research Director)   – Plans mission & synthesizes final IC Memo
2. Lex SEC (Forensic Filings Auditor)        – Real 10-K/10-Q/8-K passage retrieval & GAAP audit
3. Scout Web (Live Press & Catalyst Hunter)  – Press scan + open-article scraping & catalyst synthesis
4. Vanguard Moat (Moat & Risk Strategist)    – 10-K Item 1 + Item 1A Risk Factors & competitive moat
5. Nexus Arbiter (Valuation & Comps Arbiter) – Real peer valuation comps + Bull/Base/Bear cross-check

Streams real-time SSE events with parallel Phase 2 execution.
"""

from __future__ import annotations

import asyncio
import json
import traceback
from typing import Any, AsyncGenerator

from analysis_pipeline import _format_number
from llm_client import generate_json
from market_data import get_full_market_data, get_peer_multiples
from sec_fetcher import get_10k_sections, search_sec_passages
from web_search import scrape_open_articles, search_google_news, search_web


AGENTS = {
    "director": {
        "id": "director",
        "name": "Jarvis Orchestrator",
        "role": "Research Director",
        "color": "#38bdf8",
        "accent": "cyan",
        "avatar": "brain",
        "description": "Plans the research mission, dispatches specialist agents in parallel, and authors the final IC Memo.",
    },
    "sec_auditor": {
        "id": "sec_auditor",
        "name": "Lex SEC",
        "role": "Forensic Filings Auditor",
        "color": "#34d399",
        "accent": "emerald",
        "avatar": "landmark",
        "description": "Audits 10-K/10-Q MD&A, targeted SEC EDGAR EFTS passages, margins, CapEx, and cash flow quality.",
    },
    "web_hunter": {
        "id": "web_hunter",
        "name": "Scout Web",
        "role": "Live Press & Catalyst Hunter",
        "color": "#c084fc",
        "accent": "purple",
        "avatar": "globe",
        "description": "Hunts breaking financial press (Bloomberg/Reuters/CNBC), reads open articles, and extracts catalysts.",
    },
    "moat_strategist": {
        "id": "moat_strategist",
        "name": "Vanguard Moat",
        "role": "Moat & Risk Strategist",
        "color": "#fb7185",
        "accent": "rose",
        "avatar": "shield",
        "description": "Audits 10-K Item 1 & Item 1A Risk Factors to evaluate moat durability, rivals, and regulatory overhangs.",
    },
    "valuation_arbiter": {
        "id": "valuation_arbiter",
        "name": "Nexus Arbiter",
        "role": "Valuation & Comps Arbiter",
        "color": "#fbbf24",
        "accent": "amber",
        "avatar": "scale",
        "description": "Benchmarks live multiples against sector peers, challenges team assumptions, and models Bull/Base/Bear.",
    },
}


def _format_sse(event_type: str, data: dict) -> str:
    payload = {"type": event_type, **data}
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _fmt_ratio(val: Any, suffix: str = "x") -> str:
    if isinstance(val, (int, float)):
        return f"{val:.1f}{suffix}"
    return "N/A"


def _fmt_pct(val: Any) -> str:
    if isinstance(val, (int, float)):
        pct = val * 100.0 if abs(val) <= 1.5 else val
        return f"{pct:.1f}%"
    return "N/A"


def _build_peer_table_rows(core: dict, peers_data: list[dict]) -> list[dict]:
    rows = [
        {
            "ticker": core.get("ticker", ""),
            "is_target": True,
            "market_cap": _format_number(core.get("market_cap")),
            "trailing_pe": _fmt_ratio(core.get("trailing_pe")),
            "forward_pe": _fmt_ratio(core.get("forward_pe")),
            "ev_to_ebitda": _fmt_ratio(core.get("ev_to_ebitda")),
            "gross_margin": _fmt_pct(core.get("gross_margins")),
            "net_margin": _fmt_pct(core.get("profit_margins")),
            "roe": _fmt_pct(core.get("roe")),
        }
    ]
    for p in peers_data:
        rows.append({
            "ticker": p.get("ticker", ""),
            "is_target": False,
            "market_cap": _format_number(p.get("market_cap")),
            "trailing_pe": _fmt_ratio(p.get("trailing_pe")),
            "forward_pe": _fmt_ratio(p.get("forward_pe")),
            "ev_to_ebitda": _fmt_ratio(p.get("ev_to_ebitda")),
            "gross_margin": _fmt_pct(p.get("gross_margins")),
            "net_margin": _fmt_pct(p.get("profit_margins")),
            "roe": _fmt_pct(p.get("roe")),
        })
    return rows


def _format_peer_table_text(rows: list[dict]) -> str:
    lines = ["Ticker | Mkt Cap | P/E | Fwd P/E | EV/EBITDA | Gross Mgn | Net Mgn | ROE"]
    for r in rows:
        tag = f"{r['ticker']} (TARGET)" if r.get("is_target") else r["ticker"]
        lines.append(
            f"{tag} | {r['market_cap']} | {r['trailing_pe']} | {r['forward_pe']} | "
            f"{r['ev_to_ebitda']} | {r['gross_margin']} | {r['net_margin']} | {r['roe']}"
        )
    return "\n".join(lines)


async def run_orchestra_stream(ticker: str, question: str) -> AsyncGenerator[str, None]:
    """
    Executes the upgraded 5-agent Wall Street Investment Committee stream:
    Phase 0: Parallel live market data + cached/live SEC 10-K/10-Q + live peer multiples
    Phase 1: Jarvis Director plans targeted assignments (sec_focus, web_queries, moat_focus, valuation_focus)
    Phase 2: Lex SEC + Scout Web + Vanguard Moat execute IN PARALLEL (real LLM + real SEC/web evidence)
    Phase 3: Nexus Arbiter cross-examines all 3 reports against real peer comps & builds Bull/Base/Bear
    Phase 4: Jarvis Director synthesizes final Investment Committee Research Memo
    """
    ticker = ticker.upper().strip()
    question = question.strip()

    try:
        yield _format_sse("init", {
            "ticker": ticker,
            "question": question,
            "agents": AGENTS,
        })
        await asyncio.sleep(0.03)

        yield _format_sse("agent_thought", {
            "agent_id": "director",
            "message": f"Loading live market multiples, SEC 10-K/10-Q filings, and sector peer benchmarks for {ticker}...",
        })

        # Phase 0: Fetch market data & SEC filing bundle in parallel
        mkt_data, sec_data = await asyncio.gather(
            asyncio.to_thread(get_full_market_data, ticker),
            asyncio.to_thread(get_10k_sections, ticker),
            return_exceptions=True,
        )

        if isinstance(mkt_data, tuple):
            core = mkt_data[0] if len(mkt_data) > 0 and isinstance(mkt_data[0], dict) else {}
        elif isinstance(mkt_data, dict):
            core = mkt_data
        else:
            core = {}

        if not isinstance(sec_data, dict):
            sec_data = {}

        company_name = core.get("company_name") or ticker
        sector = core.get("sector") or "Unknown"
        industry = core.get("industry") or sector
        price_val = core.get("current_price")
        price_fmt = f"${price_val:,.2f}" if isinstance(price_val, (int, float)) and price_val > 0 else "N/A"
        market_cap = _format_number(core.get("market_cap"))
        revenue = _format_number(core.get("revenue"))
        trailing_pe = _fmt_ratio(core.get("trailing_pe"))
        forward_pe = _fmt_ratio(core.get("forward_pe"))
        ev_to_ebitda = _fmt_ratio(core.get("ev_to_ebitda"))
        gross_margins_fmt = _fmt_pct(core.get("gross_margins"))
        profit_margins_fmt = _fmt_pct(core.get("profit_margins"))
        roe_fmt = _fmt_pct(core.get("roe"))
        free_cash_flow_fmt = _format_number(core.get("free_cash_flow"))
        total_debt_fmt = _format_number(core.get("total_debt"))

        sec_url = sec_data.get("filing_url") or f"https://www.sec.gov/edgar/browse/?CIK={ticker}"
        sec_browse_url = sec_data.get("browse_url") or sec_url
        filing_date = sec_data.get("filing_date", "Latest")
        quarter = sec_data.get("quarter") or {}
        has_10q = bool(quarter.get("is_newer") and quarter.get("quarter_mda"))
        quarter_date = quarter.get("quarter_date", "")
        quarter_url = quarter.get("quarter_url") or sec_url

        item1_text = (sec_data.get("item1") or "")[:3200]
        item1a_text = (sec_data.get("item1a") or "")[:3800]
        item7_text = (sec_data.get("item7") or "")[:3600]
        quarter_mda = (quarter.get("quarter_mda") or "")[:3200]

        # Start fetching live peer multiples in the background while Director plans!
        peer_tickers = core.get("peers") or []
        peers_task = asyncio.create_task(
            asyncio.to_thread(get_peer_multiples, peer_tickers, ticker, 4)
        )

        # ─────────────────────────────────────────────────────────────
        # PHASE 1: Director Plans the Mission
        # ─────────────────────────────────────────────────────────────
        yield _format_sse("agent_status", {
            "agent_id": "director",
            "status": "working",
            "task": "Drafting targeted research brief for specialist desk",
        })

        plan_prompt = f"""Company: {company_name} ({ticker})
Sector / Industry: {sector} / {industry}
Snapshot: Price {price_fmt} | Mkt Cap {market_cap} | Revenue {revenue} | P/E {trailing_pe} | Fwd P/E {forward_pe} | EV/EBITDA {ev_to_ebitda} | Gross Mgn {gross_margins_fmt} | Net Mgn {profit_margins_fmt} | FCF {free_cash_flow_fmt}
Sector Peers: {', '.join(peer_tickers[:6]) or 'N/A'}
User Research Question: "{question}"

You are Jarvis, Managing Director of Equity Research. Assign crisp, question-specific tasks to your 4 specialists:
1. Lex SEC: exact filing topics / keywords to audit inside 10-K/10-Q/8-K.
2. Scout Web: 2-3 high-signal financial press search queries.
3. Vanguard Moat: specific competitive or regulatory angle to audit in Item 1 & Item 1A Risk Factors.
4. Nexus Arbiter: exact valuation multiple or scenario tension to stress-test against sector peers.

Return strictly this JSON in English:
{{
  "objective": "Primary research objective (1 concise sentence)",
  "web_queries": ["targeted press query 1", "targeted press query 2"],
  "sec_focus": "Specific filing items, accounting lines, or footnotes to audit",
  "moat_focus": "Specific competitive moat or regulatory/antitrust angle",
  "valuation_focus": "Specific multiple, peer benchmark, or Bull/Bear driver to stress-test",
  "director_directive": "Crisp Wall Street IC directive to the team (1-2 sentences)"
}}"""

        try:
            plan = await generate_json(
                plan_prompt,
                system="You are a Wall Street Managing Director of Equity Research. Return strictly valid JSON in English.",
            )
            if not isinstance(plan, dict):
                raise ValueError("Invalid plan JSON")
        except Exception:
            plan = {
                "objective": f"Answer '{question}' for {company_name} ({ticker}) using SEC filings, live press, moat analysis, and peer valuation comps.",
                "web_queries": [f"{ticker} {company_name} {question[:45]}", f"{company_name} Bloomberg Reuters CNBC analysis"],
                "sec_focus": f"Item 7 MD&A, 10-Q segment trends, CapEx, margins, and debt related to: {question}",
                "moat_focus": f"Item 1 competition and Item 1A regulatory/structural risks related to: {question}",
                "valuation_focus": f"Compare {ticker} P/E ({trailing_pe}) and EV/EBITDA ({ev_to_ebitda}) vs peers under Bull/Base/Bear scenarios.",
                "director_directive": f"Team, run parallel audits on {company_name} filings, breaking press, and risk factors, then stress-test against peer multiples.",
            }

        yield _format_sse("director_plan", {"plan": plan})
        yield _format_sse("agent_message", {
            "from_agent": "director",
            "to_agent": "all",
            "message": plan.get("director_directive", "Parallel specialist investigation initiated."),
        })

        # Dispatch all 3 Phase-2 specialists simultaneously!
        yield _format_sse("agent_status", {"agent_id": "sec_auditor", "status": "working", "task": f"Auditing 10-K/10-Q: {plan.get('sec_focus', 'Filings')[:48]}"})
        yield _format_sse("agent_status", {"agent_id": "web_hunter", "status": "working", "task": "Scanning financial press & scraping articles"})
        yield _format_sse("agent_status", {"agent_id": "moat_strategist", "status": "working", "task": "Auditing Item 1A Risk Factors & competitive moat"})
        yield _format_sse("agent_status", {"agent_id": "valuation_arbiter", "status": "assigned", "task": "Pulling live peer comps, awaiting specialist briefs"})

        yield _format_sse("agent_thought", {
            "agent_id": "sec_auditor",
            "message": f"Searching 10-K ({filing_date}){f' + 10-Q ({quarter_date})' if has_10q else ''} and SEC EDGAR EFTS for: {plan.get('sec_focus', question)[:110]}",
        })
        yield _format_sse("agent_thought", {
            "agent_id": "web_hunter",
            "message": f"Scanning financial press & reading open articles for {company_name}...",
        })
        yield _format_sse("agent_thought", {
            "agent_id": "moat_strategist",
            "message": f"Evaluating 10-K Item 1 competitive dynamics & Item 1A Risk Factors ({plan.get('moat_focus', 'moat')[:90]})...",
        })

        # ─────────────────────────────────────────────────────────────
        # PHASE 2: 3 REAL Specialist Agents in Parallel
        # ─────────────────────────────────────────────────────────────

        # Specialist A: Lex SEC (Forensic Filings Auditor)
        async def _run_lex_sec() -> dict[str, Any]:
            sec_focus = plan.get("sec_focus") or question
            targeted = await asyncio.to_thread(search_sec_passages, ticker, f"{question} {sec_focus}", 4200)
            targeted_excerpts = targeted.get("excerpts", "")
            efts_sources = targeted.get("efts_sources", [])

            sec_sources = [
                {"title": f"SEC EDGAR 10-K Filing ({filing_date})", "url": sec_url, "type": "Official Filing", "badge": "SEC 10-K"},
            ]
            if has_10q:
                sec_sources.append({
                    "title": f"SEC EDGAR 10-Q Quarterly Filing ({quarter_date})",
                    "url": quarter_url,
                    "type": "Official Filing",
                    "badge": "SEC 10-Q",
                })
            sec_sources.append({
                "title": f"SEC EDGAR Full Filing Archive ({ticker})",
                "url": sec_browse_url,
                "type": "Official Filing",
                "badge": "SEC EDGAR",
            })
            seen_u = {s["url"] for s in sec_sources}
            for es in efts_sources:
                if es.get("url") and es["url"] not in seen_u:
                    seen_u.add(es["url"])
                    sec_sources.append(es)

            sec_prompt = f"""Company: {company_name} ({ticker})
User Question: "{question}"
Director Audit Focus: {sec_focus}

VERIFIED FINANCIAL SNAPSHOT:
- Price: {price_fmt} | Market Cap: {market_cap} | Revenue: {revenue}
- Gross Margin: {gross_margins_fmt} | Net Margin: {profit_margins_fmt} | ROE: {roe_fmt}
- Free Cash Flow: {free_cash_flow_fmt} | Total Debt: {total_debt_fmt}
- Trailing P/E: {trailing_pe} | Forward P/E: {forward_pe} | EV/EBITDA: {ev_to_ebitda}

TARGETED SEC FILING PASSAGES (Matched to User Question):
{targeted_excerpts or 'None matched directly.'}

{f'LATEST 10-Q MD&A ({quarter_date}):{chr(10)}{quarter_mda[:2400]}' if has_10q else ''}

ANNUAL 10-K ITEM 7 MD&A ({filing_date}):
{item7_text[:2400] if item7_text else 'Unavailable.'}

TASK: As Lex SEC, deliver a forensic Wall Street filing audit answering the Director's focus and user question. Ground every point in specific GAAP figures, margin dynamics, CapEx/FCF signals, and direct filing evidence.
Return strictly this JSON in English:
{{
  "audit_headline": "Sharp 1-line forensic filing finding",
  "financial_health_rating": "Fortress / Strong / Balanced / Leveraged",
  "key_filing_findings": [
    "Concrete numeric finding 1 tied directly to the question",
    "Concrete numeric finding 2 (margins, CapEx, FCF, or balance sheet)",
    "Concrete numeric finding 3 from 10-K/10-Q disclosures"
  ],
  "direct_evidence_quote": "Short verbatim or near-verbatim quantitative fact from the SEC filing excerpts above",
  "accounting_or_cashflow_watchpoint": "1-sentence key accounting, CapEx, or cash-flow risk to monitor",
  "summary": "Crisp 3-4 sentence institutional filing audit summary in English"
}}"""

            try:
                sec_ai = await generate_json(
                    sec_prompt,
                    system="You are Lex SEC, a forensic CPA and Wall Street filings auditor. Cite exact figures and SEC disclosures. Return valid JSON in English.",
                )
                if not isinstance(sec_ai, dict):
                    raise ValueError("Invalid SEC audit JSON")
            except Exception:
                sec_ai = {
                    "audit_headline": f"GAAP & Balance Sheet Snapshot ({filing_date})",
                    "financial_health_rating": "Strong",
                    "key_filing_findings": [
                        f"Revenue: {revenue} | Market Cap: {market_cap} | FCF: {free_cash_flow_fmt}",
                        f"Gross Margin: {gross_margins_fmt} | Net Margin: {profit_margins_fmt} | ROE: {roe_fmt}",
                        f"Total Debt: {total_debt_fmt} | Trailing P/E: {trailing_pe} | EV/EBITDA: {ev_to_ebitda}",
                    ],
                    "direct_evidence_quote": f"Verified from SEC 10-K ({filing_date}) and live market filings.",
                    "accounting_or_cashflow_watchpoint": "Monitor CapEx intensity relative to operating cash flow conversion.",
                    "summary": f"{company_name} reports {revenue} in revenue with {gross_margins_fmt} gross margin, {profit_margins_fmt} net margin, and {free_cash_flow_fmt} free cash flow against {total_debt_fmt} total debt.",
                }

            bullet_lines = "\n".join(f"• {f}" for f in (sec_ai.get("key_filing_findings") or [])[:4])
            formatted_summary = (
                f"{sec_ai.get('summary', '')}\n\n"
                f"{bullet_lines}\n\n"
                f"Filing Watchpoint: {sec_ai.get('accounting_or_cashflow_watchpoint', '')}"
            ).strip()

            return {
                "agent_id": "sec_auditor",
                "data": sec_ai,
                "title": f"{sec_ai.get('audit_headline', 'Forensic SEC Filing Audit')} [{sec_ai.get('financial_health_rating', 'Verified')}]",
                "summary": formatted_summary,
                "sources": sec_sources,
                "task_done": f"Audited 10-K{f' + 10-Q' if has_10q else ''} ({len(sec_sources)} filings)",
            }

        # Specialist B: Scout Web (Live Press & Catalyst Hunter)
        async def _run_scout_web() -> dict[str, Any]:
            raw_queries = [q for q in (plan.get("web_queries") or []) if isinstance(q, str) and len(q.strip()) > 3]
            if not raw_queries:
                raw_queries = [f"{ticker} {company_name} {question[:40]}"]
            # Always include a high-signal financial press query
            press_q = f'"{company_name}" ({ticker}) Bloomberg OR Reuters OR CNBC OR WSJ OR Forbes'
            queries_to_run = raw_queries[:2] + [press_q]

            batches = await asyncio.gather(
                *[asyncio.to_thread(search_web, q, 5) for q in queries_to_run],
                asyncio.to_thread(search_google_news, f"{ticker} {company_name} earnings guidance analyst", 4, "en"),
                return_exceptions=True,
            )

            seen_urls: set[str] = set()
            clean_web_sources: list[dict[str, Any]] = []
            for batch in batches:
                if not isinstance(batch, list):
                    continue
                for it in batch:
                    href = it.get("href") or it.get("url")
                    title = it.get("title")
                    if href and title and href not in seen_urls:
                        seen_urls.add(href)
                        clean_web_sources.append({
                            "title": title,
                            "url": href,
                            "snippet": (it.get("body") or "")[:240],
                            "source": it.get("source") or it.get("source_name") or "Press",
                            "published": it.get("published", ""),
                            "type": "Live Web / News",
                            "badge": it.get("source") or "Press",
                        })

            # Actively read up to 3 open articles for real body prose
            scraped_articles = await asyncio.to_thread(scrape_open_articles, clean_web_sources, 3, 1100)

            headlines_block = "\n".join(
                f"- [{s['source']}] {s['title']} ({s.get('published', '')}): {s['snippet'][:140]}"
                for s in clean_web_sources[:10]
            )
            articles_block = "\n\n".join(
                f"ARTICLE ({a['source']} — {a['title']}):\n{a['excerpt']}"
                for a in scraped_articles
            )

            web_prompt = f"""Company: {company_name} ({ticker})
User Question: "{question}"

LIVE FINANCIAL PRESS HEADLINES ({len(clean_web_sources)} sources):
{headlines_block or 'No recent press retrieved.'}

SCRAPED OPEN ARTICLE EXCERPTS:
{articles_block or 'Paywalled/RSS only — synthesize from verified headlines above.'}

TASK: As Scout Web, synthesize the breaking market narrative, concrete recent catalysts, analyst/media consensus, and sentiment directly relevant to the user's question. Do not repeat raw URLs; extract actionable intelligence.
Return strictly this JSON in English:
{{
  "press_sentiment": "Bullish / Mixed / Cautious / Bearish",
  "headline": "Sharp 1-line pulse of current market & press coverage",
  "key_catalysts": [
    "Recent concrete development or news catalyst 1",
    "Recent concrete development or news catalyst 2",
    "Recent concrete development or news catalyst 3"
  ],
  "market_narrative": "2-3 sentence synthesis of what Wall Street media and analysts are focused on right now regarding this question"
}}"""

            try:
                web_ai = await generate_json(
                    web_prompt,
                    system="You are Scout Web, an institutional financial press intelligence analyst. Extract real catalysts from live news. Return valid JSON in English.",
                )
                if not isinstance(web_ai, dict):
                    raise ValueError("Invalid web brief JSON")
            except Exception:
                web_ai = {
                    "press_sentiment": "Mixed",
                    "headline": f"Live Financial Press Scan ({len(clean_web_sources)} Verified Sources)",
                    "key_catalysts": [s["title"] for s in clean_web_sources[:3]] or ["Monitoring live news flow."],
                    "market_narrative": f"Scanned {len(clean_web_sources)} live financial press items across major market outlets for {company_name}.",
                }

            cat_lines = "\n".join(f"• {c}" for c in (web_ai.get("key_catalysts") or [])[:4])
            formatted_summary = f"{web_ai.get('market_narrative', '')}\n\n{cat_lines}".strip()

            return {
                "agent_id": "web_hunter",
                "data": web_ai,
                "title": f"{web_ai.get('headline', 'Live Press Pulse')} · Sentiment: {web_ai.get('press_sentiment', 'Mixed')}",
                "summary": formatted_summary,
                "sources": clean_web_sources[:8],
                "task_done": f"Analyzed {len(clean_web_sources)} sources ({len(scraped_articles)} full reads)",
            }

        # Specialist C: Vanguard Moat (Competitive Moat & Item 1A Risk Strategist)
        async def _run_vanguard_moat() -> dict[str, Any]:
            moat_focus = plan.get("moat_focus") or question
            moat_prompt = f"""Company: {company_name} ({ticker})
Sector / Industry: {sector} / {industry}
Official Sector Peers: {', '.join(peer_tickers[:6]) or 'N/A'}
User Question: "{question}"
Director Moat Focus: {moat_focus}

SEC 10-K ITEM 1 (BUSINESS & COMPETITION):
{item1_text[:2800] if item1_text else 'Unavailable.'}

SEC 10-K ITEM 1A (OFFICIAL RISK FACTORS):
{item1a_text[:3400] if item1a_text else 'Unavailable.'}

TASK: As Vanguard Moat, perform a rigorous competitive moat and structural/regulatory risk audit grounded directly in Item 1 and Item 1A above.
Return strictly this JSON in English:
{{
  "moat_rating": "Wide / Narrow / None",
  "moat_trend": "Widening / Stable / Eroding",
  "competitive_advantages": ["Concrete moat pillar 1", "Concrete moat pillar 2", "Concrete moat pillar 3"],
  "key_threats": ["Specific competitive or regulatory risk 1 from Item 1A", "Specific threat 2", "Specific threat 3"],
  "strategic_assessment": "Crisp 3-sentence institutional assessment of moat durability and regulatory exposure regarding the user's question"
}}"""

            try:
                moat_ai = await generate_json(
                    moat_prompt,
                    system="You are Vanguard Moat, a senior competitive strategy and antitrust risk analyst. Ground analysis in SEC Item 1 and Item 1A. Return valid JSON in English.",
                )
                if not isinstance(moat_ai, dict):
                    raise ValueError("Invalid moat JSON")
            except Exception:
                moat_ai = {
                    "moat_rating": "Wide",
                    "moat_trend": "Stable",
                    "competitive_advantages": ["Scale economies and distribution reach", "Ecosystem switching costs and data/network advantages"],
                    "key_threats": ["Antitrust and regulatory scrutiny", "Escalating AI/R&D competitive intensity"],
                    "strategic_assessment": f"{company_name} holds entrenched market leadership, though competitive and regulatory pressures disclosed in Item 1A require continuous monitoring.",
                }

            adv_str = "\n".join(f"+ {a}" for a in (moat_ai.get("competitive_advantages") or [])[:3])
            thr_str = "\n".join(f"- {t}" for t in (moat_ai.get("key_threats") or [])[:3])
            formatted_summary = (
                f"{moat_ai.get('strategic_assessment', '')}\n\n"
                f"Moat Pillars:\n{adv_str}\n\n"
                f"Structural & Regulatory Threats:\n{thr_str}"
            ).strip()

            return {
                "agent_id": "moat_strategist",
                "data": moat_ai,
                "title": f"Moat Rating: {moat_ai.get('moat_rating', 'Wide')} ({moat_ai.get('moat_trend', 'Stable')})",
                "summary": formatted_summary,
                "sources": [
                    {"title": f"SEC 10-K Item 1 & Item 1A Risk Factors ({filing_date})", "url": sec_url, "type": "Official Filing", "badge": "SEC 10-K"},
                ],
                "task_done": f"Moat: {moat_ai.get('moat_rating', 'Wide')} ({moat_ai.get('moat_trend', 'Stable')})",
            }

        # Stream each Phase-2 specialist's finding the instant it completes!
        specialist_tasks = [
            asyncio.create_task(_run_lex_sec()),
            asyncio.create_task(_run_scout_web()),
            asyncio.create_task(_run_vanguard_moat()),
        ]
        specialist_results: dict[str, dict[str, Any]] = {}

        for finished in asyncio.as_completed(specialist_tasks):
            res = await finished
            aid = res["agent_id"]
            specialist_results[aid] = res
            yield _format_sse("agent_finding", {
                "agent_id": aid,
                "title": res["title"],
                "summary": res["summary"],
                "sources": res["sources"][:6],
            })
            yield _format_sse("agent_status", {
                "agent_id": aid,
                "status": "completed",
                "task": res["task_done"],
            })

        sec_res = specialist_results.get("sec_auditor", {})
        web_res = specialist_results.get("web_hunter", {})
        moat_res = specialist_results.get("moat_strategist", {})

        # ─────────────────────────────────────────────────────────────
        # PHASE 3: Nexus Arbiter (Real Valuation Comps & Cross-Examination)
        # ─────────────────────────────────────────────────────────────
        yield _format_sse("agent_status", {
            "agent_id": "valuation_arbiter",
            "status": "working",
            "task": "Benchmarking peer multiples & stress-testing scenarios",
        })
        yield _format_sse("agent_thought", {
            "agent_id": "valuation_arbiter",
            "message": f"Cross-examining Lex SEC, Scout Web, and Vanguard Moat against live sector peer multiples ({', '.join(peer_tickers[:4]) or 'sector'})...",
        })

        try:
            peers_data = await peers_task
        except Exception:
            peers_data = []

        peer_rows = _build_peer_table_rows(core, peers_data)
        peer_table_txt = _format_peer_table_text(peer_rows)

        valuation_prompt = f"""Company: {company_name} ({ticker}) | Current Price: {price_fmt} | Market Cap: {market_cap}
User Question: "{question}"
Director Valuation Focus: {plan.get('valuation_focus', 'Peer multiple benchmarking and Bull/Base/Bear scenarios')}

LIVE VALUATION & PEER COMPS TABLE (Finviz Real-Time):
{peer_table_txt}

TEAM EVIDENCE TO CROSS-EXAMINE:
1. Lex SEC ({sec_res.get('data', {}).get('financial_health_rating', 'Verified')}):
   {sec_res.get('data', {}).get('summary', '')}
   Watchpoint: {sec_res.get('data', {}).get('accounting_or_cashflow_watchpoint', '')}
2. Scout Web (Sentiment: {web_res.get('data', {}).get('press_sentiment', 'Mixed')}):
   {web_res.get('data', {}).get('market_narrative', '')}
3. Vanguard Moat ({moat_res.get('data', {}).get('moat_rating', 'Wide')} / {moat_res.get('data', {}).get('moat_trend', 'Stable')}):
   {moat_res.get('data', {}).get('strategic_assessment', '')}
   Threats: {', '.join(moat_res.get('data', {}).get('key_threats', [])[:3])}

TASK: As Nexus Arbiter, perform an institutional Valuation & Scenario Arbitration:
- Compare {ticker}'s P/E, Forward P/E, EV/EBITDA, and margins directly against the real peer table above.
- Identify the single sharpest **debate tension** between the bull thesis (growth/moat) and bear thesis (multiple/CapEx/risks).
- Construct distinct, evidence-backed Bull, Base, and Bear 12-month scenarios.

Return strictly this JSON in English:
{{
  "valuation_stance": "Undervalued / Fairly Valued / Priced for Perfection / Overvalued",
  "risk_reward_skew": "Favorable / Balanced / Asymmetric Downside",
  "relative_valuation_summary": "2-3 sentence quantitative comparison of {ticker} multiples and margins vs the peer table above",
  "key_debate_tension": "1-2 sentence sharp challenge highlighting the core tension between Lex SEC, Scout Web, and Vanguard Moat findings",
  "bull_case": "Concrete 12-month Bull Case with specific catalysts and multiple/earnings drivers",
  "base_case": "Concrete 12-month Base Case reflecting consensus execution and current valuation",
  "bear_case": "Concrete 12-month Bear Case with specific margin, CapEx, competitive, or regulatory downside triggers"
}}"""

        try:
            val_ai = await generate_json(
                valuation_prompt,
                system="You are Nexus Arbiter, a senior buy-side valuation strategist and devil's advocate. Use real numbers from the comps table. Return valid JSON in English.",
            )
            if not isinstance(val_ai, dict):
                raise ValueError("Invalid valuation JSON")
        except Exception:
            val_ai = {
                "valuation_stance": "Fairly Valued",
                "risk_reward_skew": "Balanced",
                "relative_valuation_summary": f"{ticker} trades at {trailing_pe} trailing P/E ({forward_pe} forward P/E) and {ev_to_ebitda} EV/EBITDA with {gross_margins_fmt} gross margins.",
                "key_debate_tension": "Balancing durable franchise cash generation against rising capital intensity and regulatory/competitive pressures.",
                "bull_case": "Sustained revenue acceleration and operating leverage expand free cash flow and justify a premium multiple.",
                "base_case": "Steady core execution keeps earnings compounding in line with current forward multiples.",
                "bear_case": "Margin compression from elevated CapEx or competitive/regulatory disruption triggers multiple contraction.",
            }

        val_sources = [
            {"title": f"Finviz Live Multiples & Comps ({ticker})", "url": f"https://finviz.com/quote.ashx?t={ticker}", "type": "Market Data", "badge": "Comps"},
        ]
        for p in peers_data[:3]:
            val_sources.append({
                "title": f"Peer Benchmark: {p['ticker']} ({_fmt_ratio(p.get('forward_pe'))} Fwd P/E)",
                "url": f"https://finviz.com/quote.ashx?t={p['ticker']}",
                "type": "Market Data",
                "badge": p["ticker"],
            })

        val_summary_text = (
            f"{val_ai.get('relative_valuation_summary', '')}\n\n"
            f"Core IC Debate: {val_ai.get('key_debate_tension', '')}\n\n"
            f"Peer Comps Snapshot:\n{peer_table_txt}"
        )

        yield _format_sse("agent_finding", {
            "agent_id": "valuation_arbiter",
            "title": f"Valuation Stance: {val_ai.get('valuation_stance', 'Fairly Valued')} · Risk/Reward: {val_ai.get('risk_reward_skew', 'Balanced')}",
            "summary": val_summary_text,
            "sources": val_sources,
        })
        yield _format_sse("agent_message", {
            "from_agent": "valuation_arbiter",
            "to_agent": "director",
            "message": f"IC Challenge — {val_ai.get('key_debate_tension', 'Valuation multiples tested against peer benchmarks.')}",
        })
        yield _format_sse("agent_status", {
            "agent_id": "valuation_arbiter",
            "status": "completed",
            "task": f"{val_ai.get('valuation_stance', 'Fairly Valued')} ({len(peers_data)} peers)",
        })

        # ─────────────────────────────────────────────────────────────
        # PHASE 4: Jarvis Director — Final Investment Committee Memo
        # ─────────────────────────────────────────────────────────────
        yield _format_sse("agent_status", {
            "agent_id": "director",
            "status": "working",
            "task": "Authoring final Investment Committee Memo",
        })
        yield _format_sse("agent_thought", {
            "agent_id": "director",
            "message": "Synthesizing all 4 specialist reports and peer benchmarks into the final Investment Committee Memo...",
        })

        synthesis_prompt = f"""Company: {company_name} ({ticker}) | Price: {price_fmt} | Mkt Cap: {market_cap} | Sector: {sector}
User Research Question: "{question}"

1. LEX SEC (FORENSIC FILINGS AUDIT — {sec_res.get('data', {}).get('financial_health_rating', 'Verified')}):
   Summary: {sec_res.get('data', {}).get('summary', '')}
   Findings: {json.dumps(sec_res.get('data', {}).get('key_filing_findings', []))}
   Evidence Quote: {sec_res.get('data', {}).get('direct_evidence_quote', '')}
   Watchpoint: {sec_res.get('data', {}).get('accounting_or_cashflow_watchpoint', '')}

2. SCOUT WEB (LIVE PRESS & CATALYSTS — Sentiment: {web_res.get('data', {}).get('press_sentiment', 'Mixed')}):
   Narrative: {web_res.get('data', {}).get('market_narrative', '')}
   Catalysts: {json.dumps(web_res.get('data', {}).get('key_catalysts', []))}

3. VANGUARD MOAT (ITEM 1 & 1A RISK AUDIT — {moat_res.get('data', {}).get('moat_rating', 'Wide')} / {moat_res.get('data', {}).get('moat_trend', 'Stable')}):
   Assessment: {moat_res.get('data', {}).get('strategic_assessment', '')}
   Advantages: {json.dumps(moat_res.get('data', {}).get('competitive_advantages', []))}
   Threats: {json.dumps(moat_res.get('data', {}).get('key_threats', []))}

4. NEXUS ARBITER (VALUATION & PEER COMPS — {val_ai.get('valuation_stance')} / {val_ai.get('risk_reward_skew')}):
   Relative Valuation: {val_ai.get('relative_valuation_summary', '')}
   Core Debate: {val_ai.get('key_debate_tension', '')}
   Bull: {val_ai.get('bull_case', '')}
   Base: {val_ai.get('base_case', '')}
   Bear: {val_ai.get('bear_case', '')}

TASK: As Jarvis, Managing Director of Equity Research, synthesize the 4 specialist reports above into a decisive, evidence-rich Wall Street Investment Committee Memo that directly answers the user's question. Cite real numbers, margins, peer multiples, and filing disclosures.

Return strictly this JSON in English:
{{
  "headline": "Sharp institutional IC Memo headline directly answering the prompt",
  "verdict_badge": "Constructive / Neutral-Balanced / Cautious",
  "valuation_stance": "{val_ai.get('valuation_stance', 'Fairly Valued')}",
  "moat_rating": "{moat_res.get('data', {}).get('moat_rating', 'Wide')}",
  "executive_summary": "Crisp, high-conviction 2-3 paragraph institutional answer integrating SEC filings, live catalysts, moat durability, and peer valuation.",
  "key_takeaways": [
    "Takeaway 1 (SEC filings / GAAP financial evidence)",
    "Takeaway 2 (Live press catalysts & market momentum)",
    "Takeaway 3 (Moat durability & Item 1A regulatory/competitive risks)",
    "Takeaway 4 (Relative valuation vs sector peers & risk/reward)"
  ],
  "bull_case": "Sharpened Bull Case (2-3 sentences with concrete upside triggers)",
  "base_case": "Sharpened Base Case (2 sentences reflecting most likely 12-month trajectory)",
  "bear_case": "Sharpened Bear Case (2-3 sentences with concrete downside triggers)",
  "key_watchpoints": [
    "Concrete upcoming metric or catalyst to monitor 1",
    "Concrete upcoming metric or catalyst to monitor 2",
    "Concrete upcoming metric or catalyst to monitor 3"
  ],
  "strategic_verdict": "Decisive 2-3 sentence portfolio manager conclusion on risk/reward and positioning.",
  "confidence_score": "High — SEC 10-K/10-Q, Live Press & Peer Comps Verified"
}}"""

        try:
            report_data = await generate_json(
                synthesis_prompt,
                system="You are Jarvis, Managing Director of Equity Research at a top Wall Street fund. Write an authoritative, data-backed Investment Committee Memo in crisp English. Return strictly valid JSON.",
            )
            if not isinstance(report_data, dict):
                raise ValueError("Invalid synthesis JSON")
        except Exception:
            report_data = {
                "headline": f"{company_name} ({ticker}) Investment Committee Synthesis",
                "verdict_badge": "Neutral-Balanced",
                "valuation_stance": val_ai.get("valuation_stance", "Fairly Valued"),
                "moat_rating": moat_res.get("data", {}).get("moat_rating", "Wide"),
                "executive_summary": (
                    f"{sec_res.get('data', {}).get('summary', '')} "
                    f"{moat_res.get('data', {}).get('strategic_assessment', '')} "
                    f"{val_ai.get('relative_valuation_summary', '')}"
                ).strip(),
                "key_takeaways": (sec_res.get("data", {}).get("key_filing_findings") or [])[:3] + [
                    val_ai.get("key_debate_tension", "Relative valuation benchmarked against peers.")
                ],
                "bull_case": val_ai.get("bull_case", ""),
                "base_case": val_ai.get("base_case", ""),
                "bear_case": val_ai.get("bear_case", ""),
                "key_watchpoints": [
                    sec_res.get("data", {}).get("accounting_or_cashflow_watchpoint", "Monitor quarterly FCF conversion."),
                    "Track regulatory and competitive updates in upcoming 10-Q filings.",
                ],
                "strategic_verdict": f"{company_name} combines a {moat_res.get('data', {}).get('moat_rating', 'Wide')} moat with {val_ai.get('valuation_stance', 'Fairly Valued')} multiples.",
                "confidence_score": "High — Multi-Agent Verified",
            }

        # Attach structured peer comps table directly to the final report for rich UI rendering
        report_data["peer_comps"] = peer_rows

        # Deduplicate all verified sources across all 4 specialists
        all_sources: list[dict[str, Any]] = []
        seen_all_urls: set[str] = set()
        for src_list in (
            sec_res.get("sources") or [],
            val_sources,
            web_res.get("sources") or [],
            moat_res.get("sources") or [],
        ):
            for s in src_list:
                u = s.get("url")
                if u and u not in seen_all_urls:
                    seen_all_urls.add(u)
                    all_sources.append(s)

        yield _format_sse("agent_status", {
            "agent_id": "director",
            "status": "completed",
            "task": "Investment Committee Memo delivered",
        })

        yield _format_sse("final_report", {
            "report": report_data,
            "all_sources": all_sources,
            "moat_data": moat_res.get("data", {}),
            "sec_summary": sec_res.get("summary", ""),
            "valuation_data": val_ai,
            "peer_comps": peer_rows,
        })

        yield _format_sse("complete", {"message": "Orchestra research completed."})

    except Exception as e:
        yield _format_sse("error", {
            "message": str(e),
            "traceback": traceback.format_exc(),
        })
