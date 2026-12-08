"""
Real-Time API Cost & Token Tracker (provider + model aware).
- Ingests exact per-token pricing directly from provider /models metadata (e.g. OrcaRouter).
- Tracks every LLM call with requested model, actual resolved model, prompt/completion/cached tokens, and USD cost.
- Persists state to backend/api_cost_state.json so totals survive refreshes until explicitly reset.
- Broadcasts live updates over asyncio queues for real-time SSE streaming to the top-right UI counter.
"""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_STATE_PATH = Path(__file__).resolve().parent / "api_cost_state.json"
_LOCK = threading.Lock()

# Fallback per-token USD rates (used only before /models pricing is loaded or if a model omits pricing)
_FALLBACK_PER_MILLION: dict[str, tuple[float, float]] = {
    "orcarouter/auto": (0.30, 1.50),
    "google/gemini-2.5-flash": (0.30, 2.50),
    "google/gemini-2.5-pro": (1.25, 10.00),
    "openai/gpt-4o": (2.50, 10.00),
    "openai/gpt-4o-mini": (0.15, 0.60),
    "anthropic/claude-3.5-sonnet": (3.00, 15.00),
    "deepseek/deepseek-chat": (0.27, 1.10),
    "deepseek/deepseek-reasoner": (0.55, 2.19),
}

# Live pricing catalog populated from provider /models endpoint:
# { "provider::model_id": { "prompt": float, "completion": float, "cache_read": float, "prompt_per_million": float, "completion_per_million": float } }
_PRICING_CATALOG: dict[str, dict[str, float]] = {}

# Active SSE subscribers: set of (loop, asyncio.Queue)
_SUBSCRIBERS: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _empty_state() -> dict[str, Any]:
    return {
        "started_at": _now_iso(),
        "updated_at": _now_iso(),
        "total_cost_usd": 0.0,
        "total_requests": 0,
        "total_prompt_tokens": 0,
        "total_completion_tokens": 0,
        "total_cached_tokens": 0,
        "total_tokens": 0,
        "by_provider_model": {},
        "recent_calls": [],
    }


def _load_state() -> dict[str, Any]:
    try:
        if _STATE_PATH.exists():
            data = json.loads(_STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "total_cost_usd" in data:
                return data
    except Exception as e:
        print(f"[cost_tracker] Failed to load persisted state: {e}")
    return _empty_state()


def _save_state_unlocked(state: dict[str, Any]) -> None:
    try:
        _STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"[cost_tracker] Failed to persist state: {e}")


_STATE: dict[str, Any] = _load_state()


def _to_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        f = float(val)
        return f if f >= 0 else None
    except Exception:
        return None


def update_pricing_catalog(provider_id: str, raw_models: list[dict[str, Any]]) -> None:
    """Ingest live per-token pricing metadata from a provider's /models endpoint."""
    if not isinstance(raw_models, list):
        return
    with _LOCK:
        for m in raw_models:
            if not isinstance(m, dict):
                continue
            mid = m.get("id")
            pricing = m.get("pricing")
            if not mid or not isinstance(pricing, dict):
                continue

            prompt_rate = _to_float(pricing.get("prompt"))
            comp_rate = _to_float(pricing.get("completion"))
            cache_rate = _to_float(pricing.get("input_cache_read"))

            # Some APIs provide per-million directly
            if prompt_rate is None:
                ppm = _to_float(pricing.get("prompt_per_million"))
                if ppm is not None:
                    prompt_rate = ppm / 1_000_000.0
            if comp_rate is None:
                cpm = _to_float(pricing.get("completion_per_million"))
                if cpm is not None:
                    comp_rate = cpm / 1_000_000.0

            if prompt_rate is not None or comp_rate is not None:
                p_r = prompt_rate or 0.0
                c_r = comp_rate or 0.0
                _PRICING_CATALOG[f"{provider_id}::{mid}"] = {
                    "prompt": p_r,
                    "completion": c_r,
                    "cache_read": cache_rate if cache_rate is not None else p_r,
                    "prompt_per_million": round(p_r * 1_000_000.0, 4),
                    "completion_per_million": round(c_r * 1_000_000.0, 4),
                    "source": "live_api",
                }


