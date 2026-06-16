# Day 2 — Rohan · Backend Orchestration + Dashboard Bridge
**Freight-Room · Tuesday, June 16, 2026**

> You built the rails (repo, Neon, Upstash, Railway/Vercel, `backend/main.py` `/ws`←Redis `room_events`). Today you make the **real-time bridge real** so the thin thread is *visible*, and you own the **Redis channel contracts** that decouple the detector, the Sentinel, and the dashboard. Without your piece, the agents talk in Band but nobody watching the dashboard sees it — and "make collaboration visible" is half the score.

## Objective
1. Define + own the **Redis channel schemas** (`disruptions`, `room_events`) — Contract B.
2. Make the **`room_events` → `/ws` → dashboard** bridge carry structured events.
3. Provide a clean **Redis client + run story** so agents/detector can publish without friction; keep deploys green.

## Prereqs
- `backend/main.py` (`/ws` already subscribes to Redis `room_events`), `backend/redis_client.py`, `config.py` (`REDIS_URL`), `frontend/app/page.tsx` (renders `/ws` messages).
- Upstash Redis; Railway (backend) + Vercel (frontend) deploys.

## Tasks

### 1. Lock the Redis channel schemas (publish early — Contract B)
- `disruptions` (Kelin→Dhruv): `{event_id, mmsi, vessel, port, type, severity, detected_at}`.
- `room_events` (Sentinel/agents→dashboard): `{kind, room_id, ts, payload}` with
  `kind ∈ {room_created, agent_recruited, message, option_added, phase_change, decision}`.
- Put these in a shared `backend/events.py` (pydantic models + `publish_room_event(...)`/`publish_disruption(...)` helpers) so Kelin, Dhruv, Varun, Chaitanya all emit identical shapes. **This is your highest-leverage deliverable — ship it before lunch.**

### 2. Make the bridge structured
- `backend/main.py` `/ws` currently forwards raw Redis strings. Keep forwarding, but ensure payloads are the structured `room_events` JSON (not ad-hoc strings). Drop the demo "Client says:" echo.
- Add light fan-out so multiple dashboard clients can connect (track active `WebSocket`s; broadcast each `room_events` message). Keep it simple.
- Coordinate the JSON shape with Varun (he renders it Day 3) so the feed shows: who joined, who said what, which option was added, phase changes.

### 3. Redis client + run ergonomics
- Confirm `redis_client.get_redis_client()` works against Upstash from both backend and the `agents/` processes (TLS `rediss://`). Provide a one-import helper agents can use to publish.
- Settle the **process/run story** for Day 2: how we launch detector + Sentinel + Logistics + Carrier + Finance + backend together (a `Procfile`/`make run-agents` or a short README block). Agents run from `agents/`; make backend modules importable (package layout / `sys.path`) — you own resolving any import friction.

### 4. Orchestration glue (thin)
- The detector publishes `disruptions`; the Sentinel subscribes. If anything needs a nudge (e.g., a backend endpoint to manually trigger a replayed event for the demo), add a tiny `POST /demo/replay` that kicks Kelin's replay feeder — handy for dress rehearsals.

### 5. Keep deploys green
- Ensure the Railway backend still boots with the new `/ws` + `events.py` (the README references `app.main:app` but the app is `backend/main.py` — reconcile the start command so the deployed URL keeps working). Vercel frontend env `NEXT_PUBLIC_WS_URL` points at the Railway `/ws`.

## Definition of Done
- [x] `backend/events.py` shipped: pydantic schemas + `publish_disruption()` / `publish_room_event()` helpers, imported by Kelin/Dhruv/Varun/Chaitanya.
- [x] `/ws` broadcasts structured `room_events` to all connected dashboard clients (no raw-string echo).
- [x] Redis publish works from `agents/` processes against Upstash.
- [x] Documented run story (launch all services); optional `POST /demo/replay`.
- [x] Railway + Vercel deploys still green with the changes.


## Dependencies
- **Needs:** event fields from Kelin (disruptions) + Dhruv (room_events); render shape agreed with Varun.
- **Provides:** the channel contracts + the live bridge → makes the thin thread **visible**; unblocks the dashboard.

## Gate contribution
Owns gate item 6 (room activity streams to the dashboard) and the channel contracts that items 1–3 publish through.
