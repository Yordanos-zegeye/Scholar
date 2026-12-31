# Scholar — Global Scholarship Crawler & Grounded AI Guide

A **\$0/month local-first** platform that crawls and discovers global scholarships, verifies extracted data with verbatim source quotes, filters opportunities by country and personal eligibility, and provides a citation-grounded AI guide powered by your local GPU via Ollama.

## Architecture

- **Frontend (`frontend/`)**: Next.js 15 (TypeScript) + Tailwind CSS dashboard on `http://localhost:3000`
  - **Explorer**: Multi-facet country / degree / funding / deadline / *"Applicable to Me"* filters, CSV export, slide-over Detail Drawer with verified quotes
  - **Saved Tracker**: Bookmark and track applications (`Interested` → `Preparing` → `Applied`)
  - **My Profile**: Nationality, target degree, field, GPA, age, work experience, English scores
  - **Crawler Ops**: Sync official seeds, run self-hosted SearXNG discovery, submit custom URLs, inspect queue/errors
  - **AI Guide Drawer**: Streaming SSE chat (global advisor or scoped to a single scholarship)
- **Backend API & Worker (`backend/`)**: Python 3.12 + FastAPI + Playwright + PyMuPDF + Trafilatura + SQLAlchemy (`pgvector`)
- **Database**: PostgreSQL 16 + `pgvector` (`vector(1024)` matched to `bge-m3:latest`)
- **Discovery Search**: Self-hosted **SearXNG** container (JSON API enabled, \$0 cost)
- **Local AI**: Host **Ollama** via `http://host.docker.internal:11434`
  - `qwen3:4b` — structured JSON extraction + native tool-calling AI guide
  - `bge-m3:latest` — 1024-dim multilingual RAG embeddings
  - Swappable via `.env` (`gemma3:4b`, `nomic-embed-text`, or optional Gemini API)

## Quick Start

1. **Copy environment template**:
   ```powershell
   Copy-Item .env.example .env
   ```
2. **Ensure Ollama is running on the host** (with `qwen3:4b` and `bge-m3:latest` installed):
   ```powershell
   ollama list
   ```
   *(If Docker cannot reach host Ollama, set Windows env var `OLLAMA_HOST=0.0.0.0:11434` and restart Ollama.)*
3. **Start Docker Desktop**, then launch the backend stack (`postgres`, `searxng`, `api`, `worker`):
   ```powershell
   docker compose up --build -d
   ```
4. **Start the Next.js dashboard**:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
5. Open **http://localhost:3000**:
   - Visit **My Profile** to set your nationality, target degree, GPA, and language scores.
   - Visit **Crawler Ops** to verify official seed jobs are running and trigger **SearXNG Discovery**.
   - Return to **Explorer** and click **Applicable to Me** or **Ask AI Guide**.

## Running Unit Tests

```powershell
docker compose exec api pytest -v
```
