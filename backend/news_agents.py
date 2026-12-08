"""
Multi-Agent News Intelligence Hub (backend/news_agents.py).

Zero-token scraping funnel + 3 specialized DeepSeek agents + On-demand impact analyst.
Follows strict engineering rules:
1. Zero LLM calls for multi-source scraping (Finviz, Google News RSS, DDG) -> 50-60 raw items.
2. Zero LLM calls for Python regex junk/clickbait/TA filter and token deduplication -> 24-30 candidate items.
3. Exactly 3 parallel DeepSeek calls via asyncio.gather for 3 specialized agents:
   - Growth & Earnings Agent (4 items)
   - Regulatory & Lingering Risk Agent (4 items)
   - Moat & Governance Agent (3 items)
   Merged into 10-12 curated items, sorted newest to oldest, 30-minute RAM cache.
4. Exactly 1 DeepSeek call on demand when user clicks an item for Impact Analyst Agent (60-minute RAM cache).
"""

from __future__ import annotations

import asyncio
import email.utils
import hashlib
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup

from llm_client import generate_json
from sec_fetcher import search_sec_passages
from ticker_router import route_ticker

# In-memory RAM caches with TTL
# _NEWS_CACHE: { ticker: (timestamp, data_dict) }
_NEWS_CACHE: Dict[str, tuple[float, Dict[str, Any]]] = {}
NEWS_CACHE_TTL = 1800.0  # 30 minutes

# _IMPACT_CACHE: { item_hash: (timestamp, impact_dict) }
_IMPACT_CACHE: Dict[str, tuple[float, Dict[str, Any]]] = {}
IMPACT_CACHE_TTL = 3600.0  # 60 minutes

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
}

# Regex to eradicate technical analysis, clickbait, and market noise (0 LLM tokens spent)
JUNK_PATTERN = re.compile(
    r"(?:"
    r"technical\s+analysis|"
    r"\brsi\b|\bmacd\b|"
    r"moving\s+average|"
    r"support\s+level|"
    r"resistance\s+level|\bresistance\b|"
    r"chart\s+pattern|"
    r"\bbreakout\b|"
    r"overbought|oversold|"
    r"why\s+.*\s+stock\s+(?:moved|dropped|jumped|fell|rose|surged|tanked)|"
    r"top\s+\d+\s+stocks|"
    r"stocks?\s+to\s+buy|"
    r"motley\s+fool|zacks\s+rank|jim\s+cramer|"
    r"options?\s+activity|dividend\s+alert|"
    r"buy\s+or\s+sell|"
    r"should\s+you\s+buy|"
    r"price\s+prediction|"
    r"\d+\s+reasons\s+to|"
    r"teknik\s+analiz|destek\s+ve\s+diren[cç]|hareketli\s+ortalama|"
    r"al[ıi]nacak\s+\d+\s+hisse|hisse\s+[oö]nerileri|hedef\s+fiyat\s+grafi[gğ]i|"
    r"neden\s+d[uü][sş]t[uü]|neden\s+y[uü]kseldi"
    r")",
    re.IGNORECASE,
)

STOPWORDS = {
    "the", "a", "an", "in", "on", "at", "to", "for", "of", "and", "or", "is",
    "are", "was", "were", "with", "by", "from", "as", "about", "into", "through",
    "after", "over", "between", "out", "against", "during", "without", "before",
    "under", "around", "among", "stock", "stocks", "shares", "inc", "corp", "co",
    "ltd", "ve", "bir", "bu", "ile", "için", "olan", "olarak", "hisse", "şirket"
}


