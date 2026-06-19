# Freight-Room — Dress-Rehearsal Runbook (Day 4)

Exact steps to run the full system end-to-end and get a clean demo. Readiness below was **verified live on June 18, 2026** with `infra/preflight.py` + `backend/verify_demo_data.py`.

## Current readiness
| Check | Status |
|---|---|
| Neon Postgres | ✅ connected |
| Upstash Redis | ✅ connected |
| AISSTREAM / AI/ML API / Featherless keys | ✅ present + **live** (gpt-4o + Qwen2.5-1.5B both responded) |
| Band agents distinct + one account | ✅ **6 of 7** distinct under one account (`bhandari.varun04`) |
| **Dissent Band agent** | ❌ **not registered** — reuses carrier creds (the one Band fix) |
| MAERSK DAMIETTA BoL → importer + D&D cost | ✅ resolves `KUEHNE + NAGEL, INC.` + `$900 / 7 days` (cited Maersk tariff) |
| Real AIS capture to replay | ❌ none in `data/captures/` until you run one (Step 3) |

Re-run anytime:
```bash
cd backend && uv run python ../infra/preflight.py --probe-models   # env + 7 agents + keys
cd backend && uv run python verify_demo_data.py                    # importer + tariff + capture
```

---

## Step 1 — Register the Dissent agent (the only hard Band step) · ~5 min · browser
1. Go to **app.band.ai/agents → New Agent → Remote Agent**. Name it `dissent-agent`. Make sure it's the **same Band account** as the others (`bhandari.varun04`).
2. Copy its **API key** and **Agent UUID**.
3. Add to `.env` (root):
   ```
   # Dissent Agent
   BAND_AGENT_ID_DISSENT=<uuid>
   BAND_API_KEY_DISSENT=<key>
   ```
4. Re-run preflight → the carrier/dissent **DUPLICATE** lines should turn green.

> (Optional cosmetic) Sentinel currently runs under the old `carrier-spike` identity via the generic `BAND_AGENT_ID`. It works and is distinct. To clean it up, register a `sentinel-agent` and set `BAND_AGENT_ID_SENTINEL`/`BAND_API_KEY_SENTINEL`.

---

## Step 2 — Pick the demo vessel (honest-data decision)
Your cost engine = **Maersk US-import container demurrage at LA/LB**; your BoL = **US customs (container imports)**. The live AIS check on June 18 found **no Maersk container ship anchored at LA/LB** (only a tanker, STI MILLENNIA); the real container congestion is at **Singapore** (which has no US BoL). So pick one — each is fully real, with a different tradeoff:

| Option | Disruption (live AIS) | Importers (BoL) | Cost (tariff) | Verdict |
|---|---|---|---|---|
| **A. Singapore container ship** (e.g. ALPINE SPIRIT) | ✅ real container dwell | ⚠️ none (US BoL ≠ Singapore transshipment) | ⚠️ US tariff is LA-specific | Strongest disruption; importer panel honest-empty |
| **B. LA/LB STI MILLENNIA** (tanker, anchored now) | ✅ real US-port dwell | ✅ load its real US BoL (Step 4) | ⚠️ Maersk *container* tariff ≠ tanker | Real US importers; cost framing softer |
| **C. MAERSK DAMIETTA** | ❌ vessel not broadcasting today (2014 record) | ✅ loaded (KUEHNE+NAGEL) | ✅ loaded ($900) | Use only as a *historical-lane* example, not a live disruption |

