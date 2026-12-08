"""
Live web and encyclopedia search utility.
Uses DuckDuckGo search with Wikipedia REST/Search API fallback for 100% real data.
"""

from __future__ import annotations

import re
import time
import requests
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS

HEADERS = {
    "User-Agent": "FundamentalGraphApp/1.0 (contact@fundamentalgraph.local)",
    "Accept": "application/json",
}

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

_PAYWALL_DOMAINS = (
    "wsj.com", "ft.com", "barrons.com", "bloomberg.com", "nytimes.com",
    "economist.com", "seekingalpha.com", "linkedin.com", "news.google.com",
)

# Soft circuit-breaker so we don't stall every query on DuckDuckGo 202 Ratelimit
_DDG_COOLDOWN_UNTIL = 0.0
_DDG_COOLDOWN_SECS = 600.0  # 10 minutes


def _clean_html(text: str) -> str:
    """Strip HTML tags from text."""
    return re.sub(r"<[^>]+>", "", text)


def search_wikipedia(query: str, max_results: int = 4) -> list[dict]:
    """Search Wikipedia API for real encyclopedia and news/career data."""
    try:
        url = "https://en.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "srlimit": max_results,
        }
        resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        search_items = data.get("query", {}).get("search", [])

        results = []
        for item in search_items:
            title = item.get("title", "")
            snippet = _clean_html(item.get("snippet", ""))
            results.append({
                "title": f"Wikipedia: {title}",
                "href": f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}",
                "body": snippet,
            })
        return results
    except Exception as e:
        print(f"Wikipedia search error: {e}")
        return []


def search_google_news(query: str, max_results: int = 6, lang: str = "en") -> list[dict]:
    """Search Google News RSS for live financial journalism and breaking news with publisher extraction."""
    try:
        from bs4 import BeautifulSoup
        import urllib.parse
        encoded = urllib.parse.quote_plus(query)
        if lang == "tr":
            url = f"https://news.google.com/rss/search?q={encoded}&hl=tr&gl=TR&ceid=TR:tr"
        else:
            url = f"https://news.google.com/rss/search?q={encoded}&hl=en-US&gl=US&ceid=US:en"

        resp = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"},
            timeout=6,
        )
        if resp.status_code != 200:
            return []
        soup = BeautifulSoup(resp.content, "xml")
        items = soup.find_all("item")[:max_results]
        news_results = []
        for it in items:
            raw_title = it.title.text if it.title else ""
            link = it.link.text if it.link else ""
            pub_date = it.pubDate.text if it.pubDate else ""
            desc = _clean_html(it.description.text if it.description else "")

            # Extract publisher name from title ("Title - Publisher")
            publisher = "Google News"
            clean_title = raw_title
            if " - " in raw_title:
                parts = raw_title.rsplit(" - ", 1)
                clean_title = parts[0].strip()
                publisher = parts[1].strip()

            if clean_title and link:
                news_results.append({
                    "title": clean_title,
                    "url": link,
                    "href": link,
                    "body": f"{desc} ({pub_date})" if pub_date else desc,
                    "published": pub_date,
                    "source": publisher,
                    "source_name": publisher,
                    "type": "news",
                })
        return news_results
    except Exception as e:
        print(f"Google News RSS error: {e}")
        return []


def search_node_news(company_name: str, topic: str = "", max_results: int = 5) -> list[dict]:
    """Search live US/global financial press articles for a company & topic in English."""
    clean_topic = topic.strip()

    q_parts = [company_name]
    if clean_topic and clean_topic.lower() not in company_name.lower():
        q_parts.append(clean_topic)
    q_parts.append("news")

    query = " ".join(q_parts)
    news = search_google_news(query, max_results=max_results, lang="en")

    if len(news) < 2 and clean_topic:
        broad_query = f"{company_name} {clean_topic}"
        fallback = search_google_news(broad_query, max_results=max_results, lang="en")
        seen_urls = {n["url"] for n in news}
        for f in fallback:
            if f["url"] not in seen_urls:
                news.append(f)
                seen_urls.add(f["url"])

    return news[:max_results]