def _clean_text(text: str) -> str:
    """Clean extra spaces and HTML entities."""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_date(date_str: str, fallback_date: str = "") -> str:
    """Convert various dates from Finviz / Google RSS / DDG into YYYY-MM-DD."""
    if not date_str:
        return fallback_date or datetime.now().strftime("%Y-%m-%d")

    s = date_str.strip()

    # RFC 2822 (Google News RSS: 'Thu, 01 Aug 2024 07:00:00 GMT')
    try:
        parsed = email.utils.parsedate_to_datetime(s)
        return parsed.strftime("%Y-%m-%d")
    except Exception:
        pass

    # Today / Yesterday
    if s.lower().startswith("today"):
        return datetime.now().strftime("%Y-%m-%d")

    # Finviz formatted: 'Oct-20-26 10:15AM' or 'Oct-20-24'
    for fmt in ("%b-%d-%y %I:%M%p", "%b-%d-%y", "%Y-%m-%d", "%d.%m.%Y"):
        try:
            dt = datetime.strptime(s.split()[0], fmt)
            return dt.strftime("%Y-%m-%d")
        except Exception:
            pass

    return fallback_date or datetime.now().strftime("%Y-%m-%d")


def _title_tokens(title: str) -> set[str]:
    """Tokenize title for Jaccard deduplication."""
    words = re.findall(r"[a-zA-Z0-9çğıöşüÇĞİÖŞÜ]+", title.lower())
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def _are_similar(t1: str, t2: str, threshold: float = 0.58) -> bool:
    """Check if two headlines represent the exact same story."""
    tokens1 = _title_tokens(t1)
    tokens2 = _title_tokens(t2)
    if not tokens1 or not tokens2:
        return False
    inter = tokens1.intersection(tokens2)
    if not inter:
        return False
    jaccard = len(inter) / len(tokens1.union(tokens2))
    containment = len(inter) / min(len(tokens1), len(tokens2))
    return jaccard >= threshold or containment >= 0.72


# ─── STAGE 1: MULTI-SOURCE SCRAPING (0 API Calls) ───────────────────────

def _scrape_finviz_news(ticker: str) -> list[dict]:
    """Scrape up to 40 items from Finviz news table (US stocks only)."""
    items = []
    try:
        url = f"https://finviz.com/quote.ashx?t={ticker}"
        resp = requests.get(url, headers=HEADERS, timeout=6)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.content, "html.parser")
            table = soup.find("table", id="news-table")
            if table:
                curr_date = datetime.now().strftime("%Y-%m-%d")
                for tr in table.find_all("tr")[:45]:
                    td_date = tr.find("td", align="right")
                    if td_date:
                        raw_date = td_date.text.strip()
                        if " " in raw_date:
                            date_part = raw_date.split()[0]
                            curr_date = normalize_date(date_part, curr_date)

                    a_tag = tr.find("a")
                    if a_tag and a_tag.text.strip() and a_tag.get("href"):
                        title = a_tag.text.strip()
                        link = a_tag["href"]
                        # Extract publisher if span exists
                        span = tr.find("span")
                        publisher = span.text.strip("()") if span else "Financial News"
                        items.append({
                            "title": title,
                            "url": link,
                            "source": publisher,
                            "date": curr_date,
                            "snippet": "",
                            "stream": "recent",
                        })
    except Exception as e:
        print(f"Finviz scraping error for {ticker}: {e}")
    return items


def _scrape_google_rss_stream(query: str, stream_name: str, lang: str = "en", max_items: int = 30) -> list[dict]:
    """Scrape Google News RSS for targeted strategic or regulatory streams."""
    items = []
    try:
        encoded = urllib.parse.quote_plus(query)
        if lang == "tr":
            url = f"https://news.google.com/rss/search?q={encoded}&hl=tr&gl=TR&ceid=TR:tr"
        else:
            url = f"https://news.google.com/rss/search?q={encoded}&hl=en-US&gl=US&ceid=US:en"

        resp = requests.get(url, headers=HEADERS, timeout=7)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.content, "xml")
            for it in soup.find_all("item")[:max_items]:
                raw_title = it.title.text if it.title else ""
                link = it.link.text if it.link else ""
                pub = it.pubDate.text if it.pubDate else ""
                desc = _clean_text(it.description.text if it.description else "")

                publisher = "Financial Press"
                clean_title = raw_title
                if " - " in raw_title:
                    parts = raw_title.rsplit(" - ", 1)
                    clean_title = parts[0].strip()
                    publisher = parts[1].strip()

                if clean_title and link:
                    items.append({
                        "title": clean_title,
                        "url": link,
                        "source": publisher,
                        "date": normalize_date(pub),
                        "snippet": desc[:180],
                        "stream": stream_name,
                    })
    except Exception as e:
        print(f"Google RSS error for query '{query[:30]}...': {e}")
    return items