def get_model_pricing(provider_id: str, model_id: str) -> dict[str, Any]:
    """Resolve per-token pricing for (provider_id, model_id)."""
    with _LOCK:
        exact = _PRICING_CATALOG.get(f"{provider_id}::{model_id}")
        if exact:
            return dict(exact)

        # Case-insensitive / suffix match in live catalog
        lower_mid = (model_id or "").lower()
        for key, val in _PRICING_CATALOG.items():
            if key.startswith(f"{provider_id}::"):
                k_mid = key.split("::", 1)[1].lower()
                if k_mid == lower_mid or (lower_mid and (lower_mid in k_mid or k_mid in lower_mid)):
                    return dict(val)

    # Fallback table
    for fb_id, (ppm, cpm) in _FALLBACK_PER_MILLION.items():
        if fb_id.lower() == lower_mid or (lower_mid and fb_id.lower() in lower_mid):
            return {
                "prompt": ppm / 1_000_000.0,
                "completion": cpm / 1_000_000.0,
                "cache_read": ppm / 1_000_000.0,
                "prompt_per_million": ppm,
                "completion_per_million": cpm,
                "source": "fallback",
            }

    # Conservative generic fallback if completely unknown model
    return {
        "prompt": 0.50 / 1_000_000.0,
        "completion": 2.00 / 1_000_000.0,
        "cache_read": 0.50 / 1_000_000.0,
        "prompt_per_million": 0.50,
        "completion_per_million": 2.00,
        "source": "estimated",
    }


def _broadcast_snapshot(snapshot: dict[str, Any]) -> None:
    dead = []
    for loop, q in list(_SUBSCRIBERS):
        try:
            loop.call_soon_threadsafe(q.put_nowait, snapshot)
        except Exception:
            dead.append((loop, q))
    for item in dead:
        _SUBSCRIBERS.discard(item)


def subscribe() -> tuple[asyncio.AbstractEventLoop, asyncio.Queue]:
    loop = asyncio.get_running_loop()
    q: asyncio.Queue = asyncio.Queue(maxsize=32)
    _SUBSCRIBERS.add((loop, q))
    return loop, q


def unsubscribe(token: tuple[asyncio.AbstractEventLoop, asyncio.Queue]) -> None:
    _SUBSCRIBERS.discard(token)


def get_cost_snapshot(active_provider: str = "", active_model: str = "") -> dict[str, Any]:
    """Return current cost totals, per-(provider, model) breakdown, and active model pricing."""
    with _LOCK:
        state_copy = json.loads(json.dumps(_STATE))

    breakdown = sorted(
        state_copy.get("by_provider_model", {}).values(),
        key=lambda x: x.get("cost_usd", 0.0),
        reverse=True,
    )

    active_pricing = (
        get_model_pricing(active_provider, active_model)
        if active_provider and active_model
        else None
    )

    return {
        "started_at": state_copy.get("started_at"),
        "updated_at": state_copy.get("updated_at"),
        "total_cost_usd": round(float(state_copy.get("total_cost_usd", 0.0)), 8),
        "total_requests": int(state_copy.get("total_requests", 0)),
        "total_prompt_tokens": int(state_copy.get("total_prompt_tokens", 0)),
        "total_completion_tokens": int(state_copy.get("total_completion_tokens", 0)),
        "total_cached_tokens": int(state_copy.get("total_cached_tokens", 0)),
        "total_tokens": int(state_copy.get("total_tokens", 0)),
        "active_provider": active_provider,
        "active_model": active_model,
        "active_model_pricing": active_pricing,
        "breakdown": breakdown,
        "recent_calls": state_copy.get("recent_calls", [])[:15],
    }


