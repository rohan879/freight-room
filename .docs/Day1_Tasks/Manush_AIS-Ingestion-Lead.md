# Day 1 — Manush · AIS Ingestion Lead
**Freight-Room · Monday, June 15, 2026**

> This is your wheelhouse (LogiTrack AI). By end of day, **real vessel positions from aisstream.io are streaming into Postgres** for 2–3 ports, the connection auto-reconnects, and we're recording a raw capture so we always have a real-data replay for the demo. No synthetic vessels — ever (SRS constraint C1).

## Objective
1. Live, bbox-filtered aisstream.io ingestion → normalized → persisted.
2. Robust auto-reconnect (the feed drops).
3. Raw-capture (replay) recorder so Day 2+ can replay a real window.

## Prerequisites
- aisstream.io account (sign in via GitHub) → generate an **API key** → post as `AISSTREAM_API_KEY`.
- Rohan's hosted Postgres (Neon) reachable; Vraj's `vessels` + `position_reports` columns locked (agree by 11 AM — you're the main dependent).
- Python 3.11+, `websockets`, async SQLAlchemy.

## Tasks

### 1. Pick ports + define bounding boxes / anchorage polygons
- Choose 2–3 high-traffic, congestion-prone ports: **LA/Long Beach**, **NY/NJ**, **Singapore**.
- For each, define a bbox `[[lat1,lon1],[lat2,lon2]]` and a rough **anchorage polygon** (used Day 2 for dwell detection — define now while you have charts open).
- Keep filters tight — a **global** subscription averages ~300 msg/s and will get you disconnected; bbox-filtered keeps us healthy.

### 2. Ingestion service (asyncio + websockets)
- Connect to **`wss://stream.aisstream.io/v0/stream`**.
- **Send the subscription within 3 seconds** of connecting (or the server closes you):
```json
{
  "APIKey": "<AISSTREAM_API_KEY>",
  "BoundingBoxes": [[[33.6,-118.3],[33.8,-118.1]]],
  "FilterMessageTypes": ["PositionReport", "ShipStaticData"]
}
```
- Note: max 50 MMSI in `FiltersShipMMSI`; ≤1 subscription update/sec; both APIKey + BoundingBoxes are required.

### 3. Parse the response envelope
```json
{ "MessageType": "PositionReport",
  "MetaData": {"MMSI":..., "ShipName":..., "latitude":..., "longitude":..., "time_utc":...},
  "Message": {"PositionReport": {"UserID":..., "Latitude":..., "Longitude":..., "Sog":..., "Cog":..., "NavigationalStatus":..., "Timestamp":...}} }
```
- **PositionReport** → MMSI (`UserID`), lat, lon, `Sog`, `Cog`, `NavigationalStatus`, timestamp.
- **ShipStaticData** → `Name`, `Type`, `ImoNumber`, `Destination`, `Eta`, `Dimension(A/B/C/D)`.

### 4. Normalize + persist (Vraj's schema)
- Upsert `vessels` (identity + last_* fields + destination/eta from ShipStaticData).
- Append `position_reports` (set `source='live'`).
- Batch writes (e.g., flush every N msgs / 1s) to avoid hammering Postgres.

### 5. Auto-reconnect + health
- Wrap the WS loop with **exponential backoff** reconnect; re-send subscription on every reconnect.
- Watch your read loop so the aisstream send-queue never backs up (their health monitor disconnects oversized queues). Log msgs/min per port.

### 6. Raw-capture (replay) recorder
- Tee every raw inbound message to `/data/captures/<port>_<date>.jsonl`. This gives us a **real** captured window to replay deterministically during judging (SRS FR-5; demo fallback). Mark replayed rows `source='replay'` when re-fed (Day 2).

### 7. Quick sanity check
- Confirm real, recognizable vessels appear (cross-check an MMSI on a public AIS site). Log a 1-line/min summary: `LA/LB: 142 msgs, 38 vessels`.

## Definition of Done
- [ ] Service connects, subscribes < 3s, and streams real positions for 2–3 ports.
- [ ] `vessels` + `position_reports` populating with live data (`source='live'`).
- [ ] Auto-reconnect proven (kill network, recovers).
- [ ] Raw capture file growing in `/data/captures/`.
- [ ] No synthetic data anywhere.

## Dependencies
- **Needs:** Postgres (Rohan/Neon) + `vessels`/`position_reports` schema (Vraj) — **lock these columns first thing**.
- **Provides:** the live vessel stream that Day-2 disruption detection + the Sentinel agent consume; the replay capture for the demo.

## Gate contribution
Owns gate item 4 (live AIS data flowing into the DB, auto-reconnecting).
