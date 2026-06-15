# Day 1 — Rohan · Infra & Repo Lead
**Freight-Room · Monday, June 15, 2026**

> *(Reassigned from Varun — your Railway/Cloudflare background from VibeCheck makes this a clean fit.)*
> You build the rails the other five merge into. **No Docker** — we use hosted serverless infra so all 6 of you share the same dev database from minute one. By end of day anyone can `git clone`, fill `.env`, and run the FastAPI backend + Next.js frontend locally against **Neon (Postgres)** + **Upstash (Redis)**, with a hello-world deployed so Day 4 isn't our first contact with the deploy target. You also own secrets hygiene and repo conventions.

## Objective
1. Public monorepo (MIT) + clean layout.
2. Hosted infra: **Neon (Postgres) + Upstash (Redis)** + backend/frontend skeletons (no Docker).
3. Deploy target chosen and a hello-world live.
4. Secrets store + `.env.example` + conventions.

## Prerequisites
- GitHub org/repo access for all 6. Node 20+, Python 3.11+, `uv`. (No Docker Desktop needed.)
- Accounts: **Neon** (neon.tech), **Upstash** (upstash.com), **Railway/Render**, **Vercel** — all have free tiers; team has used Neon/Railway/Cloudflare before.

## Tasks

### 1. Repo + license + hygiene
- Create **public** repo `freight-room` (submission requires public repo + **MIT** license — hackathon rule). Add `README.md` stub (problem → architecture → run instructions placeholder).
- `.gitignore`: `.env`, `agent_config.yaml`, `/data/*`, `__pycache__`, `node_modules`, build artifacts.
- Add conventions to README: branch-per-feature, PRs, small commits.

### 2. Monorepo layout
```
/backend    FastAPI app (settings, db, redis, health, ws)
/agents     per-agent services + /agents/band_lib (Dhruv's wrapper)
/frontend   Next.js + TS + Tailwind (dashboard)
/infra      .env.example, deploy config (railway/render + vercel)
/data       datasets (gitignored)
/.docs       SRS + Day1_Tasks
```

### 3. Hosted Postgres + Redis (Neon + Upstash — no Docker)
- **Neon:** create project `freight-room`, copy the pooled connection string. This is the **shared dev DB** — everyone points their local `.env` at it (no local Postgres install). Vraj runs migrations against it.
- **Upstash:** create a Redis database, copy the `rediss://` URL + token. Used for the `room_events` pub/sub (backend → dashboard) and ephemeral room state. (We're keeping Redis — Upstash is the serverless, no-Docker way to get it.)
- Drop both connection strings into the secret store + `.env.example` (placeholders).
- Sanity: a 5-line script that connects to Neon (`SELECT 1`) and Upstash (`PING`) and exits 0.

### 4. Backend skeleton (FastAPI)
- App factory + `/health`. Config via **pydantic-settings** reading `.env`.
- DB: async SQLAlchemy/asyncpg engine pointed at **Neon**; import schema from **Vraj's `models.py`** (coordinate location — put shared models where backend + agents + ingestion can all import).
- Redis client (Upstash) + a pub/sub channel `room_events` (backend → dashboard bridge for Day 3).
- WebSocket endpoint stub `/ws` that will stream room/map/state deltas to the dashboard.
- Provide a one-command dev run (`make dev` or a README snippet): `uvicorn` for backend + `next dev` for frontend, both reading `.env`.

### 5. Frontend skeleton (Next.js)
- Next.js + TS + Tailwind; a placeholder `/` dashboard page with empty panels (map / room feed / options / task-state / approve) so Day 3 fills them in.
- A WebSocket client hook stub pointing at `/ws`.

### 6. Deploy target (do it TODAY, not Day 4)
- **Backend → Railway or Render** (source deploy via Nixpacks/buildpacks — **no Dockerfile**). Point its env at the same Neon + Upstash.
- **Frontend → Vercel** (zero-config Next.js, no Docker).
- Deploy the hello-world backend `/health` + the placeholder frontend. Record the public URLs in the README (these become the submission's demo URL).
- *(Alternative if you'd rather one dashboard: Railway managed Postgres + Redis add-ons instead of Neon/Upstash — still no Docker. Pick one and tell the team.)*

### 7. CI (keep light)
- GitHub Actions: on push, install + lint (ruff/eslint) + build. Don't over-invest — green check on PRs is enough.

### 8. Secrets store + `.env.example`
- Stand up the shared secret store (private `secrets.md` in a separate private repo, 1Password, or pinned Discord thread — never commit real keys). Seed it with empty slots; teammates fill as they get keys.
- `infra/.env.example` with ALL placeholders:
```
# Band
THENVOI_REST_URL=https://app.band.ai/
THENVOI_WS_URL=wss://app.band.ai/api/v1/socket/websocket
BAND_AGENT_ID=
BAND_API_KEY=
# Data
AISSTREAM_API_KEY=
# Models / partners
AIMLAPI_KEY=
FEATHERLESS_KEY=
OPENAI_API_KEY=
# Infra (hosted — no Docker)
DATABASE_URL=postgresql+asyncpg://<user>:<pwd>@<neon-host>/freight-room
REDIS_URL=rediss://default:<pwd>@<upstash-host>:6379
```

## Definition of Done
- [ ] Public MIT repo; clean `.gitignore`; layout in place.
- [ ] Fresh `git clone` + `.env` → backend `/health` + frontend placeholder run locally against **Neon + Upstash** (no Docker).
- [ ] Backend reads `.env`, connects to Neon + Upstash, exposes `/health` + `/ws` stub.
- [ ] Hello-world **deployed** (Railway/Render + Vercel); URLs in README.
- [ ] CI green on PRs.
- [ ] Secret store live; `.env.example` complete.

## Dependencies
- **Needs:** schema location agreed with **Vraj** (where `models.py` lives); knows which keys each teammate will produce.
- **Provides:** repo + hosted DB/Redis + deploy + secrets to **everyone** — you are the unblocker for Manush (DB), Vraj (migrations), Dhruv (wrapper home), Chaitanya (backend utils), Varun (frontend skeleton he extends Day 3).

## Gate contribution
Owns gate item 3 (clone + local run against hosted Neon/Upstash works; hello-world deployed).