def record_usage(
    provider_id: str,
    requested_model: str,
    resolved_model: str | None = None,
    usage: dict[str, Any] | None = None,
    response_headers: dict[str, str] | None = None,
    prompt_chars: int = 0,
    completion_chars: int = 0,
    active_provider: str = "",
    active_model: str = "",
) -> dict[str, Any]:
    """Record a completed LLM API call, calculate USD cost, persist, and broadcast live."""
    usage = usage if isinstance(usage, dict) else {}
    headers_lower = {k.lower(): v for k, v in (response_headers or {}).items()}
    actual_model = (resolved_model or requested_model or "unknown").strip()

    prompt_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    completion_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)

    # Extract cached prompt tokens if reported
    cached_tokens = 0
    prompt_details = usage.get("prompt_tokens_details")
    if isinstance(prompt_details, dict):
        cached_tokens = int(prompt_details.get("cached_tokens") or 0)
    elif usage.get("cache_read_input_tokens"):
        cached_tokens = int(usage.get("cache_read_input_tokens") or 0)

    # Fallback token estimate only when provider omits usage entirely
    estimated_tokens = False
    if prompt_tokens == 0 and completion_tokens == 0 and (prompt_chars > 0 or completion_chars > 0):
        prompt_tokens = max(1, prompt_chars // 4)
        completion_tokens = max(1, completion_chars // 4)
        estimated_tokens = True

    total_tokens = int(usage.get("total_tokens") or (prompt_tokens + completion_tokens))

    # 1. Prefer exact provider-billed cost if present in usage or headers
    exact_cost = (
        _to_float(usage.get("cost"))
        or _to_float(usage.get("total_cost"))
        or _to_float(headers_lower.get("x-cost"))
        or _to_float(headers_lower.get("x-orcarouter-cost"))
    )

    pricing = get_model_pricing(provider_id, actual_model)
    if pricing.get("source") != "live_api" and requested_model and requested_model != actual_model:
        req_pricing = get_model_pricing(provider_id, requested_model)
        if req_pricing.get("source") == "live_api":
            pricing = req_pricing

    if exact_cost is not None:
        call_cost = exact_cost
        cost_source = "provider_billed"
    else:
        uncached_prompt = max(0, prompt_tokens - cached_tokens)
        call_cost = (
            uncached_prompt * pricing["prompt"]
            + cached_tokens * pricing["cache_read"]
            + completion_tokens * pricing["completion"]
        )
        cost_source = "estimated" if estimated_tokens else pricing.get("source", "live_api")

    now = _now_iso()
    bucket_key = f"{provider_id}::{actual_model}"

    with _LOCK:
        _STATE["updated_at"] = now
        _STATE["total_cost_usd"] = float(_STATE.get("total_cost_usd", 0.0)) + call_cost
        _STATE["total_requests"] = int(_STATE.get("total_requests", 0)) + 1
        _STATE["total_prompt_tokens"] = int(_STATE.get("total_prompt_tokens", 0)) + prompt_tokens
        _STATE["total_completion_tokens"] = int(_STATE.get("total_completion_tokens", 0)) + completion_tokens
        _STATE["total_cached_tokens"] = int(_STATE.get("total_cached_tokens", 0)) + cached_tokens
        _STATE["total_tokens"] = int(_STATE.get("total_tokens", 0)) + total_tokens

        by_pm = _STATE.setdefault("by_provider_model", {})
        bucket = by_pm.get(bucket_key)
        if not bucket:
            bucket = {
                "provider": provider_id,
                "model": actual_model,
                "requests": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "cached_tokens": 0,
                "total_tokens": 0,
                "cost_usd": 0.0,
                "prompt_per_million": pricing["prompt_per_million"],
                "completion_per_million": pricing["completion_per_million"],
            }
            by_pm[bucket_key] = bucket

        bucket["requests"] += 1
        bucket["prompt_tokens"] += prompt_tokens
        bucket["completion_tokens"] += completion_tokens
        bucket["cached_tokens"] += cached_tokens
        bucket["total_tokens"] += total_tokens
        bucket["cost_usd"] = round(float(bucket["cost_usd"]) + call_cost, 8)
        bucket["prompt_per_million"] = pricing["prompt_per_million"]
        bucket["completion_per_million"] = pricing["completion_per_million"]

        recent = _STATE.setdefault("recent_calls", [])
        recent.insert(
            0,
            {
                "timestamp": now,
                "provider": provider_id,
                "requested_model": requested_model,
                "model": actual_model,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
                "cost_usd": round(call_cost, 8),
                "cost_source": cost_source,
            },
        )
        _STATE["recent_calls"] = recent[:20]
        _save_state_unlocked(_STATE)

    snapshot = get_cost_snapshot(
        active_provider=active_provider or provider_id,
        active_model=active_model or requested_model,
    )
    _broadcast_snapshot(snapshot)
    return snapshot


def broadcast_active_selection(active_provider: str, active_model: str) -> dict[str, Any]:
    """Broadcast updated active provider/model and its live pricing rate to SSE listeners."""
    snapshot = get_cost_snapshot(active_provider=active_provider, active_model=active_model)
    _broadcast_snapshot(snapshot)
    return snapshot


def reset_costs(active_provider: str = "", active_model: str = "") -> dict[str, Any]:
    """Reset all tracked spend & token counters to zero and broadcast update."""
    global _STATE
    with _LOCK:
        _STATE = _empty_state()
        _save_state_unlocked(_STATE)
    snapshot = get_cost_snapshot(active_provider=active_provider, active_model=active_model)
    _broadcast_snapshot(snapshot)
    return snapshot
