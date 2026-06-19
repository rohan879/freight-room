# Freight-Room Backend

FastAPI backend for the Freight-Room war room. The backend owns the shared
SQLAlchemy schema, Postgres connection, Redis room-event bridge, and utility
scripts used by ingestion/agents.

## Schema and Migrations

Vraj's Day 1 schema lives in `models.py`. The first Alembic migration creates:

- `vessels` and `position_reports` for AIS ingestion
- `bol_records` and `bol_lane_importer_index` for public bill-of-lading lookup
- `disruption_events`, `affected_parties`, `tariff_rates`
- `incidents`, `participants`, `options`, `votes`, `dissent`, `decisions`, `dossiers`

Run migrations from this directory:

```bash
alembic upgrade head
```

If using the repo's preferred runner:

```bash
uv run alembic upgrade head
```

## Live AIS Ingestion

`ais_ingestion.py` maintains a persistent, bbox-filtered WebSocket to
aisstream.io and persists real vessel data to Postgres: `vessels` is upserted
(identity + `last_*` fields), `position_reports` is appended with `source='live'`.
It auto-reconnects with exponential backoff and tees every raw inbound message to
`/data/captures/<port>_<date>.jsonl` so we always have a real window to replay
during judging (SRS FR-1/2/5; no synthetic data, C1).

Monitored ports + bounding boxes / anchorage polygons live in `ports.py`
(LA/Long Beach, NY/NJ, Singapore).

Set `AISSTREAM_API_KEY` in `.env`, then run from this directory:

```bash
python ais_ingestion.py                 # live -> Postgres + raw capture
python ais_ingestion.py --duration 120  # bounded run (sanity check)
python ais_ingestion.py --no-db         # capture-only (no DB writes)
python ais_ingestion.py --no-capture    # DB-only (no capture file)
```

It logs a per-port `msgs / vessels` summary every 60s. Replaying captured
windows back into Postgres with `source='replay'` is a Day-2 task.

## Public BoL Loading

Place a real public CBP bill-of-lading CSV in `/data` and run:

```bash
python bol_loader.py ../data/<real-bol-sample>.csv \
  --source dlp_cbp_bol \
  --source-url "<public dataset URL>" \
  --limit 5000
```

The loader skips rows marked confidential where detectable and rebuilds
`bol_lane_importer_index` after loading.

## Affected-Party Resolver

`affected_party_resolver.py` exposes:

```python
resolve_affected_parties(session, vessel, voyage=None, carrier=None, arrival_port=None)
```

It returns real importers from `bol_records` or the aggregate lane index. By
default results are marked `inferred=True`, because pre-arrival importer mapping
is historical inference rather than a confirmed current manifest.

## D&D Tariffs and Cost Helper

Load cited carrier demurrage/detention rows into `tariff_rates`:

```bash
python tariff_loader.py ../data/<real-tariffs>.csv --replace
```

Expected CSV columns are flexible aliases for:

- `carrier`
- `port`
- `equipment`
- `free_days`
- `tier`
- `per_day_rate`
- `source_url`

`cost.py` exposes:

```python
await compute_dd_exposure(session, carrier, port, equipment, days)
```

The helper uses only cited `tariff_rates` rows. If no row matches, it returns
`available=False` with a basis explaining that no cost was inferred.

## FMC Dispute Facts

`fmc_rules.py` exposes a small cited rule-facts resource for carrier/shipper
demurrage-and-detention disputes:

```python
from fmc_rules import fmc_dispute_facts_text, fmc_source_urls
```

Carrier-facing agents should cite these facts when arguing invoice timing,
mitigation/refund/waiver windows, invoice-content requirements, and the current
post-set-aside caveat. They should not invent tariff rates or rely on stale rule
claims when `compute_dd_exposure()` returns `available=False`.
