"""
SEC EDGAR data fetcher – 10-K / 10-Q filings.
Uses real SEC EDGAR API with proper User-Agent header.
"""

from __future__ import annotations

import re
import time
import warnings
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from config import SEC_USER_AGENT

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

HEADERS = {
    "User-Agent": SEC_USER_AGENT,
    "Accept-Encoding": "gzip, deflate",
    "Accept": "text/html,application/xhtml+xml,application/json",
}


_CIK_CACHE: dict[str, str] = {}
_TICKER_REGISTRY: dict[str, dict] = {}
_NAME_TO_TICKER: dict[str, dict] = {}
# 6-hour RAM cache for parsed SEC 10-K/10-Q bundles (+ raw text for question-targeted retrieval)
_SEC_SECTIONS_CACHE: dict[str, tuple[float, dict]] = {}
_SEC_FULL_TEXT_CACHE: dict[str, tuple[float, str, str]] = {}  # ticker -> (ts, full_10k, full_10q)
_SEC_CACHE_TTL = 21600.0  # 6 hours


def _ensure_ticker_registry() -> None:
    """Load and cache SEC's official company_tickers.json for entity linking and verification."""
    global _TICKER_REGISTRY, _NAME_TO_TICKER, _CIK_CACHE
    if _TICKER_REGISTRY:
        return

    try:
        tickers_url = "https://www.sec.gov/files/company_tickers.json"
        resp = requests.get(tickers_url, headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            for entry in data.values():
                t = str(entry.get("ticker", "")).upper().strip()
                c = str(entry.get("cik_str", "")).zfill(10)
                title = str(entry.get("title", "")).strip()
                _CIK_CACHE[t] = c
                rec = {"ticker": t, "cik": c, "title": title}
                _TICKER_REGISTRY[t] = rec

                # Normalized name key for title searches
                name_clean = re.sub(r"[^a-zA-Z0-9\s]", "", title).lower().strip()
                tokens = [w for w in name_clean.split() if w not in ("inc", "corp", "corporation", "co", "ltd", "holdings", "the")]
                core_kw = " ".join(tokens)
                if core_kw and core_kw not in _NAME_TO_TICKER:
                    _NAME_TO_TICKER[core_kw] = rec
    except Exception as e:
        print(f"Error loading SEC ticker registry: {e}")


def _get_cik(ticker: str) -> str | None:
    """Resolve ticker to CIK number via SEC EDGAR with caching."""
    clean_ticker = ticker.upper().strip()
    if clean_ticker in _CIK_CACHE:
        return _CIK_CACHE[clean_ticker]
    _ensure_ticker_registry()
    return _CIK_CACHE.get(clean_ticker)


def verify_sec_ticker(symbol: str = "", name: str = "") -> dict:
    """
    Check whether a company is an officially registered public company in SEC EDGAR.
    Returns: {"is_public": bool, "ticker": str | None, "company_name": str, "cik": str | None}
    """
    _ensure_ticker_registry()
    sym_clean = (symbol or "").upper().strip()
    if sym_clean and sym_clean in _TICKER_REGISTRY:
        reg = _TICKER_REGISTRY[sym_clean]
        return {
            "is_public": True,
            "ticker": reg["ticker"],
            "company_name": reg["title"],
            "cik": reg["cik"],
        }

    # Match by company name
    if name:
        name_clean = re.sub(r"[^a-zA-Z0-9\s]", "", name).lower().strip()
        tokens = [w for w in name_clean.split() if w not in ("inc", "corp", "corporation", "co", "ltd", "holdings", "the", "technologies", "group")]
        core_kw = " ".join(tokens)
        if core_kw and core_kw in _NAME_TO_TICKER:
            reg = _NAME_TO_TICKER[core_kw]
            return {
                "is_public": True,
                "ticker": reg["ticker"],
                "company_name": reg["title"],
                "cik": reg["cik"],
            }
        # Substring search in registry
        if len(core_kw) >= 4:
            for reg in _TICKER_REGISTRY.values():
                if core_kw in reg["title"].lower():
                    return {
                        "is_public": True,
                        "ticker": reg["ticker"],
                        "company_name": reg["title"],
                        "cik": reg["cik"],
                    }

    return {
        "is_public": False,
        "ticker": None,
        "company_name": name,
        "cik": None,
    }


def _get_recent_filings(cik: str, form_type: str = "10-K", count: int = 1) -> list[dict]:
    """Get recent filings from SEC EDGAR for a CIK."""
    url = f"https://data.sec.gov/submissions/CIK{cik}.json"
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    recent = data.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    accession_numbers = recent.get("accessionNumber", [])
    primary_docs = recent.get("primaryDocument", [])
    filing_dates = recent.get("filingDate", [])

    results = []
    for i, form in enumerate(forms):
        if form == form_type and len(results) < count:
            results.append({
                "form": form,
                "accession_number": accession_numbers[i].replace("-", ""),
                "accession_number_dashed": accession_numbers[i],
                "primary_document": primary_docs[i],
                "filing_date": filing_dates[i],
                "cik": cik,
            })
    return results


def _html_table_to_markdown(table_tag) -> str:
    """Convert an HTML table into a clean Markdown table to preserve financial segment columns."""
    rows = []
    for tr in table_tag.find_all("tr"):
        cells = [re.sub(r"\s+", " ", td.get_text(strip=True)) for td in tr.find_all(["td", "th"])]
        if any(cells):
            rows.append(cells)
    if not rows or len(rows) < 2:
        return ""
    max_cols = max(len(r) for r in rows)
    if max_cols > 10:  # Skip excessively wide non-tabular layouts
        return ""
    normalized_rows = [r + [""] * (max_cols - len(r)) for r in rows]
    md_lines = []
    md_lines.append("| " + " | ".join(normalized_rows[0]) + " |")
    md_lines.append("| " + " | ".join(["---"] * max_cols) + " |")
    for r in normalized_rows[1:]:
        md_lines.append("| " + " | ".join(r) + " |")
    return "\n" + "\n".join(md_lines) + "\n"


def _fetch_filing_document(filing: dict) -> str:
    """Fetch the full text of a filing document from SEC EDGAR, preserving financial tables as Markdown."""
    cik = filing["cik"]
    accession = filing["accession_number"]
    primary_doc = filing["primary_document"]
    url = f"https://www.sec.gov/Archives/edgar/data/{cik.lstrip('0')}/{accession}/{primary_doc}"

    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    # Convert financial tables to Markdown before extracting text
    for table in soup.find_all("table"):
        md = _html_table_to_markdown(table)
        if md:
            table.replace_with(soup.new_string(md))

    text = soup.get_text(separator="\n", strip=True)
    return text


def _extract_section(full_text: str, section_start_patterns: list[str], max_chars: int = 15000) -> str:
    """
    Extract the REAL body of an SEC filing section (skipping Table of Contents hits).
    Scores every regex match by inspecting the text immediately following the heading:
    TOC entries contain dense Item listings / dotted leaders / short page numbers,
    whereas real section bodies contain rich prose paragraphs.
    """
    if not full_text:
        return ""

    candidates: list[tuple[int, int]] = []  # (score, start_pos)
    seen_positions: list[int] = []

    for pattern in section_start_patterns:
        for match in re.finditer(pattern, full_text, re.IGNORECASE):
            pos = match.start()
            if any(abs(pos - p) < 400 for p in seen_positions):
                continue
            seen_positions.append(pos)

            # Inspect context right before and after match
            prev_char = full_text[pos - 1] if pos > 0 else "\n"
            line_start_pos = full_text.rfind("\n", 0, pos) + 1
            prefix_on_line = full_text[line_start_pos:pos].strip()
            before = full_text[max(0, pos - 250):pos].lower()
            after = full_text[pos:min(len(full_text), pos + 1400)]
            after_low = after.lower()

            score = 0
            # Real section headings sit at the start of a line (not mid-sentence like "see Item 1A" or "in Item 7")
            if len(prefix_on_line) > 12:
                score -= 15
            elif prev_char == "\n" or pos == 0:
                score += 6
            # Headings NEVER end immediately with a semicolon, comma, closing paren, or "of this" cross-ref
            if re.match(r"^item\s+\d+[a-z]?\s*(?:[;,\)]|of\s+this|in\s+this|above|below|herein|included|and\s+)", after_low):
                score -= 22
            # Real SEC section headers usually have a dot + newline or title right after (e.g. "ITEM 7.\nMANAGEMENT")
            if re.match(r"^ITEM\s+\d+[A-Z]?\.\s*(?:\n|[A-Z]{4,})", after):
                score += 10
            # Penalize inline cross-reference phrasing right before or after the match
            if re.search(r"\b(see|refer to|described in|discussed in|under|of this)\s*$", before[-40:]):
                score -= 15
            if re.match(r'^item\s+\d+[a-z]?\.?\s+["“\']?(risk factors|management)', after_low) and (
                "of this annual report" in after_low[:120]
                or "and those discussed" in after_low[:160]
                or "for a discussion" in after_low[:140]
            ):
                score -= 15
            # Heavy penalty if this looks like Table of Contents
            if "table of contents" in before or "table of contents" in after_low[:200]:
                score -= 8
            # TOC rows pack multiple Item headings close together
            item_mentions = len(re.findall(r"\bitem\s+\d+[a-z]?\b", after_low[:650]))
            if item_mentions >= 3:
                score -= 10
            # Dotted leaders or short line-by-line page numbers
            if "...." in after[:300] or re.search(r"\n\d{1,3}\n", after[:400]):
                score -= 5
            # Reward real prose: sentences with periods & substantial average line length
            sentence_count = len(re.findall(r"[a-z]{4,}[\.\?\!]\s+[A-Z]", after))
            score += min(sentence_count * 2, 12)
            # Reward later occurrence slightly (real body comes after TOC)
            if pos > 2500:
                score += 4

            candidates.append((score, pos))

    if not candidates:
        return ""

    candidates.sort(key=lambda x: x[0], reverse=True)
    best_start = candidates[0][1]
    return full_text[best_start:best_start + max_chars]


def _fetch_exhibit21_file(filing: dict) -> str:
    """
    Fetch the ACTUAL separate Exhibit 21 (Subsidiaries of the Registrant) document
    from the SEC EDGAR filing directory index.json (90%+ of US issuers file EX-21 separately).
    """
    cik_int = filing["cik"].lstrip("0")
    accession = filing["accession_number"]
    index_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession}/index.json"
    try:
        resp = requests.get(index_url, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return ""
        items = resp.json().get("directory", {}).get("item", [])
        ex21_doc = None
        for it in items:
            name = str(it.get("name", ""))
            nl = name.lower()
            if not (nl.endswith(".htm") or nl.endswith(".html") or nl.endswith(".txt")):
                continue
            if any(k in nl for k in ("ex21", "ex-21", "exhibit21", "ex_21", "21-1", "21_1", "subsidiar")):
                # Avoid tiny XML/index summary files
                if "index" not in nl and "summary" not in nl:
                    ex21_doc = name
                    break
        if not ex21_doc:
            return ""
        doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession}/{ex21_doc}"
        doc_resp = requests.get(doc_url, headers=HEADERS, timeout=12)
        if doc_resp.status_code != 200:
            return ""
        soup = BeautifulSoup(doc_resp.text[:500_000], "lxml")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return soup.get_text(separator="\n", strip=True)[:14000]
    except Exception:
        return ""