def scrape_raw_news_funnel(ticker: str, company_name: str) -> list[dict]:
    """
    TRUE parallel collection across 4 sources / 3 distinct streams (US / English):
    1. Recent News (Finviz + Google News RSS)
    2. Growth & Strategic Catalysts
    3. Legal, Regulatory & Lingering Crises
    Yields 50-80 raw items with 0 API cost in ~1-2 seconds.
    """
    recent_query = f'"{company_name}" "{ticker}" stock'
    growth_query = f'"{company_name}" (acquisition OR merger OR partnership OR guidance OR earnings OR new product OR CapEx)'
    reg_query = f'"{company_name}" (antitrust OR lawsuit OR DOJ OR SEC investigation OR fine OR export ban OR recall)'

    with ThreadPoolExecutor(max_workers=4) as ex:
        f_finviz = ex.submit(_scrape_finviz_news, ticker)
        f_recent = ex.submit(_scrape_google_rss_stream, recent_query, "recent", "en", 25)
        f_growth = ex.submit(_scrape_google_rss_stream, growth_query, "growth", "en", 25)
        f_reg = ex.submit(_scrape_google_rss_stream, reg_query, "regulatory", "en", 25)

        raw_pool: list[dict] = []
        for fut in (f_finviz, f_recent, f_growth, f_reg):
            try:
                raw_pool.extend(fut.result() or [])
            except Exception:
                continue

    return raw_pool


# ─── STAGE 2: PYTHON STRICT JUNK & TA FILTER (0 API Calls) ───────────────

def filter_and_deduplicate_candidates(raw_pool: list[dict], max_candidates: int = 28) -> list[dict]:
    """
    Eradicates technical analysis, clickbait, and duplicate articles, then enforces
    balanced stream quotas (Recent / Growth / Regulatory) so Finviz volume never
    crowds out DOJ/antitrust or M&A catalysts.
    """
    clean_items: list[dict] = []

    # 1. Regex Noise Filter
    for it in raw_pool:
        title = it.get("title", "")
        snippet = it.get("snippet", "")
        if JUNK_PATTERN.search(title) or JUNK_PATTERN.search(snippet):
            continue
        if len(title.strip()) < 15:
            continue
        clean_items.append(it)

    # 2. Token Deduplication
    deduped: list[dict] = []
    seen_titles: list[str] = []

    for it in clean_items:
        current_title = it["title"]
        is_dup = False
        for prev_title in seen_titles:
            if _are_similar(current_title, prev_title):
                is_dup = True
                break
        if not is_dup:
            seen_titles.append(current_title)
            deduped.append(it)

    # 3. Enforce Balanced Stream Quotas (Recent: 10, Growth: 10, Regulatory: 8)
    by_stream: dict[str, list[dict]] = {"recent": [], "growth": [], "regulatory": []}
    for it in deduped:
        st = it.get("stream", "recent")
        by_stream.setdefault(st, []).append(it)

    quotas = [("recent", 10), ("growth", 10), ("regulatory", 8)]
    final_candidates: list[dict] = []
    picked_ids: set[int] = set()

    for stream_name, limit in quotas:
        for it in by_stream.get(stream_name, [])[:limit]:
            if id(it) not in picked_ids:
                picked_ids.add(id(it))
                final_candidates.append(it)

    # Backfill remaining capacity up to max_candidates from any leftover items
    if len(final_candidates) < max_candidates:
        for it in deduped:
            if id(it) not in picked_ids:
                picked_ids.add(id(it))
                final_candidates.append(it)
            if len(final_candidates) >= max_candidates:
                break

    final_candidates = final_candidates[:max_candidates]
    for idx, c in enumerate(final_candidates, start=1):
        c["candidate_id"] = idx

    return final_candidates


