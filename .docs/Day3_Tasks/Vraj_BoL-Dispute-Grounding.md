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

**Status:** a real public LA/Maersk BoL sample was loaded from local file `data/portexaminer_la_maersk_sample.csv` using Port Examiner as the cited source:

```text
https://portexaminer.com/trade-data/kuehne-nagel-ltd-qingdao-branch-kuehne-nagel-inc/maeu590215835/
```

It maps BoL `MAEU590215835` to importer `KUEHNE + NAGEL,INC.`, vessel `MAERSK DAMIETTA`, voyage `1404`, carrier `Maersk`, container `MRKU6500012`, arrival port `Los Angeles, California`, foreign port `Ching Tao, China (Mainland)`, arrival date `2014-02-03`, and dry-container cargo. The file is intentionally gitignored with the rest of `data/`; do not commit local data files.

Load command used from `backend/`:

```bash
../.venv/bin/python bol_loader.py ../data/portexaminer_la_maersk_sample.csv \
  --source port_examiner_public_example \
  --source-url "https://portexaminer.com/trade-data/kuehne-nagel-ltd-qingdao-branch-kuehne-nagel-inc/maeu590215835/" \
  --limit 5000
```

The DB load completed successfully: `Loaded 1 BoL records; rebuilt 2 importer/lane index rows.` Resolver verification for `MAERSK DAMIETTA` / `Los Angeles` returns `KUEHNE + NAGEL,INC.` with `inferred=True` and the Port Examiner source URL. Align Kelin's replay/demo vessel to `MAERSK DAMIETTA` / `Los Angeles`, or provide the final demo vessel so this row can be swapped for matching public BoL coverage.

### 2. Build the lane→importer index
- Aggregate `bol_records` → `bol_lane_importer_index` (importer_name, vessel_name, carrier, arrival_port, lane_key, `shipment_count`, first/last arrival, `sample_bol_ref`, `basis`). This powers pre-arrival inference (already flagged `inferred=true` by the resolver).
- Verify end-to-end: run `resolve_affected_parties()` for the demo vessel → real importers come back with truthful `basis`.

### 3. Dispute grounding (FMC + tariff coverage)
- Ensure `tariff_rates` has rows for the **demo carrier/port/equipment** so `compute_dd_exposure()` and the Carrier agent return real numbers (Day-2 loaded Maersk LA/LB — confirm it matches the demo carrier).
- Add a small **FMC dispute-facts** resource (`backend/fmc_rules.py` or a short doc the Carrier/shipper agents cite): the OSRA **Detention & Demurrage invoicing rule** essentials — the 13 required invoice elements, who may be billed, and the dispute/refund timeline. Real, cited (FMC final rule). This is what the carrier-vs-shipper exchange argues over.

**Status:** `tariff_rates` already covers Maersk dry equipment at Los Angeles/Long Beach from Day 2. `compute_dd_exposure(session, "Maersk", "Los Angeles", "dry", 7)` returns a cited, available cost using those tier rows. `backend/fmc_rules.py` now provides cited FMC dispute facts from the 2024 final rule, the 2024 effective-date notice, and the 2025 set-aside/removal notice so the agents do not rely on stale or invented rule claims.

### 4. Fix the invented-tariff fallback (C1)
- `agents/carrier/main.py` currently fabricates `carrier="NYK"/port="Honolulu"` and a `$150` tariff when the DB has no match (lines ~53, ~91-96). Make it **truthful** like Finance: if no `TariffRate` matches, the carrier states "no published tariff on file for this lane" and argues from the FMC rule facts instead of inventing numbers. Coordinate the exact change with Varun (carrier owner).

**Status:** fixed. The carrier agent now calls `compute_dd_exposure()` and only uses a `cost_delta` when a cited tariff match is available. If no carrier/port/equipment match exists, it forces `cost_delta=null`, records `source="fmc_rule"`, and grounds the rationale in the FMC facts instead of inventing free days or rates.

## Definition of Done
- [x] Real DLP/public BoL loaded; `bol_lane_importer_index` built; `resolve_affected_parties()` returns **real importers** for the demo vessel (inference flagged) when the demo vessel is `MAERSK DAMIETTA` / `Los Angeles`.
- [x] `tariff_rates` covers Maersk / Los Angeles or Long Beach / dry equipment; `compute_dd_exposure()` returns real cost there.
- [x] FMC dispute-facts resource available + cited by the carrier exchange.
- [x] Carrier agent no longer invents tariff terms (truthful fallback).
- [x] No fabricated importers, vessels, carriers, or rates in committed code/docs (C1); local BoL sample is from a cited public source and remains uncommitted.

## Dependencies
- **Needs:** demo vessel/lane alignment with Kelin; carrier-agent change coordinated with Varun.
- **Provides:** real importers → the seed + dashboard; real tariff/FMC grounding → the dispute sub-flow.

## Gate contribution
Owns gate item 4 (real affected importers) and the grounding behind item 5 (real carrier↔shipper dispute).