def search_sec_passages(ticker: str, focus_query: str, max_chars: int = 4500) -> dict:
    """
    Question-targeted SEC retrieval for Lex SEC (Orchestra):
    1. Searches cached full 10-K and 10-Q texts for the highest-relevance paragraphs
       matching the user's question / Director's sec_focus.
    2. Queries SEC EDGAR EFTS for recent 8-K / 10-Q filings mentioning those exact terms.
    Returns {"excerpts": str, "efts_sources": list[dict]}.
    """
    clean_ticker = (ticker or "").upper().strip()
    if not clean_ticker:
        return {"excerpts": "", "efts_sources": []}

    # Ensure cache is warm
    if clean_ticker not in _SEC_FULL_TEXT_CACHE:
        get_10k_sections(clean_ticker)

    stop = {
        "the", "and", "for", "with", "that", "this", "from", "what", "how", "are",
        "does", "will", "into", "over", "about", "their", "next", "months", "year",
        "company", "stock", "impact", "analysis", "most", "main", "key", "facing",
    }
    raw_terms = re.findall(r"[A-Za-z0-9\-\&]{3,}", focus_query or "")
    keywords: list[str] = []
    for t in raw_terms:
        tl = t.lower()
        if tl not in stop and tl != clean_ticker.lower() and tl not in keywords:
            keywords.append(tl)
    keywords = keywords[:10]

    chunks: list[str] = []
    cached_full = _SEC_FULL_TEXT_CACHE.get(clean_ticker)
    if cached_full and keywords:
        _, full_10k, full_10q = cached_full
        for label, body in (("10-Q Quarterly Filing", full_10q), ("10-K Annual Filing", full_10k)):
            if not body:
                continue
            paras = [p.strip() for p in re.split(r"\n{2,}|(?<=\.)\n", body) if len(p.strip()) >= 90]
            scored: list[tuple[int, str]] = []
            for p in paras:
                pl = p.lower()
                hits = sum(1 for kw in keywords if kw in pl)
                if hits == 0:
                    continue
                # Boost paragraphs containing concrete numbers / $ / %
                num_boost = 2 if re.search(r"(\$\d|\d+%|\bbillion\b|\bmillion\b)", pl) else 0
                scored.append((hits * 3 + num_boost, p[:950]))
            scored.sort(key=lambda x: x[0], reverse=True)
            if scored:
                top_txt = "\n\n".join(p for _, p in scored[:3])
                chunks.append(f"[{label} — Targeted Passages]\n{top_txt}")

    # Quick SEC EDGAR EFTS check for recent 8-K / 10-Q filings on this exact topic
    efts_sources: list[dict] = []
    cik = _get_cik(clean_ticker)
    if cik and keywords:
        efts_q = " ".join(keywords[:4])
        try:
            resp = requests.get(
                "https://efts.sec.gov/LATEST/search-index",
                params={"q": efts_q, "ciks": cik, "category": "custom", "forms": "8-K,10-Q,10-K"},
                headers=HEADERS,
                timeout=8,
            )
            if resp.status_code == 200:
                for hit in resp.json().get("hits", {}).get("hits", [])[:3]:
                    src = hit.get("_source", {})
                    form = src.get("form", "")
                    fdate = src.get("file_date", "")
                    adsh = (src.get("adsh") or "").replace("-", "")
                    hid = hit.get("_id", "")
                    doc = hid.split(":")[-1] if ":" in hid else ""
                    if adsh and doc:
                        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{adsh}/{doc}"
                        efts_sources.append({
                            "title": f"SEC {form} ({fdate}) — Relevant Filing",
                            "url": url,
                            "source": f"SEC EDGAR {form}",
                            "type": "Official Filing",
                            "badge": f"SEC {form}",
                        })
        except Exception:
            pass

    return {
        "excerpts": "\n\n---\n\n".join(chunks)[:max_chars],
        "efts_sources": efts_sources,
    }


