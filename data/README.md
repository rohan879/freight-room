# Data Directory

This directory is for local, real datasets only. The repo intentionally ignores
data files so we do not accidentally commit large files or restricted records.

## Vraj Day 1 BoL Sample

Use a real public CBP bill-of-lading CSV, preferably from the Data Liberation
Project CBP Bills of Lading FOIA bulk dataset.

Expected columns can be named flexibly; `backend/bol_loader.py` recognizes
common aliases for:

- `bol_ref`
- `importer_name`
- `consignee_name`
- `shipper_name`
- `cargo_desc`
- `vessel_name`
- `voyage`
- `carrier`
- `container_number`
- `arrival_port`
- `foreign_port`
- `arrival_date`
- `manifest_confidential`

Load the sample from `backend`:

```bash
python bol_loader.py ../data/<real-bol-sample>.csv \
  --source dlp_cbp_bol \
  --source-url "<public dataset URL>" \
  --limit 5000
```

No fabricated vessels, importers, shipments, tariffs, or costs should be placed
here. If a row appears confidential or redacted, skip it.

## Day 1 AIS Captures

`backend/ais_ingestion.py` writes raw aisstream.io messages to
`data/captures/<port>_<date>.jsonl` (created at runtime, gitignored). Each line
is one untouched aisstream envelope, partitioned by monitored port. These are
real captured windows used for the deterministic historical-replay demo
(SRS FR-5). Re-feeding them into Postgres with `source='replay'` is a Day-2 task.