**Recommendation:** demo **Option A** (a real anchored Singapore container ship) for the cleanest *disruption + negotiation + D&D narrative*, and state plainly that US importer resolution only applies to US arrivals (honest — it's a true property of the data). If you specifically need the **Affected Importers panel populated with real names**, do **Option B** and load STI MILLENNIA's real BoL in Step 4. Avoid Option C as the live trigger.

> Re-check what's anchored right now (positions change):
> ```bash
> cd backend && uv run python ais_ingestion.py --duration 60 --no-db
> # then inspect data/captures/*.jsonl for vessels with low SOG in an anchorage
> ```

---

## Step 3 — Capture a real AIS window to replay
Capture long enough that a dwell accrues (the detector needs ≥ `DWELL_THRESHOLD_MINUTES`, default 45). For a demo, capture ~10–15 min of an already-anchored vessel **and** lower the threshold so it fires fast:

```bash
cd backend
# Port capture (catches everything in the monitored bboxes incl. anchored ships):
uv run python ais_ingestion.py --duration 900            # ~15 min -> data/captures/<port>_<date>.jsonl

# OR track one specific vessel anywhere by MMSI (new --mmsi flag):
uv run python ais_ingestion.py --duration 900 --mmsi <MMSI>
```
Set the detector to fire on a short dwell for the demo (the vessel is genuinely anchored; you're only lowering the bar):
```bash
# in .env
DWELL_THRESHOLD_MINUTES=2
```

---

## Step 4 — (Option B only) Load the demo vessel's real BoL
If you chose a vessel whose importers aren't loaded yet, pull its real public BoL and load it:
1. Look it up on **Port Examiner** (or the DLP dataset) → save a CSV with consignee/importer, vessel_name, carrier, container, arrival_port.
2. Load + verify:
   ```bash
   cd backend
   uv run python bol_loader.py ../data/<vessel>_bol.csv --source port_examiner_public --source-url "<url>" --limit 5000
   uv run python verify_demo_data.py --vessel "<VESSEL NAME>" --port "<US PORT>"
   ```
   It must print the real importer(s) before you proceed.

---

## Step 5 — Preflight (must be all green)
```bash
cd backend && uv run python ../infra/preflight.py --probe-models
cd backend && uv run python verify_demo_data.py --vessel "<demo vessel>" --port "<port>"
```

## Step 6 — Launch the whole system
Two shells (Neon + Upstash are hosted, no Docker):
```bash
# Shell 1 — frontend
cd frontend && npm install && npm run dev          # http://localhost:3000

# Shell 2 — backend + detector + all 7 agents (Procfile.dev via honcho/overmind/foreman)
make run-all
```
If you don't have a process manager: run `make run-backend`, `make run-detector`, and each `make run-<agent>` (sentinel, logistics, carrier, finance, procurement, customer-impact, dissent) in separate shells.

Watch the logs: each agent should print `Connected successfully`, the Sentinel should subscribe to `disruptions` + `decisions`.

## Step 7 — Trigger, watch, approve, dossier
1. **Trigger** the disruption from your captured window:
   ```bash
   cd backend && uv run python replay.py ../data/captures/<file>.jsonl --speed 20
   # or: POST http://localhost:8000/demo/replay  { "file_path": "data/captures/<file>.jsonl" }
   ```
2. **Watch** http://localhost:3000 — the map flies to the disrupted vessel, the Band room forms, agents are recruited (3 frameworks), options appear with **real D&D cost**, the **quorum vote** picks a recommendation, the **Dissent** badge shows if contested.
3. **Approve** in the Ops Manager gate (a reason is required). The decision posts back into the Band room; phase flips to Approved.
4. **Download Audit Dossier** (button on the locked-decision panel, or `GET /incidents/{id}/dossier`).
5. **Time it** — target ~3 minutes detect→approve. Record a **fallback screen capture** in case the live run fails on stage.

---

## Troubleshooting
| Symptom | Fix |
|---|---|
| preflight: carrier/dissent DUPLICATE | Register the Dissent agent (Step 1). |
| Agent never wakes on a handoff | It wasn't @mentioned, or two agents share one Band id (preflight catches this). |
| "Affected Importers" empty | The detected vessel name has no loaded BoL — Step 4, or pick a vessel that's covered. |
| Detector never fires | Capture longer, or lower `DWELL_THRESHOLD_MINUTES`; confirm the vessel is inside an anchorage polygon (`ports.py`). |
| Dashboard feed empty | Backend `room_events` listener down, or `NEXT_PUBLIC_WS_URL`/`NEXT_PUBLIC_API_URL` not pointed at the backend. |
| Recommendation missing at the gate | Quorum hasn't run — it appears at phase `awaiting_approval` after the Sentinel tallies votes. |
| Cost shows "None" | No tariff matched carrier/port/equipment — expected + honest; only Maersk LA/LB dry is loaded. |