def filter_exhibit21_subsidiaries(exhibit_text: str, parent_name: str) -> str:
    """
    Filter out repetitive geographic and legal shell companies (e.g. 'Tesla Motors Netherlands B.V.').
    Retains distinct acquisitions, brand names, and unique operating subsidiaries.
    """
    if not exhibit_text:
        return ""
    parent_clean = re.sub(r"[^a-zA-Z0-9]", "", parent_name).lower()
    shell_words = {
        "holdings", "holding", "services", "service", "international", "finance", "financing",
        "lease", "leasing", "sales", "operations", "energy", "capital", "insurance", "property",
        "management", "investments", "b.v.", "bv", "llc", "l.l.c.", "ltd", "gmbh", "pty",
        "inc", "inc.", "corp", "corp.", "co.", "co", "germany", "france", "uk", "china",
        "japan", "spain", "italy", "canada", "mexico", "australia", "netherlands", "delaware"
    }

    cleaned_lines = []
    seen = set()
    for line in exhibit_text.splitlines():
        line_str = line.strip(" -•*\t|")
        if not line_str or len(line_str) < 3 or len(line_str) > 85:
            continue
        line_clean = re.sub(r"[^a-zA-Z0-9\s]", "", line_str).lower()
        tokens = line_clean.split()
        if not tokens:
            continue

        # If it's just parent name + shell words, discard
        meaningful_tokens = [t for t in tokens if t not in shell_words and t != parent_clean]
        if parent_clean in line_clean and len(meaningful_tokens) <= 1:
            continue

        if line_str.lower() not in seen:
            seen.add(line_str.lower())
            cleaned_lines.append(line_str)

    return "\n".join(cleaned_lines[:45])


