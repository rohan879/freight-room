# Day 2 — Kelin · Disruption Detection & Replay
**Freight-Room · Tuesday, June 16, 2026**

> You built the live AIS pipeline yesterday (`backend/ais_ingestion.py`, `backend/ports.py`). Today you build the **trigger** that fires the whole demo: turn the stream of real positions into a typed **`DisruptionEvent`** and announce it so the Sentinel can open a room. You also make it **repeatable for judging** via a replay feeder, so we never depend on a live event happening at the exact demo minute. No fake events — only real anchorage dwell / real ETA slip, or real captured data replayed (SRS C1).

## Objective
1. Disruption **detector**: anchorage-dwell + ETA-slip → `DisruptionEvent` rows.
2. **Publish** each new event to Redis `disruptions` (the Sentinel's trigger).
3. **Replay feeder**: re-stream a captured JSONL window (`source='replay'`) so detection fires on demand.

## Prereqs
- Your Day-1 work: `ais_ingestion.py`, `ports.py` (`in_anchorage()`, `port_for()`), `data/captures/*.jsonl`.
- `models.py` → `DisruptionEvent`, `PositionReport`, `Vessel`. `database.SessionLocal`.
- Redis (Upstash) URL from Rohan; severity from Chaitanya's `classify_event()`.

## Tasks

### 1. Build the detector (`backend/detector.py`)
A periodic async task over `position_reports` (+ `vessels`):
- **Anchorage dwell:** vessel inside a port's anchorage polygon (`port.in_anchorage(lat,lon)`) with `sog ≈ 0` (e.g. `< 0.5 kn`) continuously for ≥ a threshold (start ~45–90 min of wall-clock dwell, tune so real LA/LB anchorage waits trigger). Compute dwell from the earliest continuous in-anchorage `ts`.
- **ETA slip:** `vessels.eta` moved later than a baseline ETA for that voyage by ≥ threshold (e.g. ≥ 6 h). Keep a small per-vessel baseline cache.
- **Debounce:** one open `DisruptionEvent` per vessel+port until cleared (don't spam). Track handled MMSIs.
- On trigger: call `classify_event({vessel, port, dwell_minutes, eta_slip_hours, vessel_type})` (Chaitanya) → `severity`; insert a `DisruptionEvent` with `type` (`anchorage_dwell` | `eta_slip`), `severity`, `detected_at`, `source` (`'live'|'replay'`), and a `basis` string citing the real signal (e.g. "MMSI X at anchor in San Pedro Bay anchorage since HH:MM, dwell 73 min").

### 2. Publish to Redis `disruptions` (Contract B)
After insert, `redis.publish("disruptions", json.dumps({event_id, mmsi, vessel, port, type, severity, detected_at}))`. This is exactly what Dhruv's Sentinel subscribes to. Use Rohan's Redis client/URL.

### 3. Replay feeder (`backend/replay.py`)
- Read a captured `data/captures/<port>_<date>.jsonl`, re-emit envelopes through the **same** `handle_message()` path as `ais_ingestion.py` but writing `source='replay'`, at configurable speed (e.g. `--speed 20`).
- Goal: a 60–120 s replay that reliably reproduces a real dwell so the detector fires during the demo. Pick/curate one good capture window today and note the vessel + timestamps in the doc so we can re-run it.
- Reuse `ais_ingestion.Batcher` / `handle_message` — don't duplicate parsing.

### 4. Tuning + sanity
- Run live for a while; confirm at least one real anchorage-dwell event fires at LA/LB (busiest). Log it.
- Verify the `disruptions` publish is received (coordinate a quick echo with Dhruv/Rohan).
- Keep thresholds in `config`/constants so we can dial sensitivity for the demo.

## Definition of Done
- [ ] `detector.py` emits real `DisruptionEvent` rows (dwell + ETA-slip) with `basis` + `source`.
- [ ] Each new event is published to Redis `disruptions` in the Contract-B shape.
- [ ] `replay.py` reproduces a real captured window → detector fires (`source='replay'`).
- [ ] One curated demo replay window documented (vessel, port, file, expected trigger).
- [ ] No synthetic vessels/events anywhere.

## Dependencies
- **Needs:** Redis URL/client (Rohan); `classify_event()` (Chaitanya); schema (already in `models.py`).
- **Provides:** the **trigger** (`DisruptionEvent` + `disruptions` publish) → Dhruv's Sentinel; the replay path → the whole team's demo determinism.

## Gate contribution
Owns gate item 1 (real/replayed disruption → `DisruptionEvent` + publish). This is the spark for the spine.
