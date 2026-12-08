"""
SQLite 7-Day Telemetry History & Report Cache for Air & Maritime Intelligence.
Database location: backend/logistics/logistics_intel.db
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "logistics_intel.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create SQLite tables if they do not exist."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                military_total INTEGER DEFAULT 0,
                cargo_total INTEGER DEFAULT 0,
                corporate_jets_active INTEGER DEFAULT 0,
                ais_vessels_sampled INTEGER DEFAULT 0,
                hotspots_json TEXT NOT NULL,
                metrics_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                provider TEXT DEFAULT '',
                model TEXT DEFAULT '',
                telemetry_json TEXT NOT NULL,
                report_json TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_snapshots_created ON snapshots(created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_reports_created ON reports(created_at)")
        conn.commit()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def save_snapshot(metrics: dict[str, Any]) -> int:
    """Persist a telemetry summary snapshot to SQLite."""
    init_db()
    created_at = _now_iso()
    hotspots = metrics.get("hotspots", {})
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO snapshots (
                created_at,
                military_total,
                cargo_total,
                corporate_jets_active,
                ais_vessels_sampled,
                hotspots_json,
                metrics_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                created_at,
                int(metrics.get("military_total", 0)),
                int(metrics.get("cargo_total", 0)),
                int(metrics.get("corporate_jets_active", 0)),
                int(metrics.get("ais_vessels_sampled", 0)),
                json.dumps(hotspots, ensure_ascii=False),
                json.dumps(metrics, ensure_ascii=False),
            ),
        )
        conn.commit()
        return int(cur.lastrowid or 0)


def compute_7d_deltas(current_metrics: dict[str, Any]) -> dict[str, Any]:
    """
    Compare current metrics against the trailing 7-day average from SQLite.
    If no prior history exists, marks metrics as 'baseline' (delta_7d_pct = None).
    """
    init_db()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT military_total, cargo_total, corporate_jets_active, ais_vessels_sampled, hotspots_json
            FROM snapshots
            WHERE created_at >= ?
            ORDER BY created_at DESC
            """,
            (cutoff,),
        ).fetchall()

    if not rows:
        hotspot_deltas = {
            hid: {"avg_7d": None, "delta_7d_pct": None, "status": "baseline"}
            for hid in (current_metrics.get("hotspots") or {}).keys()
        }
        return {
            "sample_count": 0,
            "is_baseline": True,
            "military_delta_7d_pct": None,
            "cargo_delta_7d_pct": None,
            "jets_delta_7d_pct": None,
            "ais_delta_7d_pct": None,
            "hotspots": hotspot_deltas,
        }

    def _pct_delta(curr: float, avg: float) -> float | None:
        if avg <= 0:
            return None
        return round(((curr - avg) / avg) * 100.0, 1)

    n = len(rows)
    avg_mil = sum(r["military_total"] for r in rows) / n
    avg_cargo = sum(r["cargo_total"] for r in rows) / n
    avg_jets = sum(r["corporate_jets_active"] for r in rows) / n
    avg_ais = sum(r["ais_vessels_sampled"] for r in rows) / n

    # Hotspot averages
    hotspot_sums: dict[str, list[float]] = {}
    for r in rows:
        try:
            hdata = json.loads(r["hotspots_json"] or "{}")
            for hid, val in hdata.items():
                count = val.get("count", 0) if isinstance(val, dict) else int(val or 0)
                hotspot_sums.setdefault(hid, []).append(float(count))
        except Exception:
            continue

    hotspot_deltas: dict[str, Any] = {}
    for hid, curr_val in (current_metrics.get("hotspots") or {}).items():
        curr_count = curr_val.get("count", 0) if isinstance(curr_val, dict) else int(curr_val or 0)
        hist = hotspot_sums.get(hid, [])
        if hist:
            avg_h = sum(hist) / len(hist)
            hotspot_deltas[hid] = {
                "avg_7d": round(avg_h, 1),
                "delta_7d_pct": _pct_delta(float(curr_count), avg_h),
                "status": "compared",
            }
        else:
            hotspot_deltas[hid] = {
                "avg_7d": None,
                "delta_7d_pct": None,
                "status": "baseline",
            }

    return {
        "sample_count": n,
        "is_baseline": False,
        "military_avg_7d": round(avg_mil, 1),
        "military_delta_7d_pct": _pct_delta(float(current_metrics.get("military_total", 0)), avg_mil),
        "cargo_avg_7d": round(avg_cargo, 1),
        "cargo_delta_7d_pct": _pct_delta(float(current_metrics.get("cargo_total", 0)), avg_cargo),
        "jets_avg_7d": round(avg_jets, 1),
        "jets_delta_7d_pct": _pct_delta(float(current_metrics.get("corporate_jets_active", 0)), avg_jets),
        "ais_avg_7d": round(avg_ais, 1),
        "ais_delta_7d_pct": _pct_delta(float(current_metrics.get("ais_vessels_sampled", 0)), avg_ais),
        "hotspots": hotspot_deltas,
    }


def save_report(
    telemetry: dict[str, Any],
    report: dict[str, Any],
    provider: str = "",
    model: str = "",
) -> dict[str, Any]:
    """Save the latest completed AI report + telemetry bundle to SQLite."""
    init_db()
    created_at = _now_iso()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO reports (created_at, provider, model, telemetry_json, report_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                created_at,
                provider,
                model,
                json.dumps(telemetry, ensure_ascii=False),
                json.dumps(report, ensure_ascii=False),
            ),
        )
        conn.commit()
        report_id = int(cur.lastrowid or 0)
    return {
        "id": report_id,
        "created_at": created_at,
        "provider": provider,
        "model": model,
    }


def get_latest_report() -> dict[str, Any] | None:
    """Return the most recently cached report and telemetry without spending LLM tokens."""
    init_db()
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT id, created_at, provider, model, telemetry_json, report_json
            FROM reports
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "provider": row["provider"],
        "model": row["model"],
        "telemetry": json.loads(row["telemetry_json"]),
        "report": json.loads(row["report_json"]),
        "cached": True,
    }


def get_history(days: int = 7, limit: int = 50) -> list[dict[str, Any]]:
    """Return recorded telemetry snapshots for the last N days."""
    init_db()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, military_total, cargo_total, corporate_jets_active,
                   ais_vessels_sampled, hotspots_json
            FROM snapshots
            WHERE created_at >= ?
            ORDER BY created_at ASC
            LIMIT ?
            """,
            (cutoff, limit),
        ).fetchall()

    result = []
    for r in rows:
        try:
            hotspots = json.loads(r["hotspots_json"] or "{}")
        except Exception:
            hotspots = {}
        result.append(
            {
                "id": r["id"],
                "created_at": r["created_at"],
                "military_total": r["military_total"],
                "cargo_total": r["cargo_total"],
                "corporate_jets_active": r["corporate_jets_active"],
                "ais_vessels_sampled": r["ais_vessels_sampled"],
                "hotspots": {
                    k: (v.get("count", 0) if isinstance(v, dict) else int(v or 0))
                    for k, v in hotspots.items()
                },
            }
        )
    return result


# Ensure DB exists on import
init_db()
