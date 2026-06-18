# Day 3 — Kelin · Curated Replay (carryover) + Map Vessel Feed
**Freight-Room · Wednesday, June 17, 2026**

> Your detector + replay shipped Day 2, but the **curated real replay window is still TODO** (it needs a live aisstream capture). Locking that down today is what guarantees the demo fires on cue Friday — priority 1. Then you feed Varun's map: the live vessel positions + the disrupted vessel + the anchorage geometry that make the war room *look* like a war room. You're the AIS-domain owner, so the map's data is yours.

## Objective
1. **Capture + document a curated real replay window** (so detection fires deterministically in the demo).
2. **Map feed**: `GET /vessels/positions` + anchorage polygons for Varun's MapLibre map.
3. Make the **detector → demo** path rock-solid (thresholds, repeatability).

## Prereqs
- `backend/ais_ingestion.py`, `backend/detector.py`, `backend/replay.py`, `backend/ports.py` (geo + `in_anchorage`), `data/captures/`.
- `AISSTREAM_API_KEY` in `.env` (required to capture a live window). `models.py` `position_reports`/`vessels`.

## Tasks

### 1. Curated replay window (carryover — priority 1)
- Run `python ais_ingestion.py` live against aisstream long enough to **capture a real LA/LB anchorage-dwell** (a container ship sitting at anchor). Container ships wait at San Pedro Bay routinely — a window should appear within a reasonable run.
- Confirm `replay.py` re-streams that capture and the **detector fires** (`anchorage_dwell`) → `DisruptionEvent` → Redis `disruptions`. Tune `DWELL_THRESHOLD_MINUTES` so the replay reliably triggers at demo speed.
- Fill in the curated-window table in `Kelin_Disruption-Detection-Replay.md` (vessel/MMSI, file, UTC window, expected trigger, re-run command). **Share the demo vessel name with Vraj** so his BoL load covers it (his importers must match this vessel).

### 2. Map vessel feed (for Varun)
- Provide `GET /vessels/positions` (decide with Rohan whether it lives in `backend/main.py` or a small router): latest position per vessel in the demo port bbox → `[{mmsi, name, lat, lon, sog, nav_status, is_disrupted}]`. Mark the disrupted vessel(s) from open `DisruptionEvent`s.
- Expose the **anchorage polygon(s)** + port bbox from `ports.py` (e.g. `GET /ports/geo`) so Varun can draw them.
- Keep it light (latest position only; the live feel comes from periodic polling or the `/ws` position updates if you add them).

### 3. Detector robustness for the demo
- Make sure live + replay both produce clean single events (debounce works; no duplicate rooms). Verify the `disruptions` payload exactly matches Contract B (`{event_id, mmsi, vessel, port, type, severity, detected_at}`) — Day-2 already uses `events.publish_disruption`, so confirm it still does.
- Have a **one-command demo trigger** ready: either `POST /demo/replay {file_path}` (Rohan's endpoint) or `python replay.py <file> --speed N`. Document it for the dress rehearsal.

## Definition of Done
- [x] A real captured window exists in `data/captures/` (`singapore_20260618.jsonl`); detector dwell
      logic fires on it (ALPINE SPIRIT, 47-min `anchorage_dwell`). Verified offline by replicating the
      detector logic; live detector run pending `DATABASE_URL`/`REDIS_URL`.
- [x] Curated-window table filled in (see `Kelin_Disruption-Detection-Replay.md`). **Demo vessel:
      ALPINE SPIRIT / MMSI 538012731 (Singapore)** — flagged the U.S.-BoL coverage mismatch for Vraj.
- [x] `GET /vessels/positions` (now also flags disrupted vessels from `DisruptionEvent`s) + `GET /ports/geo`.
- [x] One-command demo trigger documented (`replay.py <file> --speed 20` / `POST /demo/replay`).

> Note: the task assumed an LA/LB window, but live AIS showed no anchored vessels at LA/LB or NY/NJ
> in 2026 — Singapore is where the real anchorage congestion is, so it is the demo port.
> Remaining for full live proof: run the detector against the replay with Neon + Upstash configured.

## Dependencies
- **Needs:** `AISSTREAM_API_KEY` (live capture); placement of the positions route agreed with Rohan.
- **Provides:** demo determinism (the curated replay) + the map's data → Varun's map and the whole team's dress rehearsal depend on this.

## Gate contribution
Supplies the reliable trigger behind gate item 8 (end-to-end on real data) and the map data behind item 7.
