# Jarvis of the Wall Street

An institutional-grade US equity research platform (NYSE / NASDAQ) combining live **SEC EDGAR** filings (`10-K`, `10-Q`, `DEF 14A`, `8-K`, `EX-21`), real-time market multiples, financial press, and alternative ADS-B/maritime telemetry into an interactive **Knowledge Graph**, **5-Agent Research Orchestra**, **News Intelligence Hub**, and **Air & Maritime Intelligence Radar**.

---

## Core Modules

- **Interactive Fundamental Knowledge Graph** (`?ticker=GOOGL`)
  - Streams 6 branches via Server-Sent Events (SSE) with 4-branch parallel execution and 45-minute RAM caching:
    1. **Core Metrics (Root):** Live price, Market Cap, P/E, Forward P/E, EV/EBITDA, ROE, Debt, FCF, Gross/Net Margins.
    2. **Board & Key Executives:** Verified via SEC Form 4 & Wikipedia; clicking any executive opens an on-demand **Executive Dossier** combining official **SEC `DEF 14A` proxy biographies**, cross-company **SEC EFTS `8-K Item 5.02` & proxy filings**, full Wikipedia articles, and financial press.
    3. **Sector Competitors:** Grounded in `10-K Item 1` & market peers (click any public rival to launch a new analysis tab).
    4. **Subsidiaries & Strategic Holdings:** Grounded in actual separate `EX-21` subsidiary filings and `10-K/10-Q` footnotes.
    5. **Revenue Segments:** Extracted from latest `10-Q` & `10-K Item 7 MD&A`.
    6. **Cost, CapEx & Risk Drivers:** Grounded in `Item 7 MD&A` and `Item 1A Risk Factors`.

- **5-Agent Wall Street Research Orchestra**
  - **Jarvis Orchestrator (Research Director):** Plans targeted research directives and authors the final Investment Committee Memo.
  - **Lex SEC (Forensic Filings Auditor):** Runs question-targeted passage retrieval across `10-K`, `10-Q`, and `8-K` filings.
  - **Scout Web (Live Press & Catalyst Hunter):** Scans financial press (Bloomberg, Reuters, CNBC, WSJ, Forbes) and extracts catalysts from open articles.
  - **Vanguard Moat (Moat & Risk Strategist):** Audits `Item 1` competition & `Item 1A Risk Factors` for moat rating/trend and regulatory overhangs.
  - **Nexus Arbiter (Valuation & Comps Arbiter):** Pulls live sector peer multiples, cross-examines the team (`IC Challenge`), and models Bull / Base / Bear scenarios.

- **Multi-Agent News Intelligence Hub** (`?view=news&ticker=GOOGL`)
  - Parallel scraping funnel across Finviz and 3 Google News RSS streams (Recent, Growth, Regulatory) with balanced stream quotas, 3 parallel specialist curator agents, and an on-demand **Impact Analyst** backed by SEC filing cross-checks.

- **Air & Maritime Intelligence — Alternative Data Radar** (`?view=logistics`)
  - Isolated module tracking live military/cargo/corporate-jet ADS-B telemetry (`adsb.lol`), maritime chokepoints (Hormuz, Suez/Bab el-Mandeb, Panama, Malacca), live commodities/freight quotes, SQLite 7-day baseline history, and 3 specialist macro agents + Macro Strategist synthesis.

- **Multi-Provider LLM Gateway & Real-Time API Cost Counter**
  - Searchable provider/model selector powered by **OrcaRouter** (`https://api.orcarouter.ai/v1`) with in-app API key configuration and a live USD spend counter (with 1-click reset) backed by exact per-token pricing.

---

## Project Structure

```text
JarvisOfTheWallStreet/
├── backend/
│   ├── main.py                # FastAPI server & SSE endpoints
│   ├── config.py              # Environment configuration (.env)
│   ├── llm_client.py          # OpenAI-compatible multi-model client (OrcaRouter)
│   ├── cost_tracker.py        # Real-time token & USD cost tracker (SSE)
│   ├── sec_fetcher.py         # TOC-aware SEC EDGAR 10-K/10-Q/EX-21/EFTS parser + cache
│   ├── market_data.py         # Finviz quotes, peer comps & SEC Company Facts
│   ├── analysis_pipeline.py   # Parallel 6-branch Knowledge Graph SSE engine
│   ├── orchestra.py           # 5-agent Wall Street Investment Committee engine
│   ├── person_intel.py        # Multi-source Executive Dossier engine (DEF 14A + EFTS + Wiki)
│   ├── news_agents.py         # Multi-agent News Intelligence Hub
│   ├── web_search.py          # Financial press RSS, Wikipedia & open article scraper
│   ├── ticker_router.py       # US equity ticker validation & entity linking
│   ├── logistics/             # Isolated Air & Maritime Alternative Data module
│   ├── .env.example           # Environment template
│   └── requirements.txt       # Python dependencies
└── frontend/
    ├── src/
    │   ├── components/
    │   │   ├── KnowledgeGraph.jsx
    │   │   ├── AgentOrchestra.jsx
    │   │   ├── AnalysisWorkspace.jsx
    │   │   ├── NewsIntelligenceHub.jsx
    │   │   ├── Modals.jsx
    │   │   ├── ModelSelector.jsx
    │   │   ├── CostCounter.jsx
    │   │   ├── TopNav.jsx
    │   │   ├── SearchScreen.jsx
    │   │   └── logistics/LogisticsIntelHub.jsx
    │   └── App.jsx
    └── package.json
```

---

## Quick Start

### 1. Environment Setup
Copy the template and add your API key (or enter it directly in the top-right UI model selector):
```bash
cp backend/.env.example backend/.env
```

`backend/.env`:
```env
LLM_PROVIDER=orcarouter
ORCAROUTER_API_KEY=your_api_key_here
ORCAROUTER_BASE_URL=https://api.orcarouter.ai/v1
ORCAROUTER_MODEL=orcarouter/auto
SEC_USER_AGENT=JarvisWallStreet/2.0 (contact@example.com)
```

### 2. Start the Backend
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
Backend runs at `http://localhost:8000`.

### 3. Start the Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173`.