# ─── STAGE 3: 3 SPECIALIZED DEEPSEEK AGENTS (EXACTLY 3 BATCH CALLS) ─────

def _format_candidates_for_prompt(candidates: list[dict]) -> str:
    """Format candidate news list for LLM prompt."""
    lines = []
    for c in candidates:
        cid = c["candidate_id"]
        date = c["date"]
        source = c["source"]
        title = c["title"]
        snippet = f" | {c['snippet']}" if c.get("snippet") else ""
        lines.append(f"[{cid}] ({date}) [{source}] {title}{snippet}")
    return "\n".join(lines)


async def _run_growth_agent(ticker: str, company_name: str, candidates: list[dict]) -> list[dict]:
    """
    Agent 1: Growth & Earnings Agent.
    Selects top 4 news items affecting revenues, new products, M&A, and guidance.
    """
    candidates_text = _format_candidates_for_prompt(candidates)
    prompt = f"""You are the Growth & Earnings Specialist Agent.
Company: {company_name} ({ticker})

Review the numbered candidate news items below and select the 4 MOST CRITICAL items affecting revenue growth, product launches, strategic M&A, earnings guidance, or major CapEx initiatives.

Candidate Articles:
{candidates_text}

Return strictly this JSON structure in English:
{{
  "agent_name": "Growth & Earnings",
  "selected": [
    {{
      "candidate_id": 1,
      "title_en": "Clear, institutional English headline",
      "reason_en": "1-2 sentence explanation of why this event materially impacts revenues, products, or earnings outlook.",
      "event_type": "Live Catalyst"
    }}
  ]
}}"""

    system = "You are a senior Wall Street growth and earnings analyst. Select the 4 most strategic articles from the list and respond in English JSON."
    try:
        data = await generate_json(prompt, system=system)
        if isinstance(data, dict):
            return data.get("selected", [])
        return []
    except Exception as e:
        print(f"Growth agent error: {e}")
        return []


async def _run_regulatory_agent(ticker: str, company_name: str, candidates: list[dict]) -> list[dict]:
    """
    Agent 2: Regulatory & Lingering Risk Agent.
    Selects top 4 items: lawsuits, DOJ/SEC probes, export bans, fines, lingering crises.
    """
    candidates_text = _format_candidates_for_prompt(candidates)
    prompt = f"""You are the Regulatory & Structural Risk Specialist Agent.
Company: {company_name} ({ticker})

Review the numbered candidate news items below and select the 4 MOST CRITICAL events involving antitrust lawsuits, DOJ/SEC/regulatory investigations, export restrictions, major fines, or ongoing structural risks — even if initiated earlier — that still constrain the company today.

Candidate Articles:
{candidates_text}

Return strictly this JSON structure in English:
{{
  "agent_name": "Regulatory & Risk",
  "selected": [
    {{
      "candidate_id": 2,
      "title_en": "Clear, legally precise English headline",
      "reason_en": "1-2 sentence explanation of why this legal or regulatory issue remains a structural overhang today.",
      "event_type": "Ongoing Risk"
    }}
  ]
}}"""

    system = "You are a specialist in global antitrust, securities regulation, and structural risk. Select the 4 most material risk events and respond in English JSON."
    try:
        data = await generate_json(prompt, system=system)
        if isinstance(data, dict):
            return data.get("selected", [])
        return []
    except Exception as e:
        print(f"Regulatory agent error: {e}")
        return []


async def _run_moat_agent(ticker: str, company_name: str, candidates: list[dict]) -> list[dict]:
    """
    Agent 3: Moat & Governance Agent.
    Selects top 3 items: market share wars, competitor moves, CEO/CFO/leadership changes.
    """
    candidates_text = _format_candidates_for_prompt(candidates)
    prompt = f"""You are the Competitive Moat & Governance Specialist Agent.
Company: {company_name} ({ticker})

Review the numbered candidate news items below and select the 3 MOST CRITICAL items covering market share shifts, major competitor moves, C-suite/board leadership changes, or developments expanding/eroding the company's economic moat.

Candidate Articles:
{candidates_text}

Return strictly this JSON structure in English:
{{
  "agent_name": "Moat & Governance",
  "selected": [
    {{
      "candidate_id": 3,
      "title_en": "Clear institutional English headline",
      "reason_en": "1-2 sentence explanation of how this affects market power, competitive moat, or corporate governance.",
      "event_type": "Live Catalyst"
    }}
  ]
}}"""

    system = "You are a financial strategist specializing in economic moats and corporate governance. Select 3 critical articles and respond in English JSON."
    try:
        data = await generate_json(prompt, system=system)
        if isinstance(data, dict):
            return data.get("selected", [])
        return []
    except Exception as e:
        print(f"Moat agent error: {e}")
        return []


