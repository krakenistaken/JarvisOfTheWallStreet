# Jarvis of the Wall Street

An institutional-grade US equity research platform (NYSE / NASDAQ) combining live **SEC EDGAR** filings (`10-K`, `10-Q`, `DEF 14A`, `8-K`, `EX-21`), real-time market multiples, financial press, and alternative ADS-B/maritime telemetry into an interactive **Knowledge Graph**, **5-Agent Research Orchestra**, **News Intelligence Hub**, and **Air & Maritime Intelligence Radar**.

---

https://www.youtube.com/watch?v=KBl-_fM3dLY


## Quick Start

### 1. Start the Backend
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
Backend runs at `http://localhost:8000`.

### 2. Start the Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173`.
