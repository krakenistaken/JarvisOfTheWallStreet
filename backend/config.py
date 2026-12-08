"""
Configuration settings for Jarvis of the Wall Street.
Loads environment variables from backend/.env.
"""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from the current directory
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

# Active LLM Provider Configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "orcarouter")

# OrcaRouter API Configuration (OpenAI-compatible multi-model gateway)
ORCAROUTER_API_KEY = os.getenv("ORCAROUTER_API_KEY", "")
ORCAROUTER_BASE_URL = os.getenv("ORCAROUTER_BASE_URL", "https://api.orcarouter.ai/v1")
ORCAROUTER_MODEL = os.getenv("ORCAROUTER_MODEL", "orcarouter/auto")

# Legacy / Future Provider Configurations (kept for easy re-enabling)
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# Server Configuration
BACKEND_HOST = os.getenv("BACKEND_HOST", "0.0.0.0")
BACKEND_PORT = int(os.getenv("BACKEND_PORT", "8000"))

# SEC EDGAR User-Agent (Required by SEC fair access policy)
SEC_USER_AGENT = os.getenv("SEC_USER_AGENT", "JarvisWallStreet/2.0 (contact@jarviswallstreet.com)")
