# Freight-Room — Cross-Company Supply-Chain Disruption War Room

## Overview
Freight-Room is a multi-agent system designed to detect and resolve maritime supply chain disruptions using live AIS data and automated negotiation through the Band coordination platform.

## Architecture
- **Backend:** FastAPI
- **Frontend:** Next.js (TypeScript)
- **Infrastructure:** Neon (Postgres), Upstash (Redis)
- **Coordination:** Band (Thenvoi)

## Project Structure
- `/backend`: FastAPI application
- `/agents`: Multi-agent services
- `/frontend`: Next.js dashboard
- `/infra`: Deployment and environment configuration
- `/.docs`: Project documentation and tasks

## Development Setup

### Prerequisites
- **Python 3.12+** (Recommended: [uv](https://docs.astral.sh/uv/))
- **Node.js 22+**

### Getting Started
1. `git clone https://github.com/rohan879/freight-room.git`
2. `cp infra/.env.example .env`
3. Fill in the `.env` with real credentials.

### Local Development

#### 1. Backend
```bash
cd backend
uv run uvicorn main:app --reload
```
*Accessible at http://localhost:8000. Docs at /docs.*

#### 2. Frontend
```bash
cd frontend
npm run dev
```
*Accessible at http://localhost:3000.*

#### 3. Sanity Check
```bash
uv run python infra/sanity_check.py
```

#### 4. Running Day 2 Services (Backend + Detector + Agents)
To run the full suite of agents and backend services locally for Day 2 tasks, we use a root `Makefile` and `Procfile.dev` to handle path resolution (`PYTHONPATH`) and orchestrate the tasks seamlessly.

**Using Makefile:**
- **Run Backend:** `make run-backend`
- **Run Disruption Detector:** `make run-detector`
- **Run Sentinel Room Orchestrator:** `make run-sentinel`
- **Run all Agents (Sentinel, Logistics, Carrier, Finance):** `make run-agents`
- **Run everything together (Backend + Detector + Agents):** `make run-all` (will try to use `overmind`/`honcho`/`foreman` if available, or fall back to running them in parallel processes).

**Using individual scripts (Manual execution):**
Make sure to include the `backend/` and `agents/` directories in your `PYTHONPATH` so imports work across modules:
```bash
# Start backend
cd backend && uv run uvicorn main:app --reload

# Start detector (from workspace root)
PYTHONPATH=backend:agents uv run python backend/detector.py

# Start Sentinel agent (from workspace root)
PYTHONPATH=backend:agents uv run python agents/sentinel/main.py
```

## Conventions
- **Branching:** Use `feature/description` or `fix/description`.
- **Commits:** Small, atomic commits with clear messages.
- **PRs:** All changes via PR; require at least one approval.
- **Formatting:** `ruff` for Python, `prettier` for JS/TS.


## Deployment
- **Backend (Railway):** [https://freight-room-backend.up.railway.app](https://freight-room-backend.up.railway.app)
- **Frontend (Vercel):** [https://freight-room.vercel.app](https://freight-room.vercel.app)

### Deploying to Railway (Backend)
1. Link your repo to Railway.
2. Set root directory to `backend`.
3. Add `DATABASE_URL` and `REDIS_URL`.
4. Railway will use Nixpacks to build.

### Deploying to Vercel (Frontend)
1. Link your repo to Vercel.
2. Set root directory to `frontend`.
3. Add `NEXT_PUBLIC_WS_URL`.
