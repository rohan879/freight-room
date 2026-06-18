# Day 3 — Rohan · Dashboard APIs + Decision Endpoint + Schema Reconciliation
**Freight-Room · Wednesday, June 17, 2026**

> You own the bridge and the backend. Today the dashboard needs **data and a way to act**: REST to read the current incident, and a **decision endpoint** that records the human's Approve/Reject and pushes it back into the Band room via the Sentinel. You also reconcile the **two `room_events` shapes** into one so Varun parses a single format. Without your endpoints the dashboard is read-only theater — your work is what makes the human gate real.

## Objective
1. **`GET /incidents/active`** (+ `GET /incidents/{id}`) — everything the dashboard renders.
2. **`POST /incidents/{id}/decision`** — write `Decision`, publish `decision` room_event + Redis `decisions`.
3. **Reconcile `room_events`** to the single `events.publish_room_event` shape (Contract B).
4. CORS for Vercel; keep Railway/Vercel green.

## Prereqs
- `backend/main.py` (ConnectionManager + `redis_broadcast_listener` + `/demo/replay`), `backend/events.py`, `backend/models.py` (`Incident`, `DisruptionEvent`, `AffectedParty`, `RecoveryOption`, `Participant`, `Vote`, `Dissent`, `Decision`), `database.get_db`.

## Tasks

### 1. `GET /incidents/active` (and `/incidents/{id}`)
- Return the latest open incident as one payload for the dashboard:
```json
{ "incident": {id, band_room_id, phase},
  "event": {vessel, port, type, severity, detected_at},
  "affected_parties": [{importer_name, cargo_desc, inferred, basis, source_url}],
  "options": [{id, proposer, type, feasibility, eta_delta_hours, cost_delta, rationale, source_url}],
  "participants": [{role, framework, status}],
  "recommendation": {option_id, ...} | null,
  "dissent": {objection, material} | null }
```
- Async SQLAlchemy via `get_db`; join from `Incident` → event/parties/options/participants/dissent. (`recommendation` = whatever Dhruv persists — coordinate the field.)

### 2. `POST /incidents/{id}/decision`
- Body `{action: "approve"|"reject", actor, reason, option_id?}`. Write a `Decision` row (`human_action`, `actor`, `reason`, `option_id`, `decided_at`).
- Publish a `decision` **room_event** (`events.publish_room_event`) AND publish to Redis **`decisions`** (`{incident_id, action, actor, reason, option_id}`) so the **Sentinel** posts it into the Band room + flips phase (Dhruv's subscriber).
- Return the updated incident snapshot.

### 3. Reconcile room_events (Contract B)
- `events.py` is the source of truth (`{kind, room_id, ts, payload}`). Help migrate the Sentinel's flat publishes (Dhruv) + make sure agents that emit `option_added` use `publish_room_event`. The `/ws` broadcaster already forwards whatever's on `room_events` — just ensure it's the **one** shape so Varun parses reliably. Document the payload-per-kind table (Contract B) next to `events.py`.

### 4. Map/positions data (with Kelin)
- Decide where `GET /vessels/positions` lives (you or Kelin). If backend: query recent `position_reports` for the demo port (+ the disrupted vessel) and expose lat/lon/sog/name; expose anchorage polygons from `ports.py`. Keep it light (latest position per vessel).

### 5. CORS + deploys
- Add `CORSMiddleware` for the Vercel origin (the dashboard now calls REST cross-origin).
- Confirm the Railway start command matches the app path (`backend.main:app` / `main:app`) — `/ws` + new routes must stay live on the deployed URL. `NEXT_PUBLIC_API_URL` → Railway.

## Definition of Done
- [x] `GET /incidents/active` returns the full dashboard payload from real DB rows.
- [x] `POST /incidents/{id}/decision` writes `Decision` + publishes `decision` room_event + Redis `decisions`.
- [x] All `room_events` are the single Contract-B shape; `/ws` broadcasts them.
- [x] `GET /vessels/positions` (+ anchorage geo) available for the map.
- [x] CORS set; Railway + Vercel green.

## Dependencies
- **Needs:** recommendation/dissent fields from Dhruv; option fields from agents; render contract from Varun; positions source from Kelin.
- **Provides:** the dashboard's data + the decision action + one event shape → unblocks Varun and completes the human-gate seam with Dhruv.

## Gate contribution
Owns the backend half of gate item 6 (decision endpoint) and the data behind item 7 (dashboard APIs).
