# Day 3 — Vraj · Real BoL (carryover) + Carrier-vs-Shipper Dispute Grounding
**Freight-Room · Wednesday, June 17, 2026**

> Your tariffs + cost engine landed Day 2 — but the **bills of lading still aren't loaded**, so `resolve_affected_parties()` returns nothing and the Sentinel's seed has an empty "Affected Importers" list. That's the single most convincing detail in the demo ("we know which *real* importers' cargo is on that delayed ship"), so it's **priority 1 today**. Then you ground the carrier-vs-shipper dispute in real **FMC** rules + tariffs so the negotiation argues from facts, not vibes — and you fix the carrier agent's invented-tariff fallback (a no-fake-data violation).

## Objective
1. **Load real DLP BoL** → `bol_records` + `bol_lane_importer_index` so real importers resolve for the demo vessel/lane.
2. **Dispute grounding**: real FMC D&D invoicing-rule facts + tariff coverage for the demo carrier/port/equipment.
3. **Fix the invented-tariff fallback** in `agents/carrier/main.py` (truthful like Finance).

## Prereqs
- `backend/bol_loader.py`, `backend/bol_utils.py` (`make_lane_key`), `backend/affected_party_resolver.py`, `backend/models.py` (`BolRecord`, `BolLaneImporterIndex`, `TariffRate`), `backend/cost.py`.
- Kelin's likely demo vessel/lane (LA/LB container ship) — target BoL coverage there.

## Tasks

### 1. Load real bills of lading (carryover — priority 1)
- Pull the **Data Liberation Project — CBP Bills of Lading** FOIA dataset. Map → `BolRecord` (importer/consignee, shipper, `vessel_name`, `voyage`, `carrier`, `container_number`, `arrival_port`, `foreign_port`, `arrival_date`, `cargo_desc`); set `source` + `source_url`; honor `manifest_confidential`. Use/extend `bol_loader.py`; compute `lane_key`.
- **Critical:** the rows must cover the **vessel name(s)** Kelin's detector/replay will actually flag, or `resolve_affected_parties(vessel=<name>, arrival_port=<port>)` returns empty. Align vessel names with Kelin's curated replay today.

### 2. Build the lane→importer index
- Aggregate `bol_records` → `bol_lane_importer_index` (importer_name, vessel_name, carrier, arrival_port, lane_key, `shipment_count`, first/last arrival, `sample_bol_ref`, `basis`). This powers pre-arrival inference (already flagged `inferred=true` by the resolver).
- Verify end-to-end: run `resolve_affected_parties()` for the demo vessel → real importers come back with truthful `basis`.

### 3. Dispute grounding (FMC + tariff coverage)
- Ensure `tariff_rates` has rows for the **demo carrier/port/equipment** so `compute_dd_exposure()` and the Carrier agent return real numbers (Day-2 loaded Maersk LA/LB — confirm it matches the demo carrier).
- Add a small **FMC dispute-facts** resource (`backend/fmc_rules.py` or a short doc the Carrier/shipper agents cite): the OSRA **Detention & Demurrage invoicing rule** essentials — the 13 required invoice elements, who may be billed, and the dispute/refund timeline. Real, cited (FMC final rule). This is what the carrier-vs-shipper exchange argues over.

### 4. Fix the invented-tariff fallback (C1)
- `agents/carrier/main.py` currently fabricates `carrier="NYK"/port="Honolulu"` and a `$150` tariff when the DB has no match (lines ~53, ~91-96). Make it **truthful** like Finance: if no `TariffRate` matches, the carrier states "no published tariff on file for this lane" and argues from the FMC rule facts instead of inventing numbers. Coordinate the exact change with Varun (carrier owner).

## Definition of Done
- [ ] Real DLP BoL loaded; `bol_lane_importer_index` built; `resolve_affected_parties()` returns **real importers** for the demo vessel (inference flagged).
- [ ] `tariff_rates` covers the demo carrier/port/equipment; `compute_dd_exposure()` returns real cost there.
- [ ] FMC dispute-facts resource available + cited by the carrier/shipper exchange.
- [ ] Carrier agent no longer invents tariff terms (truthful fallback).
- [ ] No fabricated importers, vessels, carriers, or rates (C1).

## Dependencies
- **Needs:** demo vessel/lane alignment with Kelin; carrier-agent change coordinated with Varun.
- **Provides:** real importers → the seed + dashboard; real tariff/FMC grounding → the dispute sub-flow.

## Gate contribution
Owns gate item 4 (real affected importers) and the grounding behind item 5 (real carrier↔shipper dispute).
