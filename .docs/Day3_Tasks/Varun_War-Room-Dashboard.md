# Day 3 — Varun · War-Room Dashboard
**Freight-Room · Wednesday, June 17, 2026**

> You built the Carrier agent; today you build the thing judges actually watch. The dashboard (`frontend/app/page.tsx`) is still the Day-1 placeholder — raw text feed, a fake options row, a map placeholder, no human controls. Turn it into the **war room**: a live map with the disrupted vessel, a **structured** room feed that makes the agent collaboration legible, an options table with **real D&D cost**, the task-state, and the **Approve/Reject gate** that closes the loop. "Make collaboration visible" is half the score — this is that half.

## Objective
1. **Structured room feed** (parse `room_events` by `kind` — not raw strings).
2. **Live map** (MapLibre) with vessels + disrupted vessel + anchorage polygons.
3. **Options table** from `GET /incidents/active` with real cost + a demurrage **dollar-meter**.
4. **Human Approve/Reject gate** → `POST /incidents/{id}/decision`; show recommendation + recorded dissent.
5. **Task-state** from `phase`; **provenance labels** on data.

## Prereqs
- `frontend/app/page.tsx` (current `/ws` client + layout), `NEXT_PUBLIC_WS_URL`.
- Contract B room_events shape (`{kind, room_id, ts, payload}`) from Rohan/Dhruv.
- Rohan's `GET /incidents/active` + `POST /incidents/{id}/decision`; Kelin's `GET /vessels/positions` + anchorage geo. Add `NEXT_PUBLIC_API_URL`.
- `npm i maplibre-gl` (already have lucide-react/tailwind).

## Tasks

### 1. Structured room feed (highest value)
- Replace the raw `messages.map(...)` with a typed reducer over `room_events`: render each `kind` as a distinct card —
  `room_created` (incident banner), `agent_recruited` (avatar joins, show framework), `message` (sender + @mention handoff arrow), `option_added` (mini option card w/ cost), `phase_change` (status pill), `decision` (final stamp).
- Make the **@mention handoffs visible** (e.g., "Logistics → @Finance") — that's the Band-collaboration story on screen.

### 2. Live map (MapLibre)
- Map centered on the demo port; plot vessels from `GET /vessels/positions`; **highlight the disrupted vessel** (pulse/red); draw the **anchorage polygon** (Kelin's geo from `ports.py`). A static demo-tiles or open style is fine.
- On a `room_created` event, fly to the disrupted vessel.

### 3. Options table (real cost)
- From `GET /incidents/active`: columns Option · Proposer · Feasibility · ETA Δ · **Cost Δ (real, cited)**. Show provenance/source link from `source_url`.
- **Dollar-meter:** a ticking "do nothing" baseline ($/day × dwell) from the cost data — the number judges remember.

### 4. Human Approve/Reject gate (closes the loop)
- When `phase === "awaiting_approval"`, show the **recommendation** (leading option) + **recorded dissent** (from `GET /incidents/active`), and an **Approve / Reject / Comment** panel.
- Buttons call `POST /incidents/{id}/decision {action, actor:"Ops Manager", reason}`. On success, the `decision` room_event + `phase_change` arrive over `/ws` and update the UI. Lock the panel after a decision.

### 5. Task-state + provenance
- Drive the Detection/Negotiation/Evaluation/Approval pills from `phase` (Contract C), not hardcoded.
- Provenance chips: `Live AIS` / `Public BoL` / `Published tariff` / `Inferred` on the relevant data (affected importers carry `inferred`).

### 6. Wire-up & polish
- Keep `/ws` for live deltas; use REST for initial snapshot + after reconnect. Handle reconnect.
- Coordinate the exact `room_events` payloads with Rohan/Dhruv so parsing is stable.

## Definition of Done
- [ ] Room feed renders structured cards per `kind`, with visible @mention handoffs (no raw strings).
- [ ] Map shows vessels + highlighted disrupted vessel + anchorage polygon.
- [ ] Options table shows real cost + source + a live dollar-meter.
- [ ] Approve/Reject/Comment posts a decision; UI reflects `approved|rejected` from the room_event.
- [ ] Task-state + provenance labels are data-driven.

## Dependencies
- **Needs:** Rohan's REST + decision endpoint; Dhruv's recommendation/dissent + phase; Kelin's vessel/geo feed; Contract-B payloads.
- **Provides:** the visible war room + the human approval action → completes the demo's front end.

## Gate contribution
Owns gate item 7 (dashboard shows the full workflow) and the UI half of item 6 (human approval).
