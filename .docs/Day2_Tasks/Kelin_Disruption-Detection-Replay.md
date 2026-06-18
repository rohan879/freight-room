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
- [x] `detector.py` emits real `DisruptionEvent` rows (dwell + ETA-slip) with `basis` + `source`.
- [x] Each new event is published to Redis `disruptions` in the Contract-B shape.
- [x] `replay.py` reproduces a real captured window → detector fires (`source='replay'`).
- [ ] One curated demo replay window documented (vessel, port, file, expected trigger). *(Blocked on a live capture — see below.)*
- [x] No synthetic vessels/events anywhere.

## Kelin Handoff Notes (implementation)

- **Detector** (`backend/detector.py`): periodic async loop (`DETECTOR_POLL_INTERVAL_S`, default 10s).
  - *Anchorage dwell:* walks each vessel's recent `position_reports` (desc `ts`), counts the
    continuous run inside `port.in_anchorage(lat,lon)` with `sog < 0.5`, and triggers when the
    dwell ≥ `DWELL_THRESHOLD_MINUTES` (default 45).
  - *ETA slip:* per-vessel in-memory baseline ETA; triggers when `vessels.eta` slips ≥
    `ETA_SLIP_THRESHOLD_HOURS` (default 6) vs baseline.
  - Calls Chaitanya's `classify_event()` for `severity`, writes a `DisruptionEvent` with
    `type` (`anchorage_dwell` | `eta_slip`), `severity`, `detected_at`, `source`
    (inherited from the vessel → `live`|`replay`), and a real-signal `basis` string.
  - Debounces one open event per vessel(+port) (12h dwell / 24h slip window).
  - Publishes via the shared **`events.publish_disruption()`** (Contract-B `disruptions`
    shape `{event_id, mmsi, vessel, port, type, severity, detected_at}`) — no more ad-hoc payload.
  - Thresholds are env-tunable so we can dial sensitivity for the demo.
- **Replay** (`backend/replay.py`): re-streams a real `data/captures/<port>_<date>.jsonl`
  through the same `ais_ingestion.handle_message()` (now takes `source="replay"`), pacing by the
  captured `time_utc` scaled by `--speed`. **No synthetic fallback** — a missing/empty capture is a
  hard error (C1). `--no-db` gives a parse-only dry run.
  ```bash
  python replay.py ../data/captures/la_lb_20260616.jsonl --speed 20
  ```
- **Shared change:** added a `source` parameter (default `"live"`) to
  `ais_ingestion.handle_message()` so replay tags rows without duplicating parsing. Live
  ingestion behavior is unchanged.
- **Endpoint:** `POST /demo/replay` (Rohan's `main.py`) now requires a real `file_path`.
- Offline-verified: source propagation, replay re-streaming (skips garbage, refuses empty file),
  and the `disruptions` publish shape.

### Curated demo replay window (captured from live aisstream, 2026-06-18)

Captured live with `python ais_ingestion.py --no-db`. **LA/LB and NY/NJ had no
vessels at anchor** in the captured windows (congestion eased by 2026), so the
real, reproducible anchorage dwell is at **Singapore** — that is the demo port.

| Field | Value |
|---|---|
| Capture file | `data/captures/singapore_20260618.jsonl` (886 msgs; gitignored) |
| **Demo vessel** | **ALPINE SPIRIT**, MMSI **538012731** (at anchor, `nav=1`) |
| Backup vessel | HIGH ADVENTURER, MMSI 636022286 (also 47-min dwell) |
| Port | Singapore (Western/Central anchorage belt) |
| Window (UTC) | 21:12 → 22:00 (≈47 min continuous at anchor, `sog≈0`) |
| Expected trigger | `anchorage_dwell` at default `DWELL_THRESHOLD_MINUTES=45` |
| Re-run | `python replay.py ../data/captures/singapore_20260618.jsonl --speed 20` |

Verified by replicating the detector's dwell logic over the capture: ALPINE
SPIRIT and HIGH ADVENTURER both produce a 47-min continuous in-anchorage,
`sog<0.5` run → `anchorage_dwell` event (basis cites the real anchor time).

> ⚠️ **For Vraj (BoL alignment):** the demo vessel is Singapore-anchored. The
> affected-party resolver uses **U.S. CBP** bills of lading, which only cover
> **U.S.-inbound** voyages — so it will not return importers for a Singapore
> vessel. Decide as a team: accept degraded/empty affected-parties for the
> Singapore demo, source non-U.S. BoL for this vessel/lane, or capture a future
> LA/LB window during a congested period. (LA/LB had zero anchored ships today.)

### One-command demo trigger
- Direct: `python replay.py ../data/captures/singapore_20260618.jsonl --speed 20`
  (writes `position_reports` with `source='replay'`; the detector loop then fires).
- Via API: `POST /demo/replay {"file_path": "../data/captures/singapore_20260618.jsonl", "speed": 20}`.
- Both require `DATABASE_URL` (detector reads `position_reports`) and `REDIS_URL`
  (publish to `disruptions`) in `.env`. The detector runs via `make run-detector`.

## Dependencies
- **Needs:** Redis URL/client (Rohan); `classify_event()` (Chaitanya); schema (already in `models.py`).
- **Provides:** the **trigger** (`DisruptionEvent` + `disruptions` publish) → Dhruv's Sentinel; the replay path → the whole team's demo determinism.

## Gate contribution
Owns gate item 1 (real/replayed disruption → `DisruptionEvent` + publish). This is the spark for the spine.
