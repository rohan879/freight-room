# Freight-Room — Cross-Company Supply-Chain Disruption War Room

> When a ship goes late, the cost clock starts — and the people who need to react work in different companies, tools, and inboxes. **Freight-Room** is a multi-agent system where specialized AI agents, built on **different frameworks** and owned by different parties, **discover each other, convene in a Band room, negotiate a recovery plan with real demurrage costs, and hand a single recommendation to a human for approval** — leaving a regulator-grade audit trail behind.

Built for the **Band of Agents Hackathon** (June 2026). Band is the load-bearing coordination layer: every handoff, recruitment, and shared-context exchange happens **through Band**.

- **Landing page:** https://freight-room.vercel.app — overview + CTA into the console.
- **Live console:** https://freight-room.vercel.app/console — the war-room dashboard (map, Band feed, options, human gate).
- **Backend:** https://freight-room-backend.up.railway.app

---

## The problem
Ocean carriers billed **$15.4B in demurrage & detention (D&D) charges** between 2020–2025, at **$150–250/container/day**. When a vessel is delayed or stuck at anchor, recovery requires logistics, procurement, finance, the carrier, and customer-facing teams to coordinate fast — today that's phone tag and email across company boundaries. Freight-Room turns that scramble into a coordinated, auditable, agent-driven workflow.

## What it does (end to end, on real data)
1. **Detects** a real disruption from a **live AIS** vessel feed (anchorage dwell / ETA slip).
2. A **Sentinel** agent opens a **Band room** and **recruits at runtime** only the agents relevant to the incident.
3. It resolves the **real importers** whose cargo is affected from **public U.S. Customs bills of lading**.
4. Agents **negotiate structured recovery options** through Band (@mention handoffs), each annotated with **real D&D cost** from the published Maersk tariff.
5. A **quorum vote** + an adversarial **Dissent** agent produce **one recommendation with recorded dissent**.
6. A human **Ops Manager approves/rejects** in the dashboard — the decision is posted back into the Band room.
7. A one-page **audit dossier** (HTML/JSON) is generated from the full record.

## Architecture

```mermaid
flowchart LR
  AIS[Live AIS - aisstream.io] --> DET[Detector]
  DET -- "Redis: disruptions" --> SEN[Sentinel agent]
  BOL[(Public BoL - US Customs)] --> SEN
  TAR[(Maersk D&D tariff)] --> COST[Cost engine]

  subgraph BAND[BAND ROOM - coordination layer]
    SEN -->|create room + recruit| LOG[Logistics - LangGraph]
    SEN --> CAR[Carrier - PydanticAI]
    SEN --> FIN[Finance - PydanticAI]
    SEN --> PRO[Procurement - CrewAI]
    SEN --> CUS[Customer-Impact - PydanticAI]
    SEN --> DIS[Dissent - PydanticAI]
    LOG <-->|@mention handoffs| FIN
    CAR <--> FIN
    PRO <--> FIN
  end

  COST --> FIN
  BAND -- "Redis: room_events" --> BE[FastAPI /ws]
  BE -- WebSocket --> UI[War-Room Dashboard]
  UI -- "POST /decision" --> BE
  BE -- "Redis: decisions" --> SEN
  UI --> DOS[Audit Dossier - HTML/JSON]
```

**Band is load-bearing, not a wrapper:** the room *is* the incident; which agents join is decided **at runtime** from the affected cargo; all negotiation/handoffs are @mention messages through Band; the room history is the system of record for the dossier.

## The agent cast (3 frameworks, per-role models)
| Agent | Framework | Model (via partner) | Role |
|---|---|---|---|
| **Sentinel** | LangGraph | gpt-4o (AI/ML API) | Detects, opens room, recruits, seeds context, tallies the quorum, drives phases |
| **Logistics** | LangGraph | gpt-4o (AI/ML API) | Proposes reroute / hold / expedite / transship options |
| **Carrier** | PydanticAI | claude-sonnet-4-6 (AI/ML API) | Carrier counter-position, grounded in real tariff + FMC invoicing rules |
| **Finance** | PydanticAI | mistral-nemo (AI/ML API) | Annotates each option with **real D&D cost** from the Maersk tariff |
| **Procurement** | **CrewAI** | AI/ML API | Alternate-supply / substitution options for at-risk cargo |
| **Customer-Impact** | PydanticAI | AI/ML API | Downstream order/SLA impact for the real importers |
| **Dissent** | PydanticAI | gemma-3-4b-it (AI/ML API) | Adversary: attacks the leading option before the human sees it |
| _Event-severity classifier_ | — | **Qwen2.5-1.5B (Featherless)** | Specialist OSS model scoring disruption severity |