def search_web(query: str, max_results: int = 8) -> list[dict]:
    """
    Fast, resilient live web & financial press search (English):
    1. Primary: Google News RSS (instant, never 202-ratelimited, publisher-tagged).
    2. Secondary: DuckDuckGo (only if not in ratelimit cooldown and still need results).
    3. Tertiary: Wikipedia search & simplified Google News fallback.
    """
    global _DDG_COOLDOWN_UNTIL
    results: list[dict] = []
    seen_urls: set[str] = set()

    def _extend_unique(items: list[dict]) -> None:
        for it in items:
            u = it.get("href") or it.get("url")
            if u and u not in seen_urls and it.get("title"):
                seen_urls.add(u)
                results.append(it)

    # 1. Primary Google News RSS (fast & reliable)
    news_items = search_google_news(query, max_results=min(max_results, 6), lang="en")
    _extend_unique(news_items)

    # 2. Secondary DuckDuckGo (guarded by ratelimit circuit-breaker)
    if len(results) < max_results and time.time() >= _DDG_COOLDOWN_UNTIL:
        try:
            with DDGS() as ddgs:
                ddg_results = list(ddgs.text(query, max_results=max_results))
                clean_ddg = [
                    r for r in ddg_results
                    if r.get("title") and "Ratelimit" not in r.get("body", "")
                ]
                _extend_unique(clean_ddg)
        except Exception as e:
            if "Ratelimit" in str(e) or "202" in str(e):
                _DDG_COOLDOWN_UNTIL = time.time() + _DDG_COOLDOWN_SECS
            print(f"DDGS skipped for '{query[:40]}': {e}")

    # 3. Fallback: Simplified Google News & Wikipedia if still thin
    if len(results) < 3:
        cleaned_words = [w for w in re.findall(r"[A-Za-z0-9]+", query) if len(w) > 2]
        if cleaned_words:
            simplified = " ".join(cleaned_words[:4])
            _extend_unique(search_google_news(simplified, max_results=5, lang="en"))

    if len(results) < 3:
        _extend_unique(search_wikipedia(query, max_results=3))

    return results[:max_results]


def scrape_open_articles(items: list[dict], max_pages: int = 3, max_chars_per_page: int = 1200) -> list[dict]:
    """
    Actively fetch clean paragraph text from non-paywalled URLs (Skipping paywalls & Google News redirects).
    Enriches Scout Web and News Impact Analyst with real article prose instead of headlines alone.
    """
    scraped: list[dict] = []
    for it in items:
        if len(scraped) >= max_pages:
            break
        url = (it.get("url") or it.get("href") or "").strip()
        if not url.startswith("http"):
            continue
        ul = url.lower()
        if any(pw in ul for pw in _PAYWALL_DOMAINS):
            continue
        try:
            resp = requests.get(url, headers=BROWSER_HEADERS, timeout=5, allow_redirects=True)
            if resp.status_code != 200 or "text/html" not in resp.headers.get("content-type", "").lower():
                continue
            soup = BeautifulSoup(resp.text[:300_000], "html.parser")
            for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
                tag.decompose()
            paras = [
                re.sub(r"\s+", " ", p.get_text(" ")).strip()
                for p in soup.find_all("p")
                if len(p.get_text().strip()) >= 50
            ]
            body = " ".join(paras[:8])[:max_chars_per_page]
            if len(body) >= 140:
                scraped.append({
                    "title": it.get("title", ""),
                    "url": resp.url or url,
                    "source": it.get("source") or it.get("source_name") or "Web",
                    "excerpt": body,
                })
        except Exception:
            continue
    return scraped


def search_person(person_name: str, company_name: str) -> list[dict]:
    """Search for an executive's biography and recent press coverage in English."""
    news = search_google_news(f"{person_name} {company_name}", max_results=4, lang="en")
    query = f"{person_name} {company_name} biography career executive"
    web = search_web(query, max_results=6)

    seen = set()
    combined = []
    for item in news + web:
        url = item.get("href") or item.get("url")
        if url and url not in seen:
            seen.add(url)
            combined.append(item)

    return combined[:8]


def search_competitors(company_name: str, sector: str) -> list[dict]:
    """Search for competitors of a company in its sector."""
    query = f"{company_name} competitors rivals {sector}"
    return search_web(query, max_results=8)


def search_subsidiaries(company_name: str) -> list[dict]:
    """Search for subsidiaries and strategic investments of a company."""
    query = f"{company_name} subsidiaries acquisitions portfolio companies"
    return search_web(query, max_results=8)
