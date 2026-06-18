# Day 2 — Vraj · Real Data: BoL + Tariffs
**Freight-Room · Tuesday, June 16, 2026**

> You own the schema (`backend/models.py`) and the resolver (`backend/affected_party_resolver.py`, `bol_loader.py`, `bol_utils.py`). Yesterday the resolver had no data behind it. Today you make it **real**: load actual public **bills of lading** so the room names real importers, and load real **carrier D&D tariffs** so Finance's costs are real money. This is the data that makes judges believe it — and it's the layer our no-fake-data rule (C1) most depends on.

## Objective
1. Load a real **DLP CBP bills-of-lading** sample → `bol_records` + build `bol_lane_importer_index`.
2. Load real **carrier D&D tariffs** → `tariff_rates`; ship a `compute_dd_exposure()` cost helper.
3. **Wire `resolve_affected_parties()`** so the Sentinel gets real importers for the demo vessels.

## Prereqs
- `bol_loader.py`, `bol_utils.py` (`make_lane_key`, `parse_date`), `models.py` (`BolRecord`, `BolLaneImporterIndex`, `TariffRate`), `affected_party_resolver.py`.
- Neon DB; the vessels Kelin's detector is most likely to flag (LA/LB container ships) — target BoL coverage there.

## Tasks

### 1. Load real bills of lading (DLP)
- Pull the **Data Liberation Project — CBP Bills of Lading** FOIA dataset (cleanest, ToS-safe bulk). Map columns → `BolRecord` (importer/consignee, shipper, `vessel_name`, `voyage`, `carrier`, `container_number`, `arrival_port`, `foreign_port`, `arrival_date`, `cargo_desc`). Set `source` + `source_url`; honor `manifest_confidential`.
- Use `bol_loader.py` (extend it); compute `lane_key` with `make_lane_key(carrier, foreign_port, arrival_port)`.
- Load enough rows that the **LA/LB** lane has real importers (the demo port). Don't boil the ocean — a focused, real sample beats a full dump.

### 2. Build the lane→importer index
- Aggregate `bol_records` → `bol_lane_importer_index` (importer_name, vessel_name, carrier, arrival_port, lane_key, `shipment_count`, first/last arrival, `sample_bol_ref`, `basis`). This powers **pre-arrival** affected-party inference (flagged `inferred=true` with a `basis` string — already handled in `resolve_affected_parties`).

### 3. Load real carrier D&D tariffs → `tariff_rates`
- From public **Maersk** (US D&D tariff, eff. 2026-01-01) and **Hapag-Lloyd** tariff pages: per-day rate, free days, tier, equipment, port. Insert `TariffRate` rows with `source_url` + `captured_at`. Real numbers only (per-day demurrage is typically ~$150–250/day/container and tiered — use the actual published values).

### 4. `compute_dd_exposure()` cost helper (`backend/cost.py`)
```python
def compute_dd_exposure(carrier, port, equipment, days) -> dict:
    # look up TariffRate; apply free_days + tiered per_day_rate
    # -> {"amount": float, "per_day": float, "free_days": int,
    #     "tier_breakdown": [...], "source_url": str}
```
- This is what Chaitanya's Finance agent calls. Also expose a simple **dollar-meter** value ($/day) for the "do nothing" baseline.

### 5. Wire the resolver into the Sentinel flow
- Confirm `resolve_affected_parties(session, vessel=<name>, carrier=..., arrival_port=...)` returns **real importers** for the demo vessel(s). Coordinate the call signature with Dhruv's Sentinel. Verify `inferred`/`basis` are populated and truthful.

## Definition of Done
- [ ] Real DLP BoL sample loaded into `bol_records`; LA/LB lane has real importers.
- [ ] `bol_lane_importer_index` built; `resolve_affected_parties()` returns real importers (inference flagged).
- [x] Real Maersk LA/LB import demurrage rows loaded into `tariff_rates` from the official U.S. Import Demurrage Tariff PDF. Hapag rows remain optional unless the demo carrier is Hapag.
- [x] `compute_dd_exposure()` added in `backend/cost.py`; returns real DB-backed cost + source, or `available=false` without inference when no tariff matches.
- [ ] No fabricated importers, vessels, or rates (C1).

## Day 2 Implementation Notes

- Tariff CSV loader: `backend/tariff_loader.py`.
- Cost helper: `backend/cost.py`.
- Finance agent now handles missing tariffs truthfully by emitting `cost_delta=null` instead of inventing a value.
- Loaded Maersk source: `https://www.maersk.com/~/media_sc9/maersk/local-information/files/north-america/united-states-of-america/import/us-import-demurrage-tariff-effective-01-jan-2026-v2.pdf`.
- Loaded Maersk rows: Los Angeles + Long Beach, dry containers, 4 free days, Day 5-8 = 300 USD/day, Day 9-13 = 345 USD/day, Day 14+ = 395 USD/day.
- Required manual input only if demo changes carrier: real Hapag tariff rows for the demo carrier/port/equipment, each with a public `source_url`.

## Dependencies
- **Needs:** schema (done); demo vessel/port focus from Kelin.
- **Provides:** real importers → Dhruv's Sentinel seed; real cost helper → Chaitanya's Finance agent. You are the "is this real?" backbone.

## Gate contribution
Owns gate item 5 (real affected importers) and the data behind item 4 (real D&D cost).