## No fabricated data (constraint C1)
Every input is live or real-historical from a verifiable public source: **AIS** vessel positions (aisstream.io), **importers** from public U.S. Customs bills of lading (19 CFR §103.31), **D&D costs** from the published Maersk U.S. import tariff, and **dispute grounding** from the FMC D&D invoicing rule. Pre-arrival importer associations are explicitly labelled `inferred`; model-generated text is labelled as such.

## Partner technology
- **AI/ML API** — a per-agent-role **model router** (`agents/band_lib/model_router.py`): each role pulls a different frontier model through one OpenAI-compatible endpoint (`client_for(role)`).
- **Featherless** — the event-severity **classifier** (`backend/classifier.py`) runs a specialist open-source model (Qwen2.5-1.5B) on serverless inference.

See [`.docs/Model_Map.md`](.docs/Model_Map.md).

## How it maps to the judging criteria
- **Application of Technology** — Band rooms, runtime discovery + recruitment, @mention handoffs, shared structured context, task-state, and the room history as the audit source.
- **Presentation** — a live war-room dashboard makes every agent, handoff, cost, and the human gate legible.
- **Business Value** — quantified D&D exposure, faster cross-party recovery, a compliance-grade decision record.
- **Originality** — event-triggered, cross-company, negotiation + quorum + recorded dissent + human gate, across 3 agent frameworks.

---

## Tech stack
FastAPI · Neon (Postgres) · Upstash (Redis) · Next.js + MapLibre GL · Band SDK (`band`) with LangGraph / PydanticAI / CrewAI adapters · AI/ML API · Featherless.

## Project structure
- `backend/` — FastAPI, detector, cost/tariff engine, resolver, classifier, **dossier**, events bridge
- `agents/` — Sentinel + 6 negotiating agents + `band_lib` (Band wrapper) + `registry`/`protocol`
- `frontend/` — Next.js war-room dashboard
- `infra/` — deployment + environment configuration
- `.docs/` — SRS, Model_Map, Band API findings, per-day task plans, submission package

## Development setup
**Prereqs:** Python 3.12+ ([uv](https://docs.astral.sh/uv/)), Node 22+. Hosted Neon + Upstash (no Docker).

```bash
git clone https://github.com/rohan879/freight-room.git
cp infra/.env.example .env     # fill in Band, AISSTREAM, AIMLAPI, FEATHERLESS, DATABASE_URL, REDIS_URL
uv run python infra/sanity_check.py   # verify Neon + Upstash reachable
```

> Every Band agent must be registered as a **distinct** remote agent under one Band account, with `BAND_AGENT_ID_<ROLE>` / `BAND_API_KEY_<ROLE>` set in `.env` (roles: sentinel, logistics, carrier, finance, procurement, customer_impact, dissent).

### Run it
```bash
# Frontend
cd frontend && npm install && npm run dev      # http://localhost:3000

# Backend + detector + all 7 agents (separate shell), via Procfile.dev
make run-all
```
Useful `make` targets: `run-backend`, `run-detector`, `run-sentinel`, `run-logistics`, `run-carrier`, `run-finance`, `run-procurement`, `run-customer-impact`, `run-dissent`, `run-agents` (all 7).

### Trigger a demo disruption (real captured AIS window)
```bash
python backend/replay.py data/captures/<port>_<date>.jsonl --speed 20
# or: POST /demo/replay { "file_path": "data/captures/<port>_<date>.jsonl" }
```

### Audit dossier
Once an incident is approved/rejected: `GET /incidents/{id}/dossier` (printable HTML) or `?format=json`. Also a **Download Audit Dossier** button appears on the dashboard.

## Conventions
- **Branching:** `feature/description` or `fix/description`.
- **Commits:** small, atomic, clear messages.
- **PRs:** all changes via PR; require at least one approval.
- **Formatting:** `ruff` (Python), `prettier` (JS/TS).

## Deployment
- **Backend (Railway):** https://freight-room-backend.up.railway.app — set root dir `backend`, add `DATABASE_URL`/`REDIS_URL` (+ agent/partner keys), Nixpacks build.
- **Frontend (Vercel):** https://freight-room.vercel.app — set root dir `frontend`, add `NEXT_PUBLIC_WS_URL` + `NEXT_PUBLIC_API_URL`.

## License
MIT
