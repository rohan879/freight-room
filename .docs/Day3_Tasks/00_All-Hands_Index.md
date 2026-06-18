# Day 3 — All-Hands Index & Coordination Contract
**Freight-Room · Band of Agents Hackathon**
**Day 3 = Wednesday, June 17, 2026** (Submit Fri June 19 ~11 AM ET)
**Theme: WIDEN TO THE FULL WORKFLOW — bigger room + decision layer + human approval + the real dashboard.**

> Day 2 closed the thin thread: a disruption opens a Band room, agents negotiate structured options with real D&D costs. Today we turn that spine into the **product judges score**: more agents (incl. a new framework), a **quorum + recorded dissent** decision, a **human Approve/Reject gate**, the **carrier-vs-shipper dispute**, and the **real war-room dashboard**. End of day = the complete happy path runs front-to-back through the UI.

## What Day 2 shipped (build on these — don't rebuild)
| Asset | File | State |
|---|---|---|
| Sentinel orchestration | `agents/sentinel/main.py` | ✅ disruptions→room→Incident→resolve→recruit→seed→handoff; phase `detected→negotiating→options_collected`; persists options; publishes room_events |
| Shared interfaces | `agents/registry.py`, `agents/protocol.py` | ✅ `participant(role)`, `all_recruitable()`; `RecoveryOptionMsg` + `parse_option`/`format_message` |
| Logistics agent (LangGraph) | `agents/logistics/main.py` | ✅ mention-gated, structured options, persists, @mentions finance |
| Carrier agent (PydanticAI) | `agents/carrier/main.py` | ✅ tariff-grounded counter-position (⚠️ invents a $150 tariff when DB empty — fix Day 3) |
| Finance agent | `agents/finance/main.py` | ✅ real D&D via `compute_dd_exposure`, truthful when no tariff |
| Cost engine | `backend/cost.py` | ✅ tiered `compute_dd_exposure(session, carrier, port, equipment, days)` |
| Detector + replay | `backend/detector.py`, `backend/replay.py` | ✅ dwell/ETA-slip → DisruptionEvent → Redis `disruptions`; replay of real captures |
| Events bridge | `backend/events.py`, `backend/main.py` | ✅ `publish_disruption`/`publish_room_event`; `/ws` broadcast to all clients; `POST /demo/replay` |
| Tariffs loaded | `backend/tariff_loader.py`, `tariff_rates` | ✅ real Maersk LA/LB import demurrage rows |
| Dashboard | `frontend/app/page.tsx` | ⚠️ still Day-1 placeholder (raw feed, fake table, no map/approval) |

## Carryover gaps to close TODAY (from Day 2)
- **BoL data not loaded** → `resolve_affected_parties()` returns nothing → seed "Affected Importers" is empty. **(Vraj, priority 1.)**
- **Curated real replay window** not captured (needs a live `AISSTREAM_API_KEY` run). **(Kelin, priority 1.)**
- **Only ~2 distinct Band agents** (`registry.py` reuses sentinel/carrier creds for logistics/finance). Need distinct agents for a real ≥5-agent room. **(Dhruv + all.)**
- **Two `room_events` shapes** (Sentinel publishes flat; `events.py` is `{kind,room_id,ts,payload}`). Standardize on `events.publish_room_event`. **(Rohan + Dhruv/Chaitanya.)**

## Who does what today (all 6 involved)
| Person | Day-3 role | Builds | Doc |
|---|---|---|---|
| **Dhruv** | Decision layer + agent registry | Quorum vote + **Dissent agent** + phase machine → recommendation; distinct-agent registry; decisions→room | `Dhruv_Quorum-Dissent-Decision.md` |
| **Varun** | War-room dashboard | Real MapLibre map + structured room feed + options table + task-state + **Approve/Reject gate** | `Varun_War-Room-Dashboard.md` |
| **Rohan** | Dashboard APIs + decision endpoint | `GET /incidents/active`, `POST /incidents/{id}/decision`, room_events reconciliation, CORS/deploys | `Rohan_Backend-APIs-Decision.md` |
| **Chaitanya** | New agents | **Procurement (CrewAI)** + Customer-Impact agents; keep partner models load-bearing | `Chaitanya_Procurement-CustomerImpact-Agents.md` |
| **Vraj** | Real BoL + dispute grounding | load real DLP BoL + lane index; FMC/tariff dispute facts; fix invented-tariff fallback | `Vraj_BoL-Dispute-Grounding.md` |
| **Kelin** | Curated replay + map feed | capture + document a real replay window; `GET /vessels/positions` + anchorage geo for the map | `Kelin_Replay-Map-Feed.md` |

