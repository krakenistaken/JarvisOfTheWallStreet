"""
JarvisOfTheWallStreet – FastAPI Main Application
SSE streaming for progressive analysis, person intel endpoint, model listing.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure backend directory is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import json
import asyncio
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from config import BACKEND_HOST, BACKEND_PORT
from llm_client import (
    list_models,
    generate_json,
    get_providers,
    get_active_provider,
    get_active_model,
    set_active_model,
    set_provider_api_key,
)
from analysis_pipeline import analyze_ticker
from web_search import search_person, search_node_news
from logistics.router import router as logistics_router
from cost_tracker import (
    broadcast_active_selection,
    get_cost_snapshot,
    reset_costs,
    subscribe as subscribe_costs,
    unsubscribe as unsubscribe_costs,
)

app = FastAPI(
    title="JarvisOfTheWallStreet API",
    description="Real-time fundamental analysis with local LLM",
    version="1.0.0",
)

# CORS – allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Isolated Air & Maritime Intelligence Router (/api/logistics/...)
app.include_router(logistics_router)


# ─── Providers & Models ───────────────────────────
class SelectModelRequest(BaseModel):
    model_config = {"protected_namespaces": ()}
    provider: Optional[str] = None
    model_name: str = ""


@app.get("/api/providers")
async def api_get_providers():
    """Return all registered LLM providers and current active selection."""
    return {
        "providers": get_providers(),
        "active_provider": get_active_provider(),
        "active_model": get_active_model(),
    }


@app.get("/api/models")
async def get_models(provider: Optional[str] = None, refresh: bool = False):
    """Return available models and API connection status for the selected or active provider."""
    return await list_models(provider_id=provider, refresh=refresh)


class SetApiKeyRequest(BaseModel):
    provider: str = "orcarouter"
    api_key: str = ""


@app.post("/api/models/select")
async def select_model(req: SelectModelRequest):
    """Dynamically switch the active LLM provider and/or model."""
    try:
        state = set_active_model(req.model_name, provider_id=req.provider)
        cost_snap = broadcast_active_selection(state["active_provider"], state["active_model"])
        return {
            "status": "ok",
            **state,
            "cost": cost_snap,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ─── Real-Time API Cost Counter Endpoints ─────────
@app.get("/api/cost")
async def api_get_cost():
    """Return current API cost totals, token usage, and per-(provider, model) breakdown."""
    return get_cost_snapshot(get_active_provider(), get_active_model())


@app.post("/api/cost/reset")
async def api_reset_cost():
    """Reset the API cost & token counter to zero."""
    return reset_costs(get_active_provider(), get_active_model())


@app.get("/api/cost/stream")
async def api_cost_stream():
    """Real-time SSE stream pushing live API cost updates immediately after every LLM call."""
    async def event_generator():
        sub = subscribe_costs()
        _, q = sub
        try:
            # Push initial snapshot immediately
            initial = get_cost_snapshot(get_active_provider(), get_active_model())
            yield f"data: {json.dumps(initial, ensure_ascii=False)}\n\n"
            while True:
                try:
                    snap = await asyncio.wait_for(q.get(), timeout=20.0)
                    yield f"data: {json.dumps(snap, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    # Keep-alive heartbeat comment
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            unsubscribe_costs(sub)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/providers/api-key")
async def update_provider_api_key(req: SetApiKeyRequest):
    """Save or clear a provider's API key (persisted to backend/.env) and refresh models."""
    try:
        key_state = set_provider_api_key(req.provider, req.api_key, persist=True)
        models_info = await list_models(provider_id=req.provider, refresh=True)
        return {**models_info, **key_state}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ─── SSE Analysis Stream ──────────────────────────
@app.get("/api/analyze/{ticker}/stream")
async def analyze_stream(ticker: str):
    """
    Stream analysis results as SSE events.
    Each event contains a branch of the knowledge tree.
    """
    ticker = ticker.upper().strip()
    if not ticker or len(ticker) > 10:
        raise HTTPException(status_code=400, detail="Invalid ticker symbol.")

    async def event_generator():
        async for event in analyze_ticker(ticker):
            yield event
            # Small delay to let the frontend render
            await asyncio.sleep(0.05)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ─── Multi-Agent Orchestra Stream ─────────────────
