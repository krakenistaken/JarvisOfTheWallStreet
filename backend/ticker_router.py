"""
US Equity Ticker Router (SEC EDGAR Registry).
Resolves ticker symbols and company names against the official SEC EDGAR registry.
"""

from __future__ import annotations

import re


def clean_ticker_symbol(raw: str) -> str:
    """Normalize a US ticker symbol."""
    return (raw or "").upper().strip()


def route_ticker(query: str) -> dict:
    """Resolve a ticker or US company name via SEC EDGAR registry."""
    clean = clean_ticker_symbol(query)

    from sec_fetcher import _ensure_ticker_registry, _TICKER_REGISTRY, _NAME_TO_TICKER

    _ensure_ticker_registry()

    if clean in _TICKER_REGISTRY:
        reg = _TICKER_REGISTRY[clean]
        return {
            "market": "US",
            "ticker": reg["ticker"],
            "company_name": reg["title"],
            "is_known": True,
        }

    clean_en = re.sub(r"[^a-zA-Z0-9\s]", "", query).lower().strip()
    tokens = [w for w in clean_en.split() if w not in ("inc", "corp", "corporation", "co", "ltd", "holdings", "the")]
    core_kw = " ".join(tokens)
    if core_kw and core_kw in _NAME_TO_TICKER:
        reg = _NAME_TO_TICKER[core_kw]
        return {
            "market": "US",
            "ticker": reg["ticker"],
            "company_name": reg["title"],
            "is_known": True,
        }

    return {
        "market": "US",
        "ticker": clean,
        "company_name": clean,
        "is_known": False,
    }


def verify_cross_market_ticker(symbol: str = "", name: str = "") -> dict:
    """Check whether an entity (competitor or subsidiary) is publicly listed in SEC EDGAR."""
    clean_sym = clean_ticker_symbol(symbol)

    from sec_fetcher import _ensure_ticker_registry, _TICKER_REGISTRY, _NAME_TO_TICKER

    _ensure_ticker_registry()

    if clean_sym and clean_sym in _TICKER_REGISTRY:
        reg = _TICKER_REGISTRY[clean_sym]
        return {
            "is_public": True,
            "ticker": reg["ticker"],
            "company_name": reg["title"],
            "market": "US",
        }

    if name:
        clean_name_en = re.sub(r"[^a-zA-Z0-9\s]", "", name).lower().strip()
        tokens = [
            w
            for w in clean_name_en.split()
            if w not in ("inc", "corp", "corporation", "co", "ltd", "holdings", "the", "technologies", "group", "airlines")
        ]
        core_kw = " ".join(tokens)
        if core_kw and core_kw in _NAME_TO_TICKER:
            reg = _NAME_TO_TICKER[core_kw]
            return {
                "is_public": True,
                "ticker": reg["ticker"],
                "company_name": reg["title"],
                "market": "US",
            }
        if len(core_kw) >= 5:
            pattern = re.compile(r"\b" + re.escape(core_kw) + r"\b")
            for reg in _TICKER_REGISTRY.values():
                if pattern.search(reg["title"].lower()):
                    return {
                        "is_public": True,
                        "ticker": reg["ticker"],
                        "company_name": reg["title"],
                        "market": "US",
                    }

    return {
        "is_public": False,
        "ticker": None,
        "company_name": name or symbol,
        "market": None,
    }