def extract_strategic_investments(full_text: str) -> str:
    """
    Extract paragraphs describing minority investments, equity method investments,
    and strategic partnerships from 10-K / 10-Q (e.g. OpenAI, Rivian, Anthropic, xAI).
    """
    patterns = [
        r"(?:strategic|equity\s+method|non\-marketable|marketable\s+equity)\s+investments[^\.\n]*\.[^\n]{40,1200}",
        r"(?:investments?\s+in\s+unconsolidated|equity\s+securities|strategic\s+partnerships?)[^\.\n]*\.[^\n]{40,1200}",
    ]
    matches = []
    for pat in patterns:
        for m in re.finditer(pat, full_text, re.IGNORECASE):
            matches.append(m.group(0).strip())
            if len(matches) >= 3:
                break
        if len(matches) >= 3:
            break
    return "\n\n".join(matches)


def get_10k_sections(ticker: str, force_refresh: bool = False) -> dict:
    """
    Fetch comprehensive SEC filing bundle (cached in RAM for 6 hours):
    - 10-K: Item 1 (Business), Item 1A (Risk Factors), Item 7 (MD&A), Real Exhibit 21 (Subsidiaries).
    - Latest 10-Q: Item 2 (MD&A with latest quarterly segment table).
    - Preserves Markdown tables and extracts strategic investment footnotes.
    """
    clean_ticker = (ticker or "").upper().strip()
    now = time.time()
    if not force_refresh and clean_ticker in _SEC_SECTIONS_CACHE:
        ts, cached_bundle = _SEC_SECTIONS_CACHE[clean_ticker]
        if (now - ts) < _SEC_CACHE_TTL:
            return cached_bundle

    _ensure_ticker_registry()
    cik = _get_cik(clean_ticker)
    if not cik:
        return {"error": f"CIK not found for ticker {clean_ticker}", "item1": "", "item1a": "", "item7": "", "exhibit21": ""}

    filings_10k = _get_recent_filings(cik, "10-K", count=1)
    filings_10q = _get_recent_filings(cik, "10-Q", count=1)

    if not filings_10k and not filings_10q:
        return {"error": "No 10-K or 10-Q filing found", "item1": "", "item1a": "", "item7": "", "exhibit21": ""}

    filing_10k = filings_10k[0] if filings_10k else filings_10q[0]

    try:
        full_text_10k = _fetch_filing_document(filing_10k)
    except Exception as e:
        return {"error": f"Failed to fetch filing: {str(e)}", "item1": "", "item1a": "", "item7": "", "exhibit21": ""}

    # Extract Item 1 - Business / Competition (TOC-aware)
    item1_patterns = [
        r"(?:ITEM|Item)\s*1[\.\s]*[\-–—]?\s*(?:Business|BUSINESS)",
        r"(?:PART|Part)\s*I\s*[\.\s]*(?:ITEM|Item)\s*1\b(?![\dA])",
        r"(?:ITEM|Item)\s*1\b(?![\dA])",
    ]
    item1 = _extract_section(full_text_10k, item1_patterns, max_chars=16000)

    # Extract Item 1A - Risk Factors (TOC-aware — goldmine for regulatory/competitive/moat risk)
    item1a_patterns = [
        r"(?:ITEM|Item)\s*1A[\.\s]*[\-–—]?\s*(?:Risk\s+Factors|RISK\s+FACTORS)",
        r"(?:ITEM|Item)\s*1A\b",
    ]
    item1a = _extract_section(full_text_10k, item1a_patterns, max_chars=16000)

    # Extract Item 7 - MD&A (TOC-aware)
    item7_patterns = [
        r"(?:ITEM|Item)\s*7[\.\s]*[\-–—]?\s*(?:Management|MANAGEMENT)",
        r"(?:ITEM|Item)\s*7\b(?![\dA])",
    ]
    item7 = _extract_section(full_text_10k, item7_patterns, max_chars=18000)

    # Fetch REAL separate Exhibit 21 file from filing directory; fall back to inline 10-K search
    exhibit21_raw = _fetch_exhibit21_file(filing_10k)
    if not exhibit21_raw:
        exhibit21_patterns = [
            r"(?:Exhibit|EXHIBIT)\s*21",
            r"(?:SUBSIDIARIES|Subsidiaries)\s*(?:of|OF)",
            r"(?:LIST|List)\s*(?:of|OF)\s*(?:SUBSIDIARIES|Subsidiaries)",
        ]
        exhibit21_raw = _extract_section(full_text_10k, exhibit21_patterns, max_chars=12000)
    exhibit21_filtered = filter_exhibit21_subsidiaries(exhibit21_raw, clean_ticker)

    # Extract strategic investments paragraphs
    strategic_investments = extract_strategic_investments(full_text_10k)

    # Check and fetch latest 10-Q (Quarterly report)
    quarter_info = {}
    full_text_10q = ""
    if filings_10q:
        f_10q = filings_10q[0]
        try:
            full_text_10q = _fetch_filing_document(f_10q)
            mda_patterns_10q = [
                r"(?:ITEM|Item)\s*2[\.\s]*[\-–—]?\s*(?:Management|MANAGEMENT)",
                r"(?:ITEM|Item)\s*2\b(?![\d])",
            ]
            mda_10q = _extract_section(full_text_10q, mda_patterns_10q, max_chars=15000)
            strategic_10q = extract_strategic_investments(full_text_10q)
            quarter_info = {
                "has_10q": True,
                "quarter_date": f_10q["filing_date"],
                "quarter_mda": mda_10q[:15000] if mda_10q else "",
                "quarter_url": f"https://www.sec.gov/ix?doc=/Archives/edgar/data/{cik.lstrip('0')}/{f_10q['accession_number']}/{f_10q['primary_document']}",
                "is_newer": f_10q["filing_date"] > filing_10k["filing_date"],
                "strategic_10q": strategic_10q,
            }
        except Exception as e:
            print(f"Error fetching 10-Q for {clean_ticker}: {e}")

    cik_raw = filing_10k["cik"]
    accession = filing_10k["accession_number"]
    primary_doc = filing_10k["primary_document"]
    filing_url = f"https://www.sec.gov/ix?doc=/Archives/edgar/data/{cik_raw.lstrip('0')}/{accession}/{primary_doc}"
    browse_url = f"https://www.sec.gov/edgar/browse/?CIK={cik_raw}"

    bundle = {
        "cik": cik_raw,
        "filing_date": filing_10k["filing_date"],
        "form": filing_10k["form"],
        "filing_url": filing_url,
        "browse_url": browse_url,
        "item1": item1[:16000] if item1 else "",
        "item1a": item1a[:16000] if item1a else "",
        "item7": item7[:18000] if item7 else "",
        "exhibit21": exhibit21_raw[:12000] if exhibit21_raw else "",
        "exhibit21_filtered": exhibit21_filtered,
        "strategic_investments": strategic_investments,
        "quarter": quarter_info,
    }
    _SEC_SECTIONS_CACHE[clean_ticker] = (now, bundle)
    _SEC_FULL_TEXT_CACHE[clean_ticker] = (now, full_text_10k[:400_000], full_text_10q[:250_000])
    return bundle


