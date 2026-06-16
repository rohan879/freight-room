# Day 1 — Vraj · Data Sources & Schema
**Freight-Room · Monday, June 15, 2026**

> You own the database schema (the contract everyone codes against) and you procure the **real public bill-of-lading data** that lets Freight-Room name actual importers affected by a delayed ship — the detail that makes judges lean in, and the one we must keep strictly real (SRS constraint C1). You also stub the affected-party resolver for Day 2.

## Objective
1. Design + migrate the Postgres schema; publish a shared `models.py`.
2. Procure + load a real public **BoL dataset**; build the importer↔lane index.
3. Stub `resolve_affected_parties()` for Day-2 wiring.

## Prerequisites
- Rohan's hosted Postgres (Neon) reachable. **Manush is blocked on your `vessels`/`position_reports` columns — deliver those FIRST (by ~11 AM).**
- Alembic (migrations), SQLAlchemy.

## Tasks

### 1. Lock the core tables (unblock Manush immediately)
Publish `vessels` + `position_reports` first (columns in `00_All-Hands_Index.md` Contract B), then the rest of SRS §6.1:
- `disruption_events`, `affected_parties(event_id, importer_name, cargo_desc, bol_ref, inferred BOOL, basis)`, `tariff_rates`, `incidents`(maps to band_room_id), `participants`, `options`, `votes`, `dissent`, `decisions`, `dossiers`.
- Put **provenance** columns where data enters: `source`, `inferred`, `basis`, `source_url`, `captured_at`.

### 2. Shared `models.py` (single source of truth)
- SQLAlchemy models in a shared package importable by `/backend`, `/agents`, and ingestion. Coordinate the path with Rohan. Wire Alembic; apply the first migration to the Neon Postgres.

### 3. Procure the public BoL dataset
- Primary: **Data Liberation Project — CBP Bills of Lading (FOIA bulk dataset)** — cleanest, ToS-safe bulk option.
- Secondary (verify ToS before any automated use): Port Examiner / ImportInfo lookups.
- Statutory basis to cite in the dossier/UI: inbound ocean manifests are public record under **19 U.S.C. §1431 / 19 CFR §103.31**.
- Inspect columns: consignee/importer, shipper, **vessel name / voyage**, carrier, container, commodity, arrival port, date. Load a representative sample into `bol_records` in `/data` (gitignored).

### 4. Build the importer ↔ vessel/voyage/lane index
- Index that, given a vessel (by name/MMSI→name) or a carrier+lane, returns the **real importers historically on that route**.
- This is the basis for **pre-arrival** affected-party identification. Per C1/A5 it is an **inference** (manifests publish at/after arrival), so every such association must carry `inferred=true` + `basis` (e.g., "importer X shipped on this carrier/lane in N of last M sailings"). Never present inference as fact.

### 5. Resolver stub for Day 2
```python
def resolve_affected_parties(vessel, voyage=None) -> list[AffectedParty]:
    # returns real importers from bol_records;
    # pre-arrival matches flagged inferred=True with basis text
    ...
```
- Return real rows now (even if matching is coarse); Day 2 wires it to `DisruptionEvent`.

### 6. (If time) Honor confidentiality
- Note/skip importers who filed **manifest confidentiality** where detectable (SRS FR-9), and make the resolver degrade gracefully when a voyage has no BoL coverage.

## Definition of Done
- [x] `vessels` + `position_reports` columns delivered to Manush early AM.
- [x] Full schema authored in `backend/models.py`; first Alembic migration added.
- [x] Full schema migrated to Neon Postgres.
- [x] Real public BoL smoke sample loaded into `bol_records` from Port Examiner example page; no fabricated sample was committed.
- [x] Importer↔lane index code added in `backend/bol_loader.py`.
- [x] `resolve_affected_parties()` stub added in `backend/affected_party_resolver.py`; returns BoL-backed importers with pre-arrival matches flagged `inferred=True`.

## Vraj Handoff Notes

- Shared schema source: `backend/models.py`.
- Migration: `backend/migrations/versions/20260615_0001_initial_schema.py`.
- BoL loader: `backend/bol_loader.py`.
- Resolver: `backend/affected_party_resolver.py`.
- Data contract: `data/README.md`.

Run order once the backend environment is available:

```bash
cd backend
alembic upgrade head
python bol_loader.py ../data/<real-bol-sample>.csv --source dlp_cbp_bol --source-url "<public dataset URL>" --limit 5000
```

Current smoke sample:

```bash
python bol_loader.py ../data/portexaminer_smoke_sample.csv \
  --source port_examiner_public_example \
  --source-url "https://portexaminer.com/trade-data/suntory-liquors-limited-japan-food-hawaii-inc/nyks0066005760/"
```

For the demo, replace or supplement this with a larger ToS-safe bulk sample if
Rohan/team can provide the Data Liberation Project dataset link.

## Dependencies
- **Needs:** Postgres + shared-package location (Rohan).
- **Provides:** schema/`models.py` to **everyone**; the BoL index + resolver to Day-2 detection/Sentinel.

## Gate contribution
Owns gate item 5 (schema migrated + `models.py` shared + BoL sample loaded); unblocks Manush on gate item 4.
