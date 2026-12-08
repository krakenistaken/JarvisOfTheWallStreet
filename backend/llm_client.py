"""
Multi-Provider LLM Client – structured JSON output with Turkish responses.
Extensible provider registry supporting OpenAI-compatible gateways.
Currently active provider registry: OrcaRouter.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import httpx

from config import (
    LLM_PROVIDER,
    ORCAROUTER_API_KEY,
    ORCAROUTER_BASE_URL,
    ORCAROUTER_MODEL,
)
from cost_tracker import record_usage, update_pricing_catalog

_ENV_PATH = Path(__file__).resolve().parent / ".env"

_TIMEOUT = httpx.Timeout(90.0, connect=10.0)
_MODELS_CACHE_TTL = 300.0  # 5 minutes

# Extensible multi-provider registry.
# Add new providers here (e.g. "openai", "deepseek", "openrouter", "ollama")
# and they will automatically appear in the API and UI provider selector.
PROVIDERS: dict[str, dict[str, Any]] = {
    "orcarouter": {
        "id": "orcarouter",
        "name": "OrcaRouter",
        "description": "OpenAI-compatible multi-model AI gateway",
        "base_url": ORCAROUTER_BASE_URL.rstrip("/"),
        "api_key": ORCAROUTER_API_KEY,
        "env_var": "ORCAROUTER_API_KEY",
        "default_model": ORCAROUTER_MODEL or "orcarouter/auto",
        "fallback_models": [
            "orcarouter/auto",
            "openai/gpt-4o",
            "openai/gpt-4o-mini",
            "anthropic/claude-3.5-sonnet",
            "google/gemini-2.5-pro",
            "google/gemini-2.5-flash",
            "deepseek/deepseek-chat",
            "deepseek/deepseek-reasoner",
        ],
    },
}

# In-memory active provider & model
_ACTIVE_PROVIDER: str = LLM_PROVIDER if LLM_PROVIDER in PROVIDERS else next(iter(PROVIDERS))
_ACTIVE_MODEL: str = PROVIDERS[_ACTIVE_PROVIDER]["default_model"]

# Per-provider models cache: { provider_id: (timestamp, response_dict) }
_MODELS_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}


def get_active_provider() -> str:
    return _ACTIVE_PROVIDER


def get_active_model() -> str:
    return _ACTIVE_MODEL


def _mask_api_key(key: str) -> str:
    """Return a safe masked preview of an API key."""
    if not key:
        return ""
    if len(key) <= 10:
        return "•" * len(key)
    return f"{key[:8]}••••{key[-4:]}"


def _persist_env_var(env_var: str, value: str) -> None:
    """Safely update or append an environment variable in backend/.env."""
    if not env_var:
        return
    try:
        lines: list[str] = []
        if _ENV_PATH.exists():
            lines = _ENV_PATH.read_text(encoding="utf-8").splitlines()
        prefix = f"{env_var}="
        updated = False
        new_lines: list[str] = []
        for line in lines:
            if line.startswith(prefix):
                new_lines.append(f"{prefix}{value}")
                updated = True
            else:
                new_lines.append(line)
        if not updated:
            new_lines.append(f"{prefix}{value}")
        _ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    except Exception as e:
        print(f"Warning: could not persist {env_var} to .env: {e}")


def get_providers() -> list[dict[str, Any]]:
    """Return metadata for all registered LLM providers."""
    result = []
    for pid, cfg in PROVIDERS.items():
        api_key = cfg.get("api_key", "")
        result.append(
            {
                "id": pid,
                "name": cfg["name"],
                "description": cfg["description"],
                "base_url": cfg["base_url"],
                "default_model": cfg["default_model"],
                "configured": bool(api_key),
                "masked_key": _mask_api_key(api_key),
                "env_var": cfg.get("env_var", ""),
            }
        )
    return result


def set_provider_api_key(provider_id: str, api_key: str, persist: bool = True) -> dict[str, Any]:
    """Update a provider's API key in memory and optionally persist to backend/.env."""
    if provider_id not in PROVIDERS:
        raise ValueError(f"Unsupported provider: {provider_id}")
    cleaned = (api_key or "").strip()
    cfg = PROVIDERS[provider_id]
    cfg["api_key"] = cleaned
    env_var = cfg.get("env_var", "")
    if env_var:
        os.environ[env_var] = cleaned
        if persist:
            _persist_env_var(env_var, cleaned)
    _MODELS_CACHE.pop(provider_id, None)
    return {
        "provider_id": provider_id,
        "configured": bool(cleaned),
        "masked_key": _mask_api_key(cleaned),
    }


