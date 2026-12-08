"""
FastAPI Router for Air & Maritime Intelligence (Alternative Data Radar).
Endpoints:
- GET /api/logistics/latest  -> Cached latest report & telemetry from SQLite (0 LLM tokens)
- GET /api/logistics/stream  -> Live SSE scan + 3+1 Multi-Agent AI analysis + SQLite persistence
- GET /api/logistics/history -> Trailing 7-day recorded telemetry snapshots
"""

from __future__ import annotations

import asyncio
import json
import sys
import traceback
from pathlib import Path
from typing import AsyncGenerator

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from llm_client import get_active_model, get_active_provider  # noqa: E402

from .aviation_fetcher import fetch_aviation_telemetry
from .logistics_agents import run_logistics_ai_pipeline
from .maritime_fetcher import fetch_maritime_and_market_telemetry
from .storage import (
    compute_7d_deltas,
    get_history,
    get_latest_report,
    save_report,
    save_snapshot,
)

router = APIRouter(prefix="/api/logistics", tags=["Air & Maritime Intelligence"])


def _sse(event_type: str, payload: dict) -> str:
    data = {"type": event_type, **payload}
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/latest")
async def get_latest_logistics():
    """Return the most recently cached SQLite report and telemetry (0 LLM tokens)."""
    latest = get_latest_report()
    if not latest:
        return {
            "cached": False,
            "has_data": False,
            "created_at": None,
            "telemetry": None,
            "report": None,
        }
    return {
        "has_data": True,
        **latest,
    }


@router.get("/history")
async def get_logistics_history(days: int = Query(default=7, ge=1, le=30)):
    """Return saved telemetry trend snapshots for the trailing N days."""
    snapshots = get_history(days=days)
    return {
        "days": days,
        "count": len(snapshots),
        "snapshots": snapshots,
    }


@router.get("/stream")
async def stream_logistics_analysis():
    """Stream live ADS-B, Maritime/Benchmark, and 3+1 AI Agent analysis over SSE."""

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            # Step 1: Aviation ADS-B Telemetry
            yield _sse("step", {
                "step": 1,
                "total_steps": 4,
                "message": "Fetching live military, cargo & executive ADS-B telemetry...",
            })
            aviation = await fetch_aviation_telemetry()

            # Step 2: Maritime Chokepoints, Open AIS & Macro Market Benchmarks
            yield _sse("step", {
                "step": 2,
                "total_steps": 4,
                "message": "Scanning maritime chokepoints, AIS traffic & commodity benchmarks...",
            })
            maritime = await fetch_maritime_and_market_telemetry()

            # ── No-Data Guard: never waste LLM tokens or pollute SQLite when feeds return empty ──
            mil_total = int(aviation.get("military_total_global", 0) or 0)
            cargo_total = int(aviation.get("cargo_total_active", 0) or 0)
            jets_active = len(aviation.get("corporate_jets_active") or [])
            ladd_total = int(aviation.get("ladd_private_jets_global", 0) or 0)
            ais_total = int((maritime.get("ais_live") or {}).get("vessels_total", 0) or 0)
            headline_count = sum(
                len(cp.get("headlines") or []) for cp in (maritime.get("chokepoints") or [])
            )

            has_aviation = (mil_total > 0) or (cargo_total > 0) or (jets_active > 0) or (ladd_total > 0)
            has_maritime = (ais_total > 0) or (headline_count > 0)

            if not (has_aviation or has_maritime):
                yield _sse("skipped", {
                    "reason": "no_data",
                    "message": (
                        "No live aviation, AIS, or chokepoint data was returned by upstream feeds "
                        "(rate limit or network unavailable). Skipped AI analysis ($0.00 spent) and "
                        "preserved the previous cached report."
                    ),
                })
                return

            # ── Unchanged-Data Guard: skip redundant AI calls if telemetry is identical to latest report ──
            latest_cached = get_latest_report()
            if latest_cached and isinstance(latest_cached.get("telemetry"), dict):
                prev_av = latest_cached["telemetry"].get("aviation") or {}
                prev_ma = latest_cached["telemetry"].get("maritime") or {}
                prev_headlines = [
                    h.get("title")
                    for cp in (prev_ma.get("chokepoints") or [])
                    for h in (cp.get("headlines") or [])
                ]
                curr_headlines = [
                    h.get("title")
                    for cp in (maritime.get("chokepoints") or [])
                    for h in (cp.get("headlines") or [])
                ]
                same_counts = (
                    int(prev_av.get("military_total_global", -1)) == mil_total
                    and int(prev_av.get("cargo_total_active", -1)) == cargo_total
                    and len(prev_av.get("corporate_jets_active") or []) == jets_active
                    and int((prev_ma.get("ais_live") or {}).get("vessels_total", -1)) == ais_total
                    and prev_headlines == curr_headlines
                )
                if same_counts:
                    yield _sse("skipped", {
                        "reason": "unchanged_data",
                        "message": (
                            "No new changes detected across ADS-B, AIS, or chokepoint headlines since "
                            "the last scan. Skipped redundant AI calls ($0.00 spent)."
                        ),
                    })
                    return

            # Build snapshot metrics & compute 7d deltas BEFORE inserting current snapshot
            snapshot_metrics = {
                "military_total": mil_total,
                "cargo_total": cargo_total,
                "corporate_jets_active": jets_active,
                "ais_vessels_sampled": ais_total,
                "hotspots": {
                    hid: {"count": h.get("count", 0)}
                    for hid, h in (aviation.get("hotspots") or {}).items()
                },
            }
            deltas = compute_7d_deltas(snapshot_metrics)
            save_snapshot(snapshot_metrics)

            telemetry = {
                "aviation": aviation,
                "maritime": maritime,
                "deltas": deltas,
            }

            # Stream telemetry immediately so UI can preview live numbers while AI runs
            yield _sse("telemetry", {"telemetry": telemetry})

            # Step 3: 3 Parallel Specialist AI Agents
            yield _sse("step", {
                "step": 3,
                "total_steps": 4,
                "message": "Running 3 specialist AI intelligence agents in parallel...",
            })

            phase_queue: asyncio.Queue[str] = asyncio.Queue()

            async def _on_phase(msg: str) -> None:
                await phase_queue.put(msg)

            ai_task = asyncio.create_task(
                run_logistics_ai_pipeline(aviation, maritime, deltas, on_phase=_on_phase)
            )

            while not ai_task.done():
                try:
                    msg = await asyncio.wait_for(phase_queue.get(), timeout=0.4)
                    yield _sse("step", {
                        "step": 4,
                        "total_steps": 4,
                        "message": msg,
                    })
                except asyncio.TimeoutError:
                    continue

            report = await ai_task

            # Flush any remaining phase notification
            while not phase_queue.empty():
                msg = phase_queue.get_nowait()
                yield _sse("step", {"step": 4, "total_steps": 4, "message": msg})

            saved_meta = save_report(
                telemetry=telemetry,
                report=report,
                provider=get_active_provider(),
                model=get_active_model(),
            )

            yield _sse("result", {
                "id": saved_meta["id"],
                "created_at": saved_meta["created_at"],
                "provider": saved_meta["provider"],
                "model": saved_meta["model"],
                "cached": False,
                "telemetry": telemetry,
                "report": report,
            })

        except Exception as e:
            yield _sse("error", {
                "message": f"Logistics radar scan failed: {str(e)}",
                "traceback": traceback.format_exc(),
            })

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