def get_10q_mda(ticker: str) -> dict:
    """Fetch MD&A section from the most recent 10-Q filing."""
    cik = _get_cik(ticker)
    if not cik:
        return {"error": f"CIK not found for ticker {ticker}", "mda": ""}

    filings = _get_recent_filings(cik, "10-Q", count=1)
    if not filings:
        return {"error": "No 10-Q filing found", "mda": ""}

    filing = filings[0]
    try:
        full_text = _fetch_filing_document(filing)
    except Exception as e:
        return {"error": f"Failed to fetch 10-Q: {str(e)}", "mda": ""}

    mda_patterns = [
        r"(?:ITEM|Item)\s*2[\.\s]*[\-–—]?\s*(?:Management|MANAGEMENT)",
        r"(?:ITEM|Item)\s*2\b(?![\d])",
    ]
    mda = _extract_section(full_text, mda_patterns, max_chars=15000)

    cik_raw = filing["cik"]
    accession = filing["accession_number"]
    primary_doc = filing["primary_document"]
    filing_url = f"https://www.sec.gov/ix?doc=/Archives/edgar/data/{cik_raw.lstrip('0')}/{accession}/{primary_doc}"
    browse_url = f"https://www.sec.gov/edgar/browse/?CIK={cik_raw}"

    return {
        "cik": cik_raw,
        "filing_date": filing["filing_date"],
        "form": "10-Q",
        "filing_url": filing_url,
        "browse_url": browse_url,
        "mda": mda[:15000] if mda else "",
    }
