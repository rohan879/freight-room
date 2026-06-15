# Day 1 — All-Hands Index & Coordination Contract
**Freight-Room · Band of Agents Hackathon**
**Day 1 = Monday, June 15, 2026** (Build days June 15–18; submit Fri June 19 ~11 AM ET)
**Theme: Foundation & De-risk — prove the risky assumptions, lay the rails everyone builds on.**

> One doc per person in this folder. Read your own doc + this index. The **critical path is the Band recruitment spike (Dhruv + Varun)** — everything else is foundation that widens around it.

## Who does what today
| Person | Day-1 role | Owns | Doc |
|---|---|---|---|
| **Dhruv** | Band Integration Lead (critical path) | Band spike A (LangGraph agent + wrapper), recruitment go/no-go | `Dhruv_Band-Integration-Lead.md` |
| **Varun** | Band Spike Pair | Second-framework agent, empirical Band API findings | `Varun_Band-Spike-Pair.md` |
| **Rohan** | Infra & Repo Lead | Monorepo, hosted Postgres+Redis (Neon/Upstash), CI, deploy, secrets | `Rohan_Infra-Repo-Lead.md` |
| **Manush** | AIS Ingestion Lead | Live aisstream feed → DB, reconnect, replay recorder | `Manush_AIS-Ingestion-Lead.md` |
| **Vraj** | Data Sources & Schema | DB schema/migrations, public BoL dataset, resolver stub | `Vraj_Data-Sources-Schema.md` |
| **Chaitanya** | Partner Tech & Models | AI/ML API routing, Featherless classifier, model map | `Chaitanya_Partner-Tech-Models.md` |

## Morning all-hands (first 30–45 min, everyone)
1. Create accounts: **Band** (app.band.ai), **lablab.ai**, join both **Discords**.
2. Redeem/claim credits and post keys to the shared secret store (see below):
   - **Band Pro:** promo `BANDHACK26` (Manage Billing → Pro → Add promotion code).
   - **Featherless:** promo `BOA26` (via setup guide).
   - **AI/ML API:** claim the per-person coupon through lablab.
3. Skim the **Band hacker guide** + `docs.band.ai` (connect-remote-agent, API intro).
4. Agree the two **coordination contracts** below. Then split to your own doc.

## Coordination Contract A — Secrets & config
- **Shared secret store:** Rohan sets one up Day-1 AM (private repo `secrets.md`, 1Password, or pinned Discord thread — never commit real keys).
- Keys needed today: `BAND_API_KEY`+`BAND_AGENT_ID` (per agent), `AISSTREAM_API_KEY`, `AIMLAPI_KEY`, `FEATHERLESS_KEY`, `OPENAI_API_KEY` (fallback).
- Every service reads config from `.env` (gitignored). Rohan provides `.env.example` with all placeholders.
- Band env (from SDK docs): `THENVOI_REST_URL=https://app.band.ai/`, `THENVOI_WS_URL=wss://app.band.ai/api/v1/socket/websocket`.

## Coordination Contract B — Database schema (agree by 11 AM)
**Vraj owns the schema; Manush + ingestion depend on it — lock `vessels` + `position_reports` columns FIRST so Manush isn't blocked.**
Minimum Day-1 tables (full set in SRS §6.1):
- `vessels(mmsi PK, name, type, imo, dim_a..d, last_lat, last_lon, last_sog, last_nav_status, destination, eta, updated_at)`
- `position_reports(id PK, mmsi FK, lat, lon, sog, cog, nav_status, ts, source)`  ← `source` = `'live'|'replay'`
- `bol_records(...)` (Vraj, from DLP dataset)
Shared `models.py` (SQLAlchemy) is the single source of truth — Vraj publishes it, everyone imports it.

## Repo layout (Rohan creates AM)
```
/backend   FastAPI app, settings, db, redis
/agents    per-agent services + /agents/band_lib (shared Band wrapper — Dhruv)
/frontend  Next.js + TS + Tailwind
/infra     .env.example, deploy config (railway/render + vercel)
/data      datasets (gitignored)
/.docs      this SRS + Day1_Tasks
```

## END-OF-DAY GATE (Day 1 is "done" when ALL are true)
- [ ] **Band recruitment answer LOCKED** — runtime `thenvoi_add_participant` works, OR consent-join fallback chosen and proven. (Dhruv+Varun)
- [ ] **≥2 agents on ≥2 frameworks exchange messages in a Band room.** (Dhruv+Varun)
- [ ] **Repo cloneable + local run** (backend+frontend) against hosted Neon (Postgres) + Upstash (Redis); hello-world deployed. (Rohan)
- [ ] **Live AIS positions landing in Postgres** for 2–3 ports, auto-reconnecting. (Manush)
- [ ] **Schema migrated + `models.py` shared + BoL sample loaded.** (Vraj)
- [ ] **Both partner APIs validated; `model_router` + Featherless classifier prototype working.** (Chaitanya)

> If the spike is RED, do not proceed to Day 2 architecture — regroup on the fallback. Everything downstream assumes the gate is green.