def set_active_model(model_name: str, provider_id: str | None = None) -> dict[str, str]:
    """Switch active provider (optional) and active model."""
    global _ACTIVE_PROVIDER, _ACTIVE_MODEL
    if provider_id is not None:
        if provider_id not in PROVIDERS:
            raise ValueError(f"Unsupported provider: {provider_id}")
        _ACTIVE_PROVIDER = provider_id
    if model_name:
        _ACTIVE_MODEL = model_name.strip()
    elif provider_id is not None:
        _ACTIVE_MODEL = PROVIDERS[_ACTIVE_PROVIDER]["default_model"]
    return {
        "active_provider": _ACTIVE_PROVIDER,
        "active_model": _ACTIVE_MODEL,
    }


async def list_models(provider_id: str | None = None, refresh: bool = False) -> dict[str, Any]:
    """Return available models and live API connection status for a provider."""
    pid = provider_id if (provider_id and provider_id in PROVIDERS) else _ACTIVE_PROVIDER
    cfg = PROVIDERS[pid]
    providers_list = get_providers()

    now = time.time()
    if not refresh and pid in _MODELS_CACHE:
        cached_at, cached_resp = _MODELS_CACHE[pid]
        if now - cached_at < _MODELS_CACHE_TTL:
            return {
                **cached_resp,
                "providers": providers_list,
                "active_provider": _ACTIVE_PROVIDER,
                "active_model": _ACTIVE_MODEL,
            }

    api_key = cfg.get("api_key", "")
    base_url = cfg["base_url"]
    fallback_models = list(cfg.get("fallback_models", []))

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
            resp = await client.get(f"{base_url}/models", headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                raw_models = data.get("data", []) if isinstance(data, dict) else []
                update_pricing_catalog(pid, raw_models)
                api_model_ids = [
                    m.get("id")
                    for m in raw_models
                    if isinstance(m, dict) and m.get("id")
                ]
                # Keep provider's default model at the top if present
                ordered_seed = [cfg["default_model"]] if cfg.get("default_model") else []
                combined = list(dict.fromkeys(ordered_seed + api_model_ids + (fallback_models if not api_model_ids else [])))
                result = {
                    "status": "online" if api_key else "unconfigured",
                    "provider": cfg["name"],
                    "provider_id": pid,
                    "providers": providers_list,
                    "active_provider": _ACTIVE_PROVIDER,
                    "active_model": _ACTIVE_MODEL,
                    "models": combined,
                    "raw_models": raw_models,
                    "message": (
                        None
                        if api_key
                        else f"API key missing. Add your {cfg['name']} API key in the top-right selector or backend/.env ({cfg['env_var']})."
                    ),
                }
                _MODELS_CACHE[pid] = (now, result)
                return result
            elif resp.status_code == 401:
                return {
                    "status": "unconfigured" if not api_key else "offline",
                    "provider": cfg["name"],
                    "provider_id": pid,
                    "providers": providers_list,
                    "active_provider": _ACTIVE_PROVIDER,
                    "active_model": _ACTIVE_MODEL,
                    "models": fallback_models,
                    "error": f"Invalid {cfg['name']} API Key (401 Unauthorized)",
                    "message": f"Please verify your {cfg['name']} API key ({cfg['env_var']}).",
                }
            else:
                return {
                    "status": "offline",
                    "provider": cfg["name"],
                    "provider_id": pid,
                    "providers": providers_list,
                    "active_provider": _ACTIVE_PROVIDER,
                    "active_model": _ACTIVE_MODEL,
                    "models": fallback_models,
                    "error": f"{cfg['name']} API Error: HTTP {resp.status_code}",
                    "message": resp.text[:200],
                }
    except Exception as e:
        return {
            "status": "offline",
            "provider": cfg["name"],
            "provider_id": pid,
            "providers": providers_list,
            "active_provider": _ACTIVE_PROVIDER,
            "active_model": _ACTIVE_MODEL,
            "models": fallback_models,
            "error": f"Unable to reach {cfg['name']} ({base_url}): {str(e)}",
            "message": f"Could not connect to {cfg['name']}. Check your network connection.",
        }


def _clean_and_parse_json(raw: str) -> dict | list:
    """Robustly extract and parse JSON from raw LLM text."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    brace_start = text.find("{")
    bracket_start = text.find("[")

    if bracket_start != -1 and (brace_start == -1 or bracket_start < brace_start):
        bracket_end = text.rfind("]")
        if bracket_end > bracket_start:
            try:
                return json.loads(text[bracket_start : bracket_end + 1])
            except Exception:
                pass

    if brace_start != -1:
        brace_end = text.rfind("}")
        if brace_end > brace_start:
            try:
                return json.loads(text[brace_start : brace_end + 1])
            except Exception:
                pass

    return {"raw_response": text, "error": "JSON parse failed"}


async def generate_json(
    prompt: str,
    system: str = "",
    model: str | None = None,
    provider: str | None = None,
) -> dict | list:
    """
    Send a prompt to the active OpenAI-compatible LLM provider and return parsed JSON.
    Instructs the model to output strict valid JSON in Turkish.
    """
    pid = provider if (provider and provider in PROVIDERS) else _ACTIVE_PROVIDER
    cfg = PROVIDERS[pid]
    selected_model = model or _ACTIVE_MODEL
    api_key = cfg.get("api_key", "")
    base_url = cfg["base_url"]

    if not api_key:
        raise RuntimeError(
            f"{cfg['name']} API key is not configured. "
            f"Enter your API key in the top-right selector or set {cfg['env_var']} in backend/.env."
        )

    base_system = (
        "You are a senior Wall Street equity research analyst. Always respond in clear, concise English. "
        "Always return strictly valid JSON (an object or array) with no extra prose or markdown fences."
    )
    if system:
        base_system = f"{system}\n\n{base_system}"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload: dict[str, Any] = {
        "model": selected_model,
        "messages": [
            {"role": "system", "content": base_system},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            # Some upstream models behind a router reject response_format; retry once without it
            if resp.status_code == 400 and "response_format" in resp.text.lower():
                fallback_payload = {k: v for k, v in payload.items() if k != "response_format"}
                resp = await client.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json=fallback_payload,
                )

            if resp.status_code == 401:
                raise RuntimeError(
                    f"{cfg['name']} authentication error (401): API key is invalid or unauthorized."
                )
            if resp.status_code == 429:
                raise RuntimeError(
                    f"{cfg['name']} rate limit exceeded (429). Please wait a moment and retry."
                )
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices", [])
            if not choices:
                raise RuntimeError(f"{cfg['name']} returned an empty response.")
            raw_content = choices[0].get("message", {}).get("content", "{}")
            record_usage(
                provider_id=pid,
                requested_model=selected_model,
                resolved_model=data.get("model") or selected_model,
                usage=data.get("usage"),
                response_headers=dict(resp.headers),
                prompt_chars=len(base_system) + len(prompt),
                completion_chars=len(raw_content or ""),
                active_provider=_ACTIVE_PROVIDER,
                active_model=_ACTIVE_MODEL,
            )
    except httpx.ConnectError:
        raise RuntimeError(
            f"Could not reach {cfg['name']} ({base_url}). Please check your internet connection."
        )
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"{cfg['name']} analysis error: {str(e)}")

    return _clean_and_parse_json(raw_content)
