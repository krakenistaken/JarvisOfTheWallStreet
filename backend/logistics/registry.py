"""
Static Identity, Geopolitical Hotspots, Air Cargo Fleets, US Corporate/VIP Jets,
and Global Maritime Chokepoint Registry for Air & Maritime Intelligence (100% English, US/Wall Street).
"""

from __future__ import annotations

from typing import Any

# ─── 1. Geopolitical Hotspots (Bounding Boxes: lat_min, lat_max, lon_min, lon_max) ───
HOTSPOTS: dict[str, dict[str, Any]] = {
    "middle_east_hormuz": {
        "id": "middle_east_hormuz",
        "name": "Middle East / Strait of Hormuz",
        "bbox": {"lat_min": 21.0, "lat_max": 35.5, "lon_min": 42.0, "lon_max": 60.5},
        "risk_focus": "Crude oil supply security, Persian Gulf tension, air defense & ISR sorties",
        "related_assets": ["BZ=F", "CL=F", "GC=F", "XOM", "CVX", "LMT", "RTX", "NOC"],
    },
    "eastern_europe_black_sea": {
        "id": "eastern_europe_black_sea",
        "name": "Eastern Europe / Black Sea",
        "bbox": {"lat_min": 41.0, "lat_max": 55.5, "lon_min": 22.0, "lon_max": 42.0},
        "risk_focus": "NATO ISR reconnaissance patrols, regional security, defense spending trajectory",
        "related_assets": ["GC=F", "ITA", "LMT", "RTX", "NOC", "GD"],
    },
    "taiwan_south_china_sea": {
        "id": "taiwan_south_china_sea",
        "name": "Taiwan Strait / South China Sea",
        "bbox": {"lat_min": 10.0, "lat_max": 27.5, "lon_min": 108.0, "lon_max": 126.5},
        "risk_focus": "Semiconductor supply chain risk, maritime/air patrol tempo, trans-Pacific shipping",
        "related_assets": ["NVDA", "TSM", "AAPL", "AVGO", "ITA", "LMT", "GC=F"],
    },
    "red_sea_suez": {
        "id": "red_sea_suez",
        "name": "Red Sea / Suez Corridor",
        "bbox": {"lat_min": 11.5, "lat_max": 32.0, "lon_min": 31.5, "lon_max": 45.5},
        "risk_focus": "Container & tanker rerouting around Cape of Good Hope, war-risk freight premiums",
        "related_assets": ["FRO", "BDRY", "ZIM", "BZ=F", "FDX", "UPS"],
    },
}

# ─── 2. Major Global Air Cargo Fleets (Callsign Prefixes) ───────────────────────────
CARGO_FLEETS: dict[str, dict[str, Any]] = {
    "FDX": {"name": "FedEx Express", "ticker": "FDX", "prefixes": ["FDX"]},
    "UPS": {"name": "UPS Airlines", "ticker": "UPS", "prefixes": ["UPS"]},
    "GTI": {"name": "Atlas Air (Prime Air)", "ticker": "AMZN", "prefixes": ["GTI", "ATN", "ABX"]},
    "CLX": {"name": "Cargolux", "ticker": None, "prefixes": ["CLX"]},
    "DHL": {"name": "DHL Air / AeroLogic", "ticker": None, "prefixes": ["BCS", "DHK", "BOX"]},
    "KFS": {"name": "Kalitta Air", "ticker": None, "prefixes": ["CKS", "KFS"]},
}

