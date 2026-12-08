"""
Free ADS-B Aviation Telemetry Fetcher using adsb.lol v2 API (no API key required).
Collects:
1. Global military flights grouped by 4 geopolitical hotspot bounding boxes (/v2/mil)
2. Curated corporate & billionaire jets (/v2/hex/{hex_list} + /v2/ladd)
3. Major global air cargo fleet intensity across primary cargo hubs (/v2/point/{lat}/{lon}/{dist})

Fault-tolerant: partial failures or rate limits never crash the pipeline.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

import httpx

from .registry import CARGO_FLEETS, CORPORATE_JET_BY_HEX, CORPORATE_JETS, HOTSPOTS

ADSB_BASE = "https://api.adsb.lol/v2"
HEADERS = {
    "User-Agent": "JarvisWallStreet-LogisticsRadar/1.0",
    "Accept": "application/json",
}
_TIMEOUT = httpx.Timeout(12.0, connect=6.0)

# Major global air cargo hubs (lat, lon, radius_nm) to capture active freighter traffic
CARGO_HUBS = [
    ("Memphis (FDX SuperHub)", 35.0424, -89.9767, 250),
    ("Louisville (UPS Worldport)", 38.1741, -85.7365, 250),
    ("Anchorage (Trans-Pacific Cargo)", 61.1743, -149.9963, 250),
    ("Miami (Americas Cargo Hub)", 25.7959, -80.2870, 250),
    ("Leipzig/Luxembourg (DHL & CLX)", 50.5500, 9.2000, 250),
    ("Dubai/Doha (ME Cargo Hub)", 25.2532, 55.3657, 250),
]


def _in_bbox(lat: float | None, lon: float | None, bbox: dict[str, float]) -> bool:
    if lat is None or lon is None:
        return False
    return (
        bbox["lat_min"] <= lat <= bbox["lat_max"]
        and bbox["lon_min"] <= lon <= bbox["lon_max"]
    )


def _match_cargo_fleet(callsign: str) -> tuple[str, dict[str, Any]] | None:
    cs = (callsign or "").strip().upper()
    if not cs:
        return None
    for fleet_id, cfg in CARGO_FLEETS.items():
        for prefix in cfg["prefixes"]:
            if cs.startswith(prefix):
                return fleet_id, cfg
    return None


async def _safe_get_json(client: httpx.AsyncClient, url: str) -> dict[str, Any] | None:
    try:
        resp = await client.get(url, headers=HEADERS)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict):
                return data
        return None
    except Exception as e:
        print(f"[logistics.aviation] GET {url} failed: {e}")
        return None


async def fetch_aviation_telemetry() -> dict[str, Any]:
    """Fetch live military, corporate/VIP jet, and air cargo telemetry via adsb.lol v2."""
    errors: list[str] = []
    fetched_at = datetime.now(timezone.utc).isoformat()

    hex_csv = ",".join(j["hex"].lower() for j in CORPORATE_JETS)

    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        mil_task = _safe_get_json(client, f"{ADSB_BASE}/mil")
        hex_task = _safe_get_json(client, f"{ADSB_BASE}/hex/{hex_csv}")
        ladd_task = _safe_get_json(client, f"{ADSB_BASE}/ladd")
        hub_tasks = [
            _safe_get_json(client, f"{ADSB_BASE}/point/{lat}/{lon}/{dist}")
            for _, lat, lon, dist in CARGO_HUBS
        ]

        results = await asyncio.gather(mil_task, hex_task, ladd_task, *hub_tasks, return_exceptions=True)

    mil_data = results[0] if isinstance(results[0], dict) else None
    hex_data = results[1] if isinstance(results[1], dict) else None
    ladd_data = results[2] if isinstance(results[2], dict) else None
    hub_results = results[3:]

    # ─── 1. Military & Hotspot Aggregation ─────────────────────────────────────
    hotspot_stats: dict[str, dict[str, Any]] = {}
    for hid, hcfg in HOTSPOTS.items():
        hotspot_stats[hid] = {
            "id": hid,
            "name": hcfg["name"],
            "risk_focus": hcfg["risk_focus"],
            "related_assets": hcfg["related_assets"],
            "count": 0,
            "sample_aircraft": [],
        }

    military_total = 0
    if mil_data and isinstance(mil_data.get("ac"), list):
        mil_ac = mil_data["ac"]
        military_total = len(mil_ac)
        for ac in mil_ac:
            lat = ac.get("lat")
            lon = ac.get("lon")
            if lat is None or lon is None:
                continue
            for hid, hcfg in HOTSPOTS.items():
                if _in_bbox(lat, lon, hcfg["bbox"]):
                    hs = hotspot_stats[hid]
                    hs["count"] += 1
                    if len(hs["sample_aircraft"]) < 6:
                        hs["sample_aircraft"].append(
                            {
                                "callsign": (ac.get("flight") or ac.get("r") or ac.get("hex") or "").strip(),
                                "type": ac.get("t") or ac.get("desc") or "MIL",
                                "alt_ft": ac.get("alt_baro"),
                                "speed_kt": ac.get("gs"),
                                "lat": round(float(lat), 3),
                                "lon": round(float(lon), 3),
                            }
                        )
    else:
        errors.append("adsb.lol /v2/mil unreachable")

    # ─── 2. Corporate & Billionaire Jets (/v2/hex + /v2/ladd) ──────────────────
    active_jets_by_hex: dict[str, dict[str, Any]] = {}

    def _ingest_jet_ac(ac: dict[str, Any], source_tag: str) -> None:
        hx = str(ac.get("hex") or "").lower().strip()
        if not hx or hx not in CORPORATE_JET_BY_HEX:
            return
        meta = CORPORATE_JET_BY_HEX[hx]
        lat = ac.get("lat")
        lon = ac.get("lon")
        active_jets_by_hex[hx] = {
            "hex": hx,
            "registration": ac.get("r") or meta["registration"],
            "callsign": (ac.get("flight") or meta["registration"]).strip(),
            "owner": meta["owner"],
            "company": meta["company"],
            "ticker": meta["ticker"],
            "sector": meta["sector"],
            "aircraft_type": ac.get("t") or ac.get("desc") or "Business Jet",
            "lat": round(float(lat), 3) if lat is not None else None,
            "lon": round(float(lon), 3) if lon is not None else None,
            "alt_ft": ac.get("alt_baro"),
            "speed_kt": round(float(ac["gs"]), 1) if isinstance(ac.get("gs"), (int, float)) else None,
            "track_deg": round(float(ac["track"]), 0) if isinstance(ac.get("track"), (int, float)) else None,
            "source": source_tag,
            "status": "AIRBORNE" if ac.get("alt_baro") not in (None, "ground", 0) else "ACTIVE/GROUND",
        }

    if hex_data and isinstance(hex_data.get("ac"), list):
        for ac in hex_data["ac"]:
            _ingest_jet_ac(ac, "adsb.lol/hex")
    else:
        errors.append("adsb.lol /v2/hex unreachable")

    ladd_total = 0
    ladd_samples: list[dict[str, Any]] = []
    if ladd_data and isinstance(ladd_data.get("ac"), list):
        ladd_ac = ladd_data["ac"]
        ladd_total = len(ladd_ac)
        for ac in ladd_ac:
            _ingest_jet_ac(ac, "adsb.lol/ladd")
            if len(ladd_samples) < 8 and ac.get("lat") is not None and ac.get("lon") is not None:
                ladd_samples.append(
                    {
                        "hex": str(ac.get("hex") or "").lower(),
                        "registration": ac.get("r") or "",
                        "type": ac.get("t") or "Private Jet",
                        "alt_ft": ac.get("alt_baro"),
                        "speed_kt": round(float(ac["gs"]), 1) if isinstance(ac.get("gs"), (int, float)) else None,
                        "lat": round(float(ac["lat"]), 3),
                        "lon": round(float(ac["lon"]), 3),
                    }
                )
    else:
        errors.append("adsb.lol /v2/ladd unreachable")

    active_corporate_jets = list(active_jets_by_hex.values())

    # ─── 3. Air Cargo Fleets across Global Cargo Hubs ──────────────────────────
    cargo_seen_hex: set[str] = set()
    fleet_counts: dict[str, dict[str, Any]] = {
        fid: {
            "id": fid,
            "name": cfg["name"],
            "ticker": cfg["ticker"],
            "active_count": 0,
            "samples": [],
        }
        for fid, cfg in CARGO_FLEETS.items()
    }
    hub_totals: list[dict[str, Any]] = []

    for idx, res in enumerate(hub_results):
        hub_name = CARGO_HUBS[idx][0]
        if not isinstance(res, dict) or not isinstance(res.get("ac"), list):
            hub_totals.append({"hub": hub_name, "cargo_count": 0, "status": "unavailable"})
            continue

        hub_cargo = 0
        for ac in res["ac"]:
            hx = str(ac.get("hex") or "").lower()
            callsign = (ac.get("flight") or "").strip().upper()
            matched = _match_cargo_fleet(callsign)
            if not matched:
                continue
            fleet_id, _ = matched
            hub_cargo += 1
            if hx and hx in cargo_seen_hex:
                continue
            if hx:
                cargo_seen_hex.add(hx)
            fc = fleet_counts[fleet_id]
            fc["active_count"] += 1
            if len(fc["samples"]) < 4:
                fc["samples"].append(
                    {
                        "callsign": callsign,
                        "type": ac.get("t") or "Freighter",
                        "alt_ft": ac.get("alt_baro"),
                        "speed_kt": round(float(ac["gs"]), 1) if isinstance(ac.get("gs"), (int, float)) else None,
                        "hub": hub_name,
                    }
                )
        hub_totals.append({"hub": hub_name, "cargo_count": hub_cargo, "status": "ok"})

    cargo_total = sum(f["active_count"] for f in fleet_counts.values())

    return {
        "fetched_at": fetched_at,
        "source": "adsb.lol v2 (Live Open ADS-B)",
        "military_total_global": military_total,
        "hotspots": hotspot_stats,
        "corporate_jets_tracked_count": len(CORPORATE_JETS),
        "corporate_jets_active": active_corporate_jets,
        "ladd_private_jets_global": ladd_total,
        "ladd_samples": ladd_samples,
        "cargo_total_active": cargo_total,
        "cargo_fleets": list(fleet_counts.values()),
        "cargo_hubs": hub_totals,
        "errors": errors,
    }
