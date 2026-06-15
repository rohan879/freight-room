# FreightRoom — Cross-Company Supply-Chain Disruption War Room

## Overview
FreightRoom is a multi-agent system designed to detect and resolve maritime supply chain disruptions using live AIS data and automated negotiation through the Band coordination platform.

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
- [Nix](https://nixos.org/download.html)
- [devenv](https://devenv.sh/getting-started/)
- [direnv](https://direnv.net/)

### Local Development

#### 1. Backend
```bash
cd backend
uv run uvicorn app.main:app --reload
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

## Conventions
- **Branching:** Use `feature/description` or `fix/description`.
- **Commits:** Small, atomic commits with clear messages.
- **PRs:** All changes via PR; require at least one approval.
- **Formatting:** `ruff` for Python, `prettier` for JS/TS.

## Deployment
- **Backend (Railway):** [https://freightroom-backend.up.railway.app](https://freightroom-backend.up.railway.app)
- **Frontend (Vercel):** [https://freightroom.vercel.app](https://freightroom.vercel.app)

### Deploying to Railway (Backend)
1. Link your repo to Railway.
2. Set root directory to `backend`.
3. Add `DATABASE_URL` and `REDIS_URL`.
4. Railway will use Nixpacks to build.

### Deploying to Vercel (Frontend)
1. Link your repo to Vercel.
2. Set root directory to `frontend`.
3. Add `NEXT_PUBLIC_WS_URL`.
