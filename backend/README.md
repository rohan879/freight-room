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