# ─── 3. Curated US Corporate & Billionaire Jet Registry (ICAO24 Hex -> Ticker) ─────
CORPORATE_JETS: list[dict[str, Any]] = [
    {"hex": "a835af", "registration": "N628TS", "owner": "Elon Musk / Tesla", "company": "Tesla, Inc.", "ticker": "TSLA", "sector": "Auto / AI"},
    {"hex": "a2aa92", "registration": "N272BG", "owner": "Elon Musk / SpaceX", "company": "Tesla, Inc.", "ticker": "TSLA", "sector": "Aerospace / AI"},
    {"hex": "a0f9e7", "registration": "N11AF", "owner": "Jeff Bezos / Amazon", "company": "Amazon.com, Inc.", "ticker": "AMZN", "sector": "E-Commerce / Cloud"},
    {"hex": "a2aa3c", "registration": "N271DV", "owner": "Jeff Bezos / Blue Origin", "company": "Amazon.com, Inc.", "ticker": "AMZN", "sector": "Cloud / Aerospace"},
    {"hex": "a9247d", "registration": "N68885", "owner": "Mark Zuckerberg / Meta", "company": "Meta Platforms", "ticker": "META", "sector": "Tech / AI"},
    {"hex": "a3f56b", "registration": "N354P", "owner": "ExxonMobil Corporate", "company": "Exxon Mobil Corp.", "ticker": "XOM", "sector": "Energy"},
    {"hex": "a00602", "registration": "N100X", "owner": "ExxonMobil Aviation", "company": "Exxon Mobil Corp.", "ticker": "XOM", "sector": "Energy"},
    {"hex": "a0040f", "registration": "N100CV", "owner": "Chevron Corporate", "company": "Chevron Corp.", "ticker": "CVX", "sector": "Energy"},
    {"hex": "a642f7", "registration": "N502CV", "owner": "Chevron Global Fleet", "company": "Chevron Corp.", "ticker": "CVX", "sector": "Energy"},
    {"hex": "a31da0", "registration": "N300A", "owner": "Apple Executive Charter", "company": "Apple Inc.", "ticker": "AAPL", "sector": "Consumer Tech"},
    {"hex": "ac49c7", "registration": "N890NV", "owner": "NVIDIA Executive Fleet", "company": "NVIDIA Corp.", "ticker": "NVDA", "sector": "Semiconductors"},
    {"hex": "a90392", "registration": "N680JP", "owner": "JPMorgan Chase Aviation", "company": "JPMorgan Chase", "ticker": "JPM", "sector": "Banking"},
    {"hex": "a49710", "registration": "N395JP", "owner": "JPMorgan Executive Jet", "company": "JPMorgan Chase", "ticker": "JPM", "sector": "Banking"},
    {"hex": "a1829d", "registration": "N197QS", "owner": "Berkshire Hathaway / NetJets", "company": "Berkshire Hathaway", "ticker": "BRK-B", "sector": "Conglomerate"},
    {"hex": "a0014a", "registration": "N100W", "owner": "Walmart Aviation", "company": "Walmart Inc.", "ticker": "WMT", "sector": "Retail"},
    {"hex": "a9e044", "registration": "N736W", "owner": "Walmart Corporate Fleet", "company": "Walmart Inc.", "ticker": "WMT", "sector": "Retail"},
    {"hex": "a64348", "registration": "N502P", "owner": "Pfizer Executive Aviation", "company": "Pfizer Inc.", "ticker": "PFE", "sector": "Pharma"},
    {"hex": "a00516", "registration": "N100LM", "owner": "Lockheed Martin Corp.", "company": "Lockheed Martin", "ticker": "LMT", "sector": "Defense"},
    {"hex": "a0f8c3", "registration": "N161LM", "owner": "Lockheed Martin Exec", "company": "Lockheed Martin", "ticker": "LMT", "sector": "Defense"},
    {"hex": "ac39d6", "registration": "N887WM", "owner": "Bill Gates / Microsoft", "company": "Microsoft Corp.", "ticker": "MSFT", "sector": "Cloud / AI"},
    {"hex": "a4b5d1", "registration": "N402GS", "owner": "Goldman Sachs Aviation", "company": "Goldman Sachs", "ticker": "GS", "sector": "Investment Banking"},
    {"hex": "a14a56", "registration": "N182BA", "owner": "Boeing Executive Flight", "company": "Boeing Co.", "ticker": "BA", "sector": "Aerospace"},
]

CORPORATE_JET_BY_HEX: dict[str, dict[str, Any]] = {
    j["hex"].lower(): j for j in CORPORATE_JETS
}

# ─── 4. Global Critical Maritime Chokepoints ───────────────────────────────────────
MARITIME_CHOKEPOINTS: list[dict[str, Any]] = [
    {
        "id": "hormuz",
        "name": "Strait of Hormuz",
        "share_note": "~20% of global seaborne petroleum & LNG transit",
        "news_query": "Strait of Hormuz oil tanker shipping traffic disruption",
        "related_tickers": ["BZ=F", "CL=F", "XOM", "CVX", "FRO", "LMT"],
    },
    {
        "id": "suez_bab_el_mandeb",
        "name": "Suez Canal & Red Sea",
        "share_note": "~12–15% of global container & energy trade",
        "news_query": "Suez Canal Red Sea shipping freight tanker transit",
        "related_tickers": ["FRO", "BDRY", "ZIM", "BZ=F", "FDX", "UPS"],
    },
    {
        "id": "panama",
        "name": "Panama Canal",
        "share_note": "Primary US East Coast – Asia LNG & container corridor",
        "news_query": "Panama Canal vessel transit drought shipping congestion",
        "related_tickers": ["BDRY", "FRO", "WMT", "AMZN"],
    },
    {
        "id": "malacca",
        "name": "Strait of Malacca",
        "share_note": "Key Indian Ocean – Pacific energy & semiconductor supply route",
        "news_query": "Strait of Malacca shipping port congestion Singapore tanker",
        "related_tickers": ["BDRY", "FRO", "NVDA", "AAPL", "TSM"],
    },
]

# ─── 5. Live Macro & Sector Market Reference Tickers ────────────────────────────────
MARKET_BENCHMARKS: list[dict[str, str]] = [
    {"symbol": "BZ=F", "label": "Brent Crude", "category": "oil", "unit": "$/bbl"},
    {"symbol": "CL=F", "label": "WTI Crude", "category": "oil", "unit": "$/bbl"},
    {"symbol": "GC=F", "label": "Gold Futures", "category": "gold", "unit": "$/oz"},
    {"symbol": "BDRY", "label": "Dry Bulk Freight (BDRY)", "category": "freight", "unit": "$"},
    {"symbol": "FRO", "label": "Frontline Tankers (FRO)", "category": "tanker", "unit": "$"},
    {"symbol": "FDX", "label": "FedEx (FDX)", "category": "cargo", "unit": "$"},
    {"symbol": "UPS", "label": "UPS (UPS)", "category": "cargo", "unit": "$"},
    {"symbol": "ITA", "label": "US Defense ETF (ITA)", "category": "defense", "unit": "$"},
]