async def curate_multi_agent_news(
    ticker: str,
    company_name: str = "",
    force_refresh: bool = False,
) -> dict:
    """
    Complete Multi-Agent News Hub pipeline (US / Wall Street):
    1. Check 30-min RAM cache.
    2. Stage 1 & 2: Scrape & filter to 24-28 candidates (0 API calls).
    3. Stage 3: Run 3 expert agents in parallel via asyncio.gather (EXACTLY 3 API calls).
    4. Merge into 10-12 curated items, sort newest to oldest, cache for 30 minutes.
    """
    ticker_clean = ticker.upper().strip()

    if not force_refresh and ticker_clean in _NEWS_CACHE:
        cached_time, cached_data = _NEWS_CACHE[ticker_clean]
        if (time.time() - cached_time) < NEWS_CACHE_TTL:
            cached_copy = dict(cached_data)
            cached_copy["is_cached"] = True
            return cached_copy

    if not company_name:
        route_info = route_ticker(ticker_clean)
        company_name = route_info.get("company_name") or ticker_clean

    # Stage 1 & 2: Scraping + Zero-Token Filter
    raw_pool = await asyncio.to_thread(scrape_raw_news_funnel, ticker_clean, company_name)
    candidates = filter_and_deduplicate_candidates(raw_pool, max_candidates=28)

    if not candidates:
        return {
            "ticker": ticker_clean,
            "company_name": company_name,
            "is_cached": False,
            "count": 0,
            "news": [],
            "message": "No candidate news articles found.",
        }

    # Index candidates by id for instant lookup
    candidate_map = {c["candidate_id"]: c for c in candidates}

    # Stage 3: 3 Specialized Agents in Parallel (Exactly 3 API calls)
    growth_task = _run_growth_agent(ticker_clean, company_name, candidates)
    reg_task = _run_regulatory_agent(ticker_clean, company_name, candidates)
    moat_task = _run_moat_agent(ticker_clean, company_name, candidates)

    growth_picks, reg_picks, moat_picks = await asyncio.gather(
        growth_task, reg_task, moat_task, return_exceptions=False
    )

    # Merge results and avoid duplicate candidates
    seen_candidate_ids = set()
    curated_items: list[dict] = []

    agent_configs = [
        (
            growth_picks,
            "Growth & Earnings Agent",
            "Growth & Earnings",
            "Live Catalyst",
            "growth",
        ),
        (
            reg_picks,
            "Regulatory & Risk Agent",
            "Regulatory & Risk",
            "Ongoing Risk",
            "regulatory",
        ),
        (
            moat_picks,
            "Moat & Governance Agent",
            "Moat & Governance",
            "Live Catalyst",
            "moat",
        ),
    ]

    for picks, agent_name, agent_badge, default_event_type, agent_id in agent_configs:
        for p in picks:
            cid = p.get("candidate_id")
            if cid in candidate_map and cid not in seen_candidate_ids:
                seen_candidate_ids.add(cid)
                cand = candidate_map[cid]
                title_en = p.get("title_en") or p.get("title_tr") or cand["title"]
                reason_en = p.get("reason_en") or p.get("reason_tr") or "Strategically material market development."
                event_type = p.get("event_type") or default_event_type

                curated_items.append({
                    "id": f"{ticker_clean}_{cid}_{agent_id}",
                    "candidate_id": cid,
                    "ticker": ticker_clean,
                    "title": title_en,
                    "original_title": cand["title"],
                    "url": cand["url"],
                    "source": cand["source"],
                    "date": cand["date"],
                    "agent_id": agent_id,
                    "agent_name": agent_name,
                    "agent_badge": agent_badge,
                    "event_type": event_type,
                    "reason": reason_en,
                    "snippet": cand.get("snippet", ""),
                })

    # If agents selected fewer than 8 items, backfill from top unused candidates
    if len(curated_items) < 8:
        for c in candidates:
            cid = c["candidate_id"]
            if cid not in seen_candidate_ids:
                seen_candidate_ids.add(cid)
                curated_items.append({
                    "id": f"{ticker_clean}_{cid}_general",
                    "candidate_id": cid,
                    "ticker": ticker_clean,
                    "title": c["title"],
                    "original_title": c["title"],
                    "url": c["url"],
                    "source": c["source"],
                    "date": c["date"],
                    "agent_id": "general",
                    "agent_name": "Market Intelligence",
                    "agent_badge": "Market Intel",
                    "event_type": "Live Catalyst",
                    "reason": "Notable market development relevant to valuation and sector dynamics.",
                    "snippet": c.get("snippet", ""),
                })
            if len(curated_items) >= 11:
                break

    # Sort strictly newest to oldest (YYYY-MM-DD descending)
    curated_items.sort(key=lambda x: x["date"], reverse=True)

    result_payload = {
        "ticker": ticker_clean,
        "company_name": company_name,
        "is_cached": False,
        "count": len(curated_items),
        "news": curated_items,
        "generated_at": datetime.now().isoformat(),
    }

    # Store in 30-min RAM Cache
    _NEWS_CACHE[ticker_clean] = (time.time(), result_payload)

    return result_payload