## Coordination Contracts (lock by ~11 AM)
**A — Distinct Band agents, one account.** Register `sentinel, logistics, carrier, finance, procurement, customer_impact, dissent` as **distinct** agents under the single shared Band account; set `BAND_AGENT_ID_<ROLE>` / `BAND_API_KEY_<ROLE>`. Dhruv removes the reuse-fallbacks in `registry.py` and adds the new roles. (Same-account → recruitment stays instant/active.)
**B — One `room_events` shape.** Everyone publishes via `events.publish_room_event(kind, room_id, ts, payload)`. Payload per kind:
- `room_created`: `{vessel, port, incident_id}` · `agent_recruited`: `{role, agent_id, framework}` · `message`: `{sender, text, mentions}` · `option_added`: `{option_id, proposer, type, feasibility, eta_delta_hours, cost_delta, source_url}` · `phase_change`: `{phase}` · `decision`: `{action, actor, option_id, reason}`.
**C — Phase machine (Dhruv owns).** `detected → negotiating → options_collected → evaluating → awaiting_approval → approved | rejected`. Varun renders task-state from it; Rohan's decision endpoint drives the last transition.
**D — Human decision (3-way seam).** `POST /incidents/{id}/decision {action, actor, reason}` (Rohan) → writes `Decision` + publishes `decision` room_event + publishes to Redis `decisions` → Sentinel (Dhruv) posts the human decision into the Band room and sets phase. Varun's buttons call the endpoint.
**E — Dashboard data (Rohan + Kelin provide, Varun consumes).** `GET /incidents/active` → `{incident, event, affected_parties, options, participants, phase, recommendation, dissent}`; `GET /vessels/positions` + anchorage geo for the map.

## Data-flow target for Day 3
```
disruption ─► Sentinel ─► room + recruit(logistics, carrier, finance, PROCUREMENT, customer_impact)
                             │ seed (REAL affected importers ← Vraj BoL)
                             ▼
  Logistics ⇄ Carrier ⇄ Finance ⇄ Procurement ⇄ Customer-Impact   (structured options, real cost)
                             │  carrier⇄shipper D&D dispute (real FMC/tariff terms)
                             ▼
        options_collected ─► QUORUM vote + DISSENT (Dhruv) ─► recommendation (+recorded dissent)
                             ▼ phase=awaiting_approval
   Dashboard (Varun): map · structured feed · options+cost · recommendation · [APPROVE]/[REJECT]
                             ▼ POST /incidents/{id}/decision (Rohan) ─► Decision ─► Sentinel posts to room
                             ▼ phase=approved|rejected ─► room_events ─► dashboard
```

## END-OF-DAY GATE (Day 3 is "done" when ALL are true)
- [ ] **Distinct Band agents** for all roles; mention chain works with no self-mention workarounds. (Dhruv + all)
- [ ] **≥5 agents across ≥3 frameworks** (incl. CrewAI Procurement) collaborating in one room. (Chaitanya + Dhruv)
- [ ] After options, **quorum + recorded dissent → single recommendation**; phase advances to `awaiting_approval`. (Dhruv)
- [ ] **Real affected importers** (loaded BoL) appear in the seed + dashboard. (Vraj)
- [ ] **Carrier↔shipper D&D dispute** runs with real tariff/FMC grounding (no invented terms). (Vraj + Varun)
- [ ] **Human Approve/Reject in the dashboard** → `Decision` → Sentinel posts it into the room → phase `approved|rejected`. (Rohan + Varun + Dhruv)
- [ ] **Dashboard shows the full workflow**: map w/ disrupted vessel, structured feed, options+real cost+dollar-meter, task-state, approval controls. (Varun + Kelin + Rohan)
- [ ] **Whole path runs end-to-end on real data** (live or curated replay), repeatably. (All)

> Day 4 is harden + resilience + video + submit. Protect a working end-to-end happy path tonight — if something's half-built at EOD, cut breadth, not the spine.