@app.get("/api/orchestra/stream")
async def orchestra_stream(ticker: str, question: str):
    """
    Stream multi-agent AI orchestra investigation as SSE events.
    Collaborative teamwork between Director, SEC Auditor, Web Hunter, and Moat Strategist.
    """
    ticker = ticker.upper().strip()
    question = question.strip()
    if not ticker:
        raise HTTPException(status_code=400, detail="Ticker is required.")
    if not question:
        raise HTTPException(status_code=400, detail="Question is required.")

    from orchestra import run_orchestra_stream

    async def event_generator():
        async for event in run_orchestra_stream(ticker, question):
            yield event
            await asyncio.sleep(0.04)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/orchestra/suggestions")
async def orchestra_suggestions(ticker: str):
    """Return tailored strategic research prompts for the AI orchestra."""
    ticker = ticker.upper().strip()
    return {
        "ticker": ticker,
        "suggestions": [
            f"How do AI and CapEx investments impact {ticker}'s margins and free cash flow?",
            f"What are the most critical regulatory and antitrust risks facing {ticker}?",
            f"How durable is {ticker}'s economic moat against its primary competitors?",
            f"What are the main bull and bear scenarios for {ticker} over the next 12 months?",
            f"Balance sheet resilience: are {ticker}'s cash reserves, debt load, and margins sustainable?",
        ],
    }


# ─── Person Intel Endpoint ────────────────────────
class PersonIntelRequest(BaseModel):
    person_name: str
    company_name: str
    person_title: str = ""
    ticker: str = ""
    force_refresh: bool = False


@app.post("/api/person-intel")
async def person_intel(req: PersonIntelRequest):
    """
    On-demand institutional executive dossier:
    Combines SEC EDGAR DEF 14A Proxy biographies, full Wikipedia articles,
    scraped leadership profiles, and live financial press (Bloomberg/Reuters/CNBC).
    Cached in RAM for 60 minutes.
    """
    from person_intel import build_person_dossier

    try:
        return await build_person_dossier(
            person_name=req.person_name,
            company_name=req.company_name,
            person_title=req.person_title,
            ticker=req.ticker,
            force_refresh=req.force_refresh,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Live Node News Endpoint ───────────────────────
class NodeNewsRequest(BaseModel):
    company_name: str
    topic: str = ""
    max_results: int = 6


@app.post("/api/node-news")
async def node_news(req: NodeNewsRequest):
    """
    On-demand live news search for popups and node details.
    Fetches verified US/global financial journalism articles in English.
    """
    try:
        news = await asyncio.to_thread(
            search_node_news,
            company_name=req.company_name,
            topic=req.topic,
            max_results=req.max_results,
        )
        return {"news": news, "count": len(news)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Multi-Agent News Intelligence Hub Endpoints ──
class NewsCurateRequest(BaseModel):
    ticker: str
    company_name: str = ""
    force_refresh: bool = False


class NewsAnalyzeItemRequest(BaseModel):
    ticker: str
    company_name: str = ""
    title: str
    original_title: str = ""
    url: str = ""
    date: str = ""
    event_type: str = "Live Catalyst"
    agent_name: str = ""
    reason: str = ""


@app.post("/api/news/curate")
async def news_curate(req: NewsCurateRequest):
    """
    Multi-agent news intelligence hub curation endpoint.
    Uses zero-token scraping funnel + 3 specialized LLM agents.
    Cached in RAM for 30 minutes.
    """
    from news_agents import curate_multi_agent_news
    from ticker_router import route_ticker

    ticker = req.ticker.upper().strip()
    if not ticker:
        raise HTTPException(status_code=400, detail="Ticker symbol is required.")

    company_name = req.company_name
    if not company_name:
        route_info = route_ticker(ticker)
        company_name = route_info.get("company_name") or ticker

    try:
        result = await curate_multi_agent_news(
            ticker=ticker,
            company_name=company_name,
            force_refresh=req.force_refresh,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/news/analyze-item")
async def news_analyze_item(req: NewsAnalyzeItemRequest):
    """
    On-demand Impact Analyst Agent for a clicked news item.
    DeepSeek evaluates short/long-term impacts and affected fundamentals.
    Cached in RAM for 60 minutes.
    """
    from news_agents import analyze_news_impact
    try:
        result = await analyze_news_impact(req.model_dump())
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Health Check ──────────────────────────────────
@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "JarvisOfTheWallStreet"}


# ─── Run ───────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=BACKEND_HOST, port=BACKEND_PORT)