# ─── STAGE 4: ON-DEMAND IMPACT ANALYST AGENT (EXACTLY 1 API CALL) ─────────

def _extract_article_context(url: str, title: str, ticker: str) -> str:
    """
    Gather rich multi-source context for Impact Analyst:
    1. Direct article body scrape for non-Google-redirect URLs.
    2. Multi-outlet Google News RSS corroborating headlines & snippets for this story.
    3. Targeted SEC EDGAR 10-K/10-Q/8-K context matching the event topic.
    """
    sections: list[str] = []

    # 1. Direct article scrape (skip Google News JS redirect shells)
    if url and "news.google.com" not in url.lower():
        try:
            resp = requests.get(url, headers=HEADERS, timeout=5, allow_redirects=True)
            if resp.status_code == 200 and "text/html" in resp.headers.get("content-type", "").lower():
                soup = BeautifulSoup(resp.content[:350_000], "html.parser")
                for s in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
                    s.decompose()
                paras = [p.get_text(" ").strip() for p in soup.find_all("p") if len(p.get_text().strip()) > 40]
                body = re.sub(r"\s+", " ", " ".join(paras[:12]))[:2200]
                if len(body) >= 140:
                    sections.append(f"[DIRECT ARTICLE EXCERPT]\n{body}")
        except Exception as e:
            print(f"Direct article scrape error: {e}")

    # 2. Multi-outlet Google News corroboration (especially important for paywalled / Google RSS links)
    if not sections:
        try:
            q = f'"{title[:65]}" {ticker}'
            enc = urllib.parse.quote_plus(q)
            rss_url = f"https://news.google.com/rss/search?q={enc}&hl=en-US&gl=US&ceid=US:en"
            r = requests.get(rss_url, headers=HEADERS, timeout=5)
            if r.status_code == 200:
                s = BeautifulSoup(r.content, "xml")
                items = s.find_all("item")[:4]
                snippets = [
                    f"- {_clean_text(it.title.text if it.title else '')}: {_clean_text(it.description.text if it.description else '')}"
                    for it in items
                ]
                clean_snips = [sn for sn in snippets if len(sn) > 15]
                if clean_snips:
                    sections.append("[MULTI-OUTLET PRESS COVERAGE]\n" + "\n".join(clean_snips))
        except Exception:
            pass

    # 3. Cross-check against cached SEC EDGAR 10-K/10-Q/8-K disclosures for this exact topic
    if ticker:
        try:
            sec_ctx = search_sec_passages(ticker, title, max_chars=1800)
            if sec_ctx.get("excerpts"):
                sections.append(f"[RELEVANT SEC FILING CONTEXT]\n{sec_ctx['excerpts']}")
        except Exception:
            pass

    if not sections:
        return "Full article body could not be scraped directly; evaluate using verified headline and corporate context."
    return "\n\n".join(sections)[:3800]


