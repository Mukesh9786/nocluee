# Reality Check Engine

Trace any claim or viral statement back through every article or post that repeated it to its earliest verified primary source—flagging whether it was `MATCHES`, `ROUNDED`, `CHANGED`, `MISQUOTED`, or `NO SOURCE FOUND`.

## Architecture
- **Backend (`backend/`)**: FastAPI + Google ADK (Gemini) + TinyFish (`Search`, `Fetch`, `Research`) + deterministic plain-Python verifier (`verifier.py`) + Langfuse observability (`@observe`).
- **Frontend (`frontend/`)**: React + Vite + Tailwind CSS in a Swiss editorial / brutalist layout (`#F6F4EF`, `#0D0D0D`, `#FF5500`, `#DFFF4F`).

## Environment Variables (`.env`)
Copy `.env.example` to `.env` and fill in your keys:
- `TINYFISH_API_KEY`
- `GEMINI_API_KEY`
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_HOST` (defaults to `https://cloud.langfuse.com`)

> Note: A **Demo Mode** toggle is built into the top bar (and automatic fallback is enabled) so pitches keep working smoothly even without live API keys or during rate limits.

## Run Locally
### 1. Backend
```powershell
cd backend
.\.venv\Scripts\uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend
```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173`.
