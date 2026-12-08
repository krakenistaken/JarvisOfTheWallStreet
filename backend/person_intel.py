"""
Deep Multi-Source Executive Intelligence Engine (backend/person_intel.py).
Builds rich, institutional-grade executive dossiers by combining:
1. Full Wikipedia article extracts (exact person verification, not 1-line search snippets)
2. Official SEC EDGAR DEF 14A (Annual Proxy Statement) executive & board biographies
3. Live financial press (Bloomberg, Reuters, CNBC, WSJ, Forbes via Google News RSS)
4. Scraped authoritative web bio pages (company leadership pages, investor relations, etc.)
5. Structured LLM dossier synthesis with 60-minute RAM cache.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
import time
import warnings
from typing import Any

import httpx
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

from config import SEC_USER_AGENT
from llm_client import generate_json
from sec_fetcher import _get_cik
from web_search import search_google_news

_WIKI_HEADERS = {
    "User-Agent": "JarvisWallStreet/2.0 (contact@jarviswallstreet.com)",
    "Accept": "application/json",
}
_SEC_HEADERS = {
    "User-Agent": SEC_USER_AGENT,
    "Accept-Encoding": "gzip, deflate",
    "Accept": "text/html,application/xhtml+xml,application/json",
}
_BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# RAM caches
# _DEF14A_CACHE: { ticker: (ts, filing_url, filing_date, plain_text) }
_DEF14A_CACHE: dict[str, tuple[float, str, str, str]] = {}
_DEF14A_TTL = 21600.0  # 6 hours

# _PERSON_CACHE: { cache_key: (ts, dossier_dict) }
_PERSON_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_PERSON_TTL = 3600.0  # 60 minutes

_PAYWALL_DOMAINS = (
    "wsj.com",
    "ft.com",
    "barrons.com",
    "bloomberg.com",
    "nytimes.com",
    "economist.com",
    "seekingalpha.com",
    "linkedin.com",
)


def _normalize_text(text: str) -> str:
    if not text:
        return ""
    return (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u00a0", " ")
    )


def _name_tokens(name: str) -> list[str]:
    norm = _normalize_text(name)
    # Keep internal apostrophes like O'Toole intact while removing punctuation
    raw_words = re.findall(r"[A-Za-z][A-Za-z'-]*", norm)
    suffixes = {"jr", "sr", "ii", "iii", "iv", "phd", "md", "cpa", "esq"}
    return [w.lower() for w in raw_words if len(w) >= 2 and w.lower().rstrip(".") not in suffixes]


def _name_variants(name: str) -> list[str]:
    """
    Generate smart lookup variants for SEC Form 4 legal names & multi-part names.
    Examples:
      'John Kent Walker'      -> ['John Kent Walker', 'Kent Walker', 'John Walker']
      'Amie Thuener O\'Toole' -> ['Amie Thuener O\'Toole', 'Amie Thuener', 'Amie O\'Toole']
      'John L. Hennessy'      -> ['John L. Hennessy', 'John Hennessy']
    """
    norm = _normalize_text(name).strip()
    if not norm:
        return []
    words = [w for w in re.split(r"\s+", norm) if w]
    # Remove single-letter initials like "L." for clean variants
    non_initials = [w for w in words if len(re.sub(r"[^A-Za-z]", "", w)) >= 2]
    variants: list[str] = [norm]

    def _add(v: str) -> None:
        v = v.strip()
        if v and v.lower() not in {x.lower() for x in variants}:
            variants.append(v)

    if len(non_initials) >= 3:
        # Middle + Last (crucial for SEC legal names like "John Kent Walker" -> "Kent Walker")
        _add(f"{non_initials[1]} {non_initials[-1]}")
        # First + Middle (maiden/prior name like "Amie Thuener O'Toole" -> "Amie Thuener")
        _add(f"{non_initials[0]} {non_initials[1]}")
        # First + Last
        _add(f"{non_initials[0]} {non_initials[-1]}")
    elif len(non_initials) == 2:
        _add(f"{non_initials[0]} {non_initials[1]}")

    return variants


def _company_keywords(company_name: str) -> list[str]:
    stop = {"inc", "corp", "corporation", "co", "ltd", "llc", "plc", "holdings", "group", "the", "company", "class"}
    clean = re.sub(r"[^a-zA-Z0-9\s]", " ", company_name or "").lower()
    return [t for t in clean.split() if len(t) >= 3 and t not in stop]


# ─── SOURCE 1: FULL WIKIPEDIA BIOGRAPHY ───────────────────────────────────────
def _fetch_wikipedia_bio_sync(person_name: str, company_name: str) -> dict[str, Any] | None:
    """
    Search Wikipedia for the executive (including middle+last & first+middle variants)
    and fetch the FULL plain-text article extract (up to 4,500 chars), verifying that
    the article matches the person and business context.
    """
    variants = _name_variants(person_name)
    if not variants:
        return None
    comp_kws = _company_keywords(company_name)
    short_company = " ".join(comp_kws[:2]) or company_name

    # Build targeted search queries across primary & key name variants
    queries: list[str] = []
    for v in variants[:3]:
        queries.append(f'"{v}" {short_company}')
    queries.append(variants[0])
    if len(variants) > 1:
        queries.append(variants[1])

    candidate_titles: list[str] = []
    seen_titles: set[str] = set()

    for q in queries:
        try:
            resp = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": q,
                    "format": "json",
                    "srlimit": 4,
                },
                headers=_WIKI_HEADERS,
                timeout=8,
            )
            if resp.status_code != 200:
                continue
            for item in resp.json().get("query", {}).get("search", []):
                t = item.get("title", "")
                if t and t not in seen_titles:
                    seen_titles.add(t)
                    candidate_titles.append(t)
        except Exception as e:
            print(f"[person_intel] Wikipedia search error: {e}")

    variant_lowers = [v.lower() for v in variants]

    def _score_title(t: str) -> int:
        tl = _normalize_text(t).lower()
        # Strip disambiguation suffix like "(lawyer)" or "(executive)"
        base_tl = re.sub(r"\s*\([^)]*\)$", "", tl).strip()
        score = 0
        if base_tl in variant_lowers:
            score += 14
        for v in variant_lowers:
            vtoks = _name_tokens(v)
            if len(vtoks) >= 2 and all(tok in tl for tok in vtoks):
                score = max(score, 9)
        if any(bad in tl for bad in ("disambiguation", "list of", "history of")):
            score -= 12
        return score

    candidate_titles.sort(key=_score_title, reverse=True)

    for title in candidate_titles[:4]:
        if _score_title(title) < 6:
            continue
        try:
            resp = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "prop": "extracts|info",
                    "inprop": "url",
                    "explaintext": 1,
                    "exsectionformat": "plain",
                    "titles": title,
                    "redirects": 1,
                    "format": "json",
                },
                headers=_WIKI_HEADERS,
                timeout=10,
            )
            if resp.status_code != 200:
                continue
            pages = resp.json().get("query", {}).get("pages", {})
            for page in pages.values():
                if page.get("missing"):
                    continue
                extract = _normalize_text((page.get("extract") or "").strip())
                fullurl = page.get("fullurl") or f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
                if len(extract) < 120:
                    continue
                ext_lower = extract.lower()
                biz_words = (
                    "ceo", "chief", "executive", "director", "board", "president",
                    "founder", "officer", "counsel", "vice president", "business", "chair",
                )
                has_comp = any(kw in ext_lower for kw in comp_kws)
                has_biz = any(bw in ext_lower for bw in biz_words)
                # Require company mention OR exact variant title + corporate/executive context
                base_page = re.sub(r"\s*\([^)]*\)$", "", _normalize_text(page.get("title", title)).lower()).strip()
                if has_comp or (base_page in variant_lowers and has_biz):
                    return {
                        "title": f"Wikipedia: {page.get('title', title)}",
                        "url": fullurl,
                        "extract": extract[:4500],
                        "source": "Wikipedia",
                    }
        except Exception as e:
            print(f"[person_intel] Wikipedia extract error for {title}: {e}")

    return None


# ─── SOURCE 2: OFFICIAL SEC EDGAR DEF 14A PROXY STATEMENT BIO ─────────────────
def _load_company_def14a_sync(ticker: str) -> tuple[str, str, str] | None:
    """
    Download and cache the plain text of a US public company's latest DEF 14A
    (Annual Proxy Statement) from SEC EDGAR.
    Returns (filing_url, filing_date, plain_text).
    """
    clean_ticker = (ticker or "").upper().strip()
    if not clean_ticker:
        return None

    now = time.time()
    if clean_ticker in _DEF14A_CACHE:
        ts, url, fdate, text = _DEF14A_CACHE[clean_ticker]
        if (now - ts) < _DEF14A_TTL:
            return url, fdate, text

    cik = _get_cik(clean_ticker)
    if not cik:
        return None

    try:
        sub_url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        resp = requests.get(sub_url, headers=_SEC_HEADERS, timeout=10)
        if resp.status_code != 200:
            return None
        recent = resp.json().get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        accessions = recent.get("accessionNumber", [])
        primary_docs = recent.get("primaryDocument", [])
        filing_dates = recent.get("filingDate", [])

        # Look for DEF 14A first, then 10-K as secondary fallback
        target_idx = None
        for form_wanted in ("DEF 14A", "10-K"):
            for i, f in enumerate(forms):
                if f == form_wanted:
                    target_idx = i
                    break
            if target_idx is not None:
                break

        if target_idx is None:
            return None

        acc_no_dash = accessions[target_idx].replace("-", "")
        cik_int = str(int(cik))
        doc = primary_docs[target_idx]
        fdate = filing_dates[target_idx] if target_idx < len(filing_dates) else ""
        filing_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_no_dash}/{doc}"

        doc_resp = requests.get(filing_url, headers=_SEC_HEADERS, timeout=15)
        if doc_resp.status_code != 200:
            return None

        # Strip HTML cleanly (cap raw HTML parse to 3.5MB for speed)
        raw_html = doc_resp.text[:3_500_000]
        soup = BeautifulSoup(raw_html, "lxml")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        plain = _normalize_text(re.sub(r"\s+", " ", soup.get_text(" ")).strip())

        _DEF14A_CACHE[clean_ticker] = (now, filing_url, fdate, plain)
        return filing_url, fdate, plain
    except Exception as e:
        print(f"[person_intel] SEC DEF 14A fetch error for {clean_ticker}: {e}")
        return None


def _extract_sec_bio_snippets(person_name: str, plain_text: str) -> str:
    """Find the richest biographical paragraphs mentioning any variant of person_name in an SEC filing."""
    if not plain_text or not person_name:
        return ""

    norm_text = _normalize_text(plain_text)
    variants = _name_variants(person_name)
    patterns: list[str] = []
    for v in variants:
        patterns.append(re.escape(v))
    tokens = _name_tokens(person_name)
    if len(tokens) >= 2:
        patterns.append(rf"{re.escape(tokens[0])}\s+(?:[A-Z]\.?\s+)?{re.escape(tokens[-1])}")

    bio_indicators = (
        "served as", "has been", "joined", "prior to", "before joining", "holds a",
        "degree", "university", "bachelor", "master", "mba", "ph.d", "director since",
        "age ", "years old", "chief ", "vice president", "officer", "committee", "board of",
        "resignation", "appointed", "elected", "directorship", "experience",
    )

    scored_windows: list[tuple[int, str]] = []
    seen_pos: list[int] = []

    for pat in patterns:
        for m in re.finditer(pat, norm_text, flags=re.IGNORECASE):
            pos = m.start()
            if any(abs(pos - p) < 700 for p in seen_pos):
                continue
            seen_pos.append(pos)
            start = max(0, pos - 240)
            end = min(len(norm_text), pos + 1500)
            window = norm_text[start:end].strip()
            wl = window.lower()
            score = sum(2 for kw in bio_indicators if kw in wl)
            if "table of contents" in wl[:120]:
                score -= 3
            scored_windows.append((score, window))
            if len(scored_windows) >= 12:
                break
        if scored_windows:
            break

    if not scored_windows:
        return ""

    scored_windows.sort(key=lambda x: x[0], reverse=True)
    top_chunks = [w for score, w in scored_windows[:3] if score >= 2] or [scored_windows[0][1]]
    return "\n---\n".join(top_chunks)[:3800]


def _fetch_sec_proxy_bio_sync(ticker: str, person_name: str) -> dict[str, Any] | None:
    loaded = _load_company_def14a_sync(ticker)
    if not loaded:
        return None
    filing_url, filing_date, plain_text = loaded
    excerpt = _extract_sec_bio_snippets(person_name, plain_text)
    if not excerpt:
        return None
    return {
        "title": f"SEC EDGAR Proxy Statement ({filing_date or 'Latest'})",
        "url": filing_url,
        "excerpt": excerpt,
        "source": "SEC EDGAR DEF 14A",
        "type": "official",
    }


# ─── SOURCE 2B: SEC EDGAR EFTS FULL-TEXT SEARCH (8-K ITEM 5.02 & CROSS-COMPANY BOARDS) ─
def _fetch_sec_efts_bios_sync(
    ticker: str,
    person_name: str,
    company_name: str,
    exclude_url: str = "",
) -> list[dict[str, Any]]:
    """
    Search SEC EDGAR's official EFTS full-text index for:
    1. Target company's 8-K Item 5.02 filings (appointments, departures, officer bios)
    2. Cross-company DEF 14A & 8-K Item 5.02 filings (revealing other public board seats,
       prior/next executive roles, and statutory biographies when absent from target's DEF 14A).
    """
    variants = _name_variants(person_name)
    if not variants:
        return []

    cik = _get_cik((ticker or "").upper().strip()) if ticker else None
    comp_kws = _company_keywords(company_name)

    # Pick the best search phrase (prefer full name + 2-word distinct variant)
    search_terms = [variants[0]]
    if len(variants) > 1:
        search_terms.append(variants[1])

    candidates: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    def _query_efts(q: str, extra_params: dict[str, str], priority_boost: int = 0) -> None:
        try:
            params = {"q": q, "category": "custom", "forms": "8-K,DEF 14A"}
            params.update(extra_params)
            resp = requests.get(
                "https://efts.sec.gov/LATEST/search-index",
                params=params,
                headers=_SEC_HEADERS,
                timeout=9,
            )
            if resp.status_code != 200:
                return
            for hit in resp.json().get("hits", {}).get("hits", [])[:8]:
                hid = hit.get("_id", "")
                if not hid or hid in seen_ids:
                    continue
                src = hit.get("_source", {})
                items = src.get("items") or []
                form = src.get("form", "")
                fdate = src.get("file_date", "")
                ciks = src.get("ciks") or []
                adsh = (src.get("adsh") or "").replace("-", "")
                doc = hid.split(":")[-1] if ":" in hid else ""
                if not ciks or not adsh or not doc:
                    continue
                doc_url = f"https://www.sec.gov/Archives/edgar/data/{int(ciks[0])}/{adsh}/{doc}"
                if exclude_url and doc_url == exclude_url:
                    continue
                # Score filing value: 8-K Item 5.02 and DEF 14A are goldmines
                score = priority_boost
                if form == "8-K" and "5.02" in items:
                    score += 12
                elif form == "DEF 14A":
                    score += 10
                elif form == "8-K":
                    score += 2
                else:
                    continue
                # Recent filings slightly preferred
                if fdate >= "2024":
                    score += 3
                elif fdate >= "2021":
                    score += 1

                seen_ids.add(hid)
                disp = (src.get("display_names") or [""])[0]
                candidates.append({
                    "score": score,
                    "form": form,
                    "file_date": fdate,
                    "items": items,
                    "entity": re.sub(r"\s*\(CIK.*?\)", "", disp).strip(),
                    "url": doc_url,
                    "is_target_cik": bool(cik and any(c.zfill(10) == cik.zfill(10) for c in ciks)),
                })
        except Exception as e:
            print(f"[person_intel] SEC EFTS query error ({q}): {e}")

    # 1. Target company 8-K / DEF 14A search
    if cik:
        for term in search_terms[:2]:
            _query_efts(f'"{term}"', {"ciks": cik}, priority_boost=4)

    # 2. Cross-company 8-K Item 5.02 & DEF 14A search (requires full or 2-word exact name)
    for term in search_terms[:2]:
        if len(_name_tokens(term)) >= 2:
            _query_efts(f'"{term}"', {}, priority_boost=0)

    if not candidates:
        return []

    # Sort highest-value first; keep diversity across entities
    candidates.sort(key=lambda c: (c["score"], c["file_date"]), reverse=True)

    results: list[dict[str, Any]] = []
    seen_entities: set[str] = set()

    for cand in candidates[:8]:
        if len(results) >= 2:
            break
        # Don't pull two filings from the exact same external entity unless one is 5.02
        ent_key = f"{cand['entity']}|{cand['form']}"
        if ent_key in seen_entities:
            continue
        try:
            doc_resp = requests.get(cand["url"], headers=_SEC_HEADERS, timeout=10)
            if doc_resp.status_code != 200:
                continue
            soup = BeautifulSoup(doc_resp.text[:1_800_000], "lxml")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            plain = _normalize_text(re.sub(r"\s+", " ", soup.get_text(" ")).strip())
            excerpt = _extract_sec_bio_snippets(person_name, plain)
            if not excerpt or len(excerpt) < 100:
                continue
            ex_low = excerpt.lower()
            # Identity safeguard for cross-company filings:
            # Accept if it's the target CIK, OR mentions target company, OR is an exact 3-token name / 5.02 bio match
            if not cand["is_target_cik"]:
                mentions_target = any(kw in ex_low for kw in comp_kws)
                has_bio_depth = sum(
                    1 for kw in ("served as", "joined", "prior to", "university", "bachelor", "master", "appointed", "chief", "director", "vice president", "controller")
                    if kw in ex_low
                ) >= 2
                # For short 2-word names on another company, require target company mention to avoid namesake collision
                if not mentions_target and not (len(_name_tokens(person_name)) >= 3 and has_bio_depth):
                    continue

            seen_entities.add(ent_key)
            item_tag = " (Item 5.02)" if "5.02" in (cand.get("items") or []) else ""
            entity_label = cand["entity"] or company_name
            results.append({
                "title": f"SEC {cand['form']}{item_tag} — {entity_label} ({cand['file_date']})",
                "url": cand["url"],
                "excerpt": excerpt[:2200],
                "source": f"SEC EDGAR {cand['form']}",
                "type": "official",
            })
        except Exception:
            continue

    return results


# ─── SOURCE 3: FINANCIAL PRESS + SCRAPED WEB PROFILES ─────────────────────────
def _fetch_press_and_web_sync(person_name: str, company_name: str, person_title: str = "") -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Gather targeted financial journalism (Bloomberg, Reuters, CNBC, Forbes, etc.)
    and web biography URLs via Google News RSS + DuckDuckGo (using smart name variants).
    """
    news_items: list[dict[str, Any]] = []
    web_items: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    variants = _name_variants(person_name)
    short_comp = " ".join(_company_keywords(company_name)[:2]) or company_name
    if len(variants) >= 2:
        name_expr = f'("{variants[0]}" OR "{variants[1]}")'
    else:
        name_expr = f'"{variants[0] if variants else person_name}"'

    queries_news = [
        f'{name_expr} "{short_comp}"',
        f'{name_expr} "{short_comp}" Bloomberg OR Reuters OR CNBC OR Forbes OR WSJ',
    ]
    for q in queries_news:
        try:
            hits = search_google_news(q, max_results=5, lang="en")
            for h in hits:
                u = h.get("url") or h.get("href")
                if u and u not in seen_urls:
                    seen_urls.add(u)
                    news_items.append(h)
        except Exception:
            continue

    # DuckDuckGo targeted biography & leadership page search (gracefully skipped on ratelimit)
    try:
        from duckduckgo_search import DDGS

        primary_v = variants[1] if len(variants) >= 2 and len(_name_tokens(person_name)) >= 3 else person_name
        ddg_queries = [
            f'"{primary_v}" "{short_comp}" biography executive leadership',
        ]
        with DDGS() as ddgs:
            for dq in ddg_queries:
                try:
                    results = list(ddgs.text(dq, max_results=5))
                    for r in results:
                        u = r.get("href") or r.get("url")
                        body = r.get("body", "")
                        if u and u not in seen_urls and "Ratelimit" not in body:
                            seen_urls.add(u)
                            web_items.append({
                                "title": r.get("title", ""),
                                "url": u,
                                "href": u,
                                "body": body,
                                "source": _domain_label(u),
                                "type": "web",
                            })
                except Exception:
                    continue
    except Exception as e:
        print(f"[person_intel] DDGS search skipped: {e}")

    return news_items[:8], web_items[:8]


def _domain_label(url: str) -> str:
    try:
        from urllib.parse import urlparse

        host = urlparse(url).netloc.lower().replace("www.", "")
        return host or "Web Source"
    except Exception:
        return "Web Source"


async def _scrape_public_bio_pages(web_items: list[dict[str, Any]], person_name: str) -> list[dict[str, str]]:
    """
    Actively fetch and extract clean biographical paragraphs from up to 3 non-paywalled
    web pages (company leadership pages, Yahoo Finance, Forbes, official bios, etc.).
    """
    candidates = []
    for item in web_items:
        u = (item.get("url") or "").lower()
        if not u.startswith("http"):
            continue
        if any(pw in u for pw in _PAYWALL_DOMAINS):
            continue
        if "wikipedia.org" in u:
            continue  # Already fetched via Wikipedia API
        candidates.append(item)
        if len(candidates) >= 3:
            break

    if not candidates:
        return []

    last_name = (_name_tokens(person_name) or [""])[-1]

    async def _fetch_one(client: httpx.AsyncClient, item: dict[str, Any]) -> dict[str, str] | None:
        url = item["url"]
        try:
            resp = await client.get(url, headers=_BROWSER_HEADERS, follow_redirects=True)
            if resp.status_code != 200 or "text/html" not in resp.headers.get("content-type", "").lower():
                return None
            soup = BeautifulSoup(resp.text[:400_000], "html.parser")
            for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
                tag.decompose()
            paras = [
                re.sub(r"\s+", " ", p.get_text(" ")).strip()
                for p in soup.find_all("p")
                if len(p.get_text().strip()) >= 45
            ]
            # Prioritize paragraphs mentioning the executive's last name
            relevant = [p for p in paras if last_name and last_name in p.lower()]
            chosen = relevant[:8] if relevant else paras[:6]
            text = " ".join(chosen)[:1800]
            if len(text) < 100:
                return None
            return {
                "title": item.get("title") or _domain_label(url),
                "url": url,
                "source": _domain_label(url),
                "text": text,
            }
        except Exception:
            return None

    async with httpx.AsyncClient(timeout=httpx.Timeout(7.0, connect=4.0)) as client:
        results = await asyncio.gather(*[_fetch_one(client, it) for it in candidates], return_exceptions=True)

    return [r for r in results if isinstance(r, dict)]


# ─── MAIN DOSSIER BUILDER ──────────────────────────────────────────────────────
async def build_person_dossier(
    person_name: str,
    company_name: str,
    person_title: str = "",
    ticker: str = "",
    force_refresh: bool = False,
) -> dict[str, Any]:
    """
    Build a rich, verified executive dossier combining Wikipedia, SEC EDGAR DEF 14A,
    scraped web bios, and live financial press. Cached in RAM for 60 minutes.
    """
    clean_name = (person_name or "").strip()
    clean_company = (company_name or "").strip()
    clean_ticker = (ticker or "").upper().strip()

    cache_key = hashlib.md5(
        f"{clean_name.lower()}|{clean_company.lower()}|{clean_ticker}".encode("utf-8")
    ).hexdigest()

    if not force_refresh and cache_key in _PERSON_CACHE:
        ts, cached_payload = _PERSON_CACHE[cache_key]
        if (time.time() - ts) < _PERSON_TTL:
            copy_payload = dict(cached_payload)
            if isinstance(copy_payload.get("person_intel"), dict):
                copy_payload["person_intel"] = {**copy_payload["person_intel"], "is_cached": True}
            return copy_payload

    # Run Wikipedia, SEC DEF 14A, SEC EFTS (8-K 5.02 & cross-company filings), and Press/Web in parallel
    wiki_task = asyncio.to_thread(_fetch_wikipedia_bio_sync, clean_name, clean_company)
    sec_task = asyncio.to_thread(_fetch_sec_proxy_bio_sync, clean_ticker, clean_name)
    efts_task = asyncio.to_thread(_fetch_sec_efts_bios_sync, clean_ticker, clean_name, clean_company)
    press_web_task = asyncio.to_thread(_fetch_press_and_web_sync, clean_name, clean_company, person_title)

    wiki_res, sec_res, efts_res, press_web_res = await asyncio.gather(
        wiki_task, sec_task, efts_task, press_web_task, return_exceptions=True
    )

    wiki_data = wiki_res if isinstance(wiki_res, dict) else None
    sec_data = sec_res if isinstance(sec_res, dict) else None
    efts_list = efts_res if isinstance(efts_res, list) else []
    # Deduplicate any EFTS filing already returned by primary DEF 14A
    if sec_data:
        efts_list = [e for e in efts_list if e.get("url") != sec_data.get("url")]
    news_items, web_items = press_web_res if isinstance(press_web_res, tuple) else ([], [])

    # Actively scrape top public bio web pages for fuller text
    scraped_pages = await _scrape_public_bio_pages(web_items, clean_name)

    # Assemble rich structured evidence block for LLM
    evidence_sections: list[str] = []
    data_sources_used: list[str] = []

    if sec_data:
        data_sources_used.append("SEC EDGAR DEF 14A")
        evidence_sections.append(
            f"=== OFFICIAL SEC EDGAR PROXY STATEMENT ({sec_data['title']}) ===\n{sec_data['excerpt']}"
        )

    if efts_list:
        if "SEC EDGAR Filings (8-K / Proxy)" not in data_sources_used:
            data_sources_used.append("SEC EDGAR Filings")
        for ef in efts_list:
            evidence_sections.append(
                f"=== OFFICIAL SEC EDGAR FILING ({ef['title']}) ===\n{ef['excerpt']}"
            )

    if wiki_data:
        data_sources_used.append("Wikipedia")
        evidence_sections.append(
            f"=== WIKIPEDIA BIOGRAPHY ({wiki_data['title']}) ===\n{wiki_data['extract']}"
        )

    if scraped_pages:
        data_sources_used.append("Official / Web Profiles")
        for sp in scraped_pages:
            evidence_sections.append(
                f"=== WEB PROFILE ({sp['source']} — {sp['title']}) ===\n{sp['text']}"
            )

    if web_items:
        snippets = "\n".join(
            f"- [{w.get('source', 'Web')}] {w.get('title', '')}: {w.get('body', '')}"
            for w in web_items[:6]
        )
        evidence_sections.append(f"=== WEB SEARCH SNIPPETS ===\n{snippets}")

    if news_items:
        data_sources_used.append("Financial Press")
        headlines = "\n".join(
            f"- [{n.get('source', 'Press')}] {n.get('title', '')} ({n.get('published', '')})"
            for n in news_items[:8]
        )
        evidence_sections.append(f"=== RECENT FINANCIAL PRESS (Bloomberg/Reuters/News) ===\n{headlines}")

    full_evidence = "\n\n".join(evidence_sections) if evidence_sections else "No external records retrieved."

    prompt = f"""Executive: {clean_name}
Company: {clean_company} ({clean_ticker or 'Public Company'})
Title: {person_title or 'Executive / Board Member'}

VERIFIED MULTI-SOURCE EVIDENCE:
{full_evidence[:11000]}

TASK: Build a comprehensive, institutional-grade Wall Street Executive Dossier in English using the verified evidence above.
Extract every concrete detail available: career history, prior employers & roles, tenure at {clean_company}, academic degrees & universities, other corporate boards or committees, notable achievements, and recent press developments.
Do NOT invent facts not supported by the evidence, and do NOT give a lazy generic refusal when substantive facts exist in the SEC filing, Wikipedia, or press excerpts above.

Return strictly this JSON structure:
{{
  "name": "{clean_name}",
  "title": "{person_title}",
  "company": "{clean_company}",
  "biography": "Comprehensive 4-6 sentence executive biography covering career trajectory, tenure, and leadership impact.",
  "current_role": "Exact current role, start year/tenure if known, and scope of responsibilities.",
  "education": "Degrees, universities, and academic background (or 'Not disclosed in available filings' if absent).",
  "career_timeline": [
    {{
      "period": "e.g. 2015–Present or Prior",
      "role": "Role / Title",
      "organization": "Company / Institution"
    }}
  ],
  "board_and_affiliations": ["Board seat or organization 1", "Committee or affiliation 2"],
  "notable_achievements": ["Concrete milestone or achievement 1", "Concrete milestone 2", "Concrete milestone 3"],
  "recent_news": "2-3 sentence summary of recent press coverage, strategic announcements, or leadership moves.",
  "governance_assessment": "1-2 sentence investor takeaway on executive track record and governance relevance.",
  "source_quality": "High" | "Medium" | "Low",
  "confidence": "High" | "Medium" | "Low"
}}"""

    system = (
        "You are a senior Wall Street corporate governance and executive intelligence analyst. "
        "Synthesize SEC DEF 14A proxy biographies, Wikipedia articles, official leadership pages, and "
        "financial press into a detailed, accurate, evidence-backed executive dossier in crisp English. "
        "Never fabricate facts; extract all real facts thoroughly. Return strictly valid JSON."
    )

    result = await generate_json(prompt, system=system)
    if not isinstance(result, dict):
        result = {
            "name": clean_name,
            "title": person_title,
            "company": clean_company,
            "biography": "Unable to parse executive dossier response.",
            "confidence": "Low",
        }

    # Build clean, deduplicated categorized sources list
    sources: list[dict[str, Any]] = []
    seen_src_urls: set[str] = set()

    def _add_source(title: str, url: str, source_name: str, stype: str, published: str = "") -> None:
        if not url or url in seen_src_urls:
            return
        seen_src_urls.add(url)
        sources.append({
            "title": title,
            "url": url,
            "source": source_name,
            "source_name": source_name,
            "type": stype,
            "published": published,
        })

    if sec_data:
        _add_source(sec_data["title"], sec_data["url"], "SEC EDGAR DEF 14A", "official")
    for ef in efts_list:
        _add_source(ef["title"], ef["url"], ef.get("source") or "SEC EDGAR", "official")
    if wiki_data:
        _add_source(wiki_data["title"], wiki_data["url"], "Wikipedia", "web")
    for sp in scraped_pages:
        _add_source(sp["title"], sp["url"], sp["source"], "web")
    for n in news_items[:6]:
        _add_source(
            n.get("title", "Press Article"),
            n.get("url") or n.get("href", ""),
            n.get("source") or "Financial Press",
            "news",
            n.get("published", ""),
        )
    for w in web_items[:5]:
        _add_source(
            w.get("title") or w.get("source", "Web"),
            w.get("url") or w.get("href", ""),
            w.get("source") or "Web",
            "web",
        )

    result["sources"] = sources[:12]
    result["data_sources_used"] = list(dict.fromkeys(data_sources_used))
    result["is_cached"] = False
    if sources and not result.get("source_url"):
        result["source_url"] = sources[0]["url"]
        result["source_name"] = sources[0]["title"]

    payload = {
        "person_intel": result,
        "search_results_count": len(sources),
    }
    _PERSON_CACHE[cache_key] = (time.time(), payload)
    return payload