async def analyze_news_impact(item: dict) -> dict:
    """
    Agent 4: Impact Analyst Agent.
    Yields short-term & long-term impact scores (1-10), sentiment, horizons,
    and affected fundamental balance-sheet line items in English.
    Cached for 60 minutes in RAM.
    """
    title = item.get("title", "")
    orig_title = item.get("original_title", title)
    url = item.get("url", "")
    ticker = item.get("ticker", "")
    date = item.get("date", "")
    event_type = item.get("event_type", "Event")
    reason = item.get("reason", "")

    cache_key = hashlib.md5(f"{ticker}_{url}_{orig_title}".encode("utf-8")).hexdigest()
    if cache_key in _IMPACT_CACHE:
        cached_time, cached_result = _IMPACT_CACHE[cache_key]
        if (time.time() - cached_time) < IMPACT_CACHE_TTL:
            res_copy = dict(cached_result)
            res_copy["is_cached"] = True
            return res_copy

    article_context = await asyncio.to_thread(_extract_article_context, url, orig_title, ticker)

    prompt = f"""Headline: {title} (Original: {orig_title})
Ticker: {ticker}
Date: {date}
Event Type: {event_type}
Preliminary Agent Note: {reason}

Article Context:
{article_context}

You are a senior Wall Street Chief Impact Analyst.
Objectively evaluate the short-term and long-term fundamental impact of this event on {ticker} in clear English.

Return strictly this JSON schema:
{{
  "event_summary": "2-3 sentence fundamental summary stripped of noise and speculation.",
  "why_it_matters_now": "Why this event (especially if ongoing or structural) still impacts operations, valuation, or strategy today.",
  "short_term_impact": {{
    "sentiment": "Positive" | "Negative" | "Neutral",
    "score": 8,
    "horizon": "1 Day - 3 Months",
    "reasoning": "Near-term impact on stock sentiment, volatility, and quarterly earnings."
  }},
  "long_term_impact": {{
    "sentiment": "Positive" | "Negative" | "Neutral",
    "score": 9,
    "horizon": "1 - 5+ Years",
    "reasoning": "Structural impact on economic moat, market share, free cash flow, and industry leadership."
  }},
  "affected_fundamentals": [
    "EBITDA Margin",
    "R&D / CapEx",
    "Legal Provisions"
  ]
}}"""

    system = "You are a Wall Street Chief Impact Analyst. Return strictly valid JSON with crisp institutional English analysis."

    impact_data = await generate_json(prompt, system=system)
    if not isinstance(impact_data, dict):
        impact_data = {
            "event_summary": "Formatting error occurred while generating impact analysis.",
            "why_it_matters_now": "Monitor ongoing operational developments closely.",
            "short_term_impact": {
                "sentiment": "Neutral",
                "score": 5,
                "horizon": "1 Day - 3 Months",
                "reasoning": "Near-term impact remains balanced pending further clarity.",
            },
            "long_term_impact": {
                "sentiment": "Neutral",
                "score": 5,
                "horizon": "1 - 5+ Years",
                "reasoning": "Long-term structural implications remain under review.",
            },
            "affected_fundamentals": ["Net Margin"],
        }

    # Attach item metadata
    impact_data["title"] = title
    impact_data["url"] = url
    impact_data["ticker"] = ticker
    impact_data["date"] = date
    impact_data["event_type"] = event_type
    impact_data["is_cached"] = False

    # Store in 60-min RAM Cache
    _IMPACT_CACHE[cache_key] = (time.time(), impact_data)

    return impact_data
