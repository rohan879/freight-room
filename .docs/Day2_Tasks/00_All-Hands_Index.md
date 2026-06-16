# Day 2 — All-Hands Index & Coordination Contract
**Freight-Room · Band of Agents Hackathon**
**Day 2 = Tuesday, June 16, 2026** (Submit Fri June 19 ~11 AM ET)
**Theme: THIN THREAD END-TO-END — one real disruption → a Band room → ≥3 agents negotiating, visible on the dashboard. Ugly but whole.**

> This is the make-or-break day. By tonight, a **real (or replayed-real) AIS disruption** must flow all the way through: detect → Sentinel opens a Band room → recruits the right agents → ≥3 agents across ≥3 frameworks post **structured options with real D&D costs** via @mention handoffs → it shows up live on the dashboard feed. Breadth (more agents, quorum, dispute sub-flow, polish) is Day 3. Today we want the **spine**.

## What Day 1 already gave us (build on these — don't rebuild)
| Asset | File | State |
|---|---|---|
| Band wrapper `BandAgent` | `agents/band_lib/__init__.py` | ✅ connect / create_room / recruit / discover_peers / send / emit_event / get_context / heartbeat |
| Per-role model router | `agents/band_lib/model_router.py` | ✅ `client_for(role)` → (AI/ML API client, model_id) |
| Live AIS ingestion + capture/replay | `backend/ais_ingestion.py` | ✅ live→Postgres, `--no-db`, JSONL capture in `data/captures/` |
| Port geo + anchorage polygons | `backend/ports.py` | ✅ `port_for()`, `in_anchorage()` for LA/LB, NY/NJ, Singapore |
| Affected-party resolver | `backend/affected_party_resolver.py` | ✅ `resolve_affected_parties()` (needs BoL data loaded) |
| Featherless severity classifier | `backend/classifier.py` | ✅ `classify_event()` (+ mock fallback) |
| Full DB schema | `backend/models.py` | ✅ DisruptionEvent, Incident(`band_room_id`), Participant, RecoveryOption, Vote, Dissent, Decision, Dossier, TariffRate |
| Spike agents (templates) | `agents/sentinel_spike/`, `agents/carrier_spike/`, `agents/run_recruitment_test.py` | ✅ LangGraph + PydanticAI agents, recruitment proven |
| Backend + Redis→WS bridge | `backend/main.py` (`/ws` ← Redis `room_events`) | ✅ skeleton |
| Dashboard feed | `frontend/app/page.tsx` | ✅ renders `/ws` messages (map/options placeholders) |

## Who does what today (all 6 involved)
| Person | Day-2 role | Builds | Doc |
|---|---|---|---|
| **Kelin** | Disruption Detection & Replay | dwell/ETA-slip detector → `DisruptionEvent` + publish to Redis `disruptions`; replay feeder | `Kelin_Disruption-Detection-Replay.md` |
| **Dhruv** | Sentinel + Room Orchestration (critical path) | real Sentinel agent: event→room→recruit→seed→drive handoffs; agent registry; Participant/phase state | `Dhruv_Sentinel-Room-Orchestration.md` |
| **Varun** | Negotiation Agents | Logistics (LangGraph) + Carrier (PydanticAI) agents posting structured options via @mention | `Varun_Negotiation-Agents.md` |
| **Chaitanya** | Finance Agent + Classifier wiring | Finance agent (AI/ML API) annotating options with real D&D cost; wire Featherless severity into detection | `Chaitanya_Finance-Agent-Classifier.md` |
| **Vraj** | Real Data: BoL + Tariffs | load real DLP BoL + lane index; load real carrier D&D tariffs; `compute_dd_exposure()` cost helper | `Vraj_Real-Data-BoL-Tariffs.md` |
| **Rohan** | Backend Orchestration + Dashboard Bridge | orchestration loop, structured `room_events` schema, Redis→/ws bridge, keep deploy green | `Rohan_Backend-Orchestration-Bridge.md` |

## Coordination Contract A — One Band account for the demo (from Day-1 findings)
- **Day-1 verdict:** cross-account recruitment = `inactive`/consent; **same-account recruitment = instant `active`** with full `/context`. So **register every FreightRoom agent under ONE Band account** → the Sentinel recruits them at runtime and they're immediately live. (We still demo discovery + runtime recruitment — it just works cleanly.)
- **Mention-filter is real:** an agent only wakes when `@mentioned`. Every handoff MUST include `mentions=[{id, handle, name}]`. Self-mention → `422`.
- Per-agent env: `BAND_AGENT_ID_<ROLE>` / `BAND_API_KEY_<ROLE>` (e.g. `_SENTINEL`, `_LOGISTICS`, `_CARRIER`, `_FINANCE`). Each agent registered in the Band UI under the shared account.

## Coordination Contract B — Shared interfaces (lock by ~11 AM)
1. **`agents/registry.py`** (Dhruv owns): `ROLE → {agent_id, handle, name}` loaded from env. Sentinel uses it to recruit + @mention; every agent imports it to build mentions.
2. **`agents/protocol.py`** (Dhruv owns, Varun/Chaitanya consume): pydantic models for the structured negotiation message — `RecoveryOptionMsg(type, feasibility, eta_delta_hours, cost_delta, risk, rationale, proposer)`. Agents post these as JSON in the message body (plus a human-readable @mention line) and persist to `options`.
3. **Redis channels** (Rohan owns the schema):
   - `disruptions` — detector → Sentinel: `{event_id, mmsi, vessel, port, type, severity, detected_at}`.
   - `room_events` — Sentinel/agents → backend `/ws` → dashboard: `{kind, room_id, ...}` where `kind ∈ {room_created, agent_recruited, message, option_added, phase_change, decision}`.
4. **DB session:** `from database import SessionLocal` → `async with SessionLocal() as s:` (async). Agents run from `agents/`; backend modules importable (keep `sys.path`/package layout consistent — coordinate with Rohan).

## Data-flow target for Day 2
```
ais_ingestion ─► position_reports ─► [Kelin] detector ─► DisruptionEvent ─►(Redis: disruptions)
                                                                                │
                                   [Dhruv] Sentinel agent ◄──────────────────────┘
                                        │ create_room → Incident(band_room_id)
                                        │ resolve_affected_parties() [Vraj data]
                                        │ recruit(Logistics, Carrier, Finance) [same-account]
                                        │ seed context (manifest + @mentions)
                                        ▼
        [Varun] Logistics/Carrier ─► structured options ─► [Chaitanya] Finance annotates real D&D cost
                                        │ (all via Band @mention handoffs; persisted to `options`)
                                        ▼
                 (Redis: room_events) ─► [Rohan] backend /ws ─► [page.tsx] dashboard feed
```

## END-OF-DAY GATE (Day 2 is "done" when ALL are true)
- [ ] **Real/replayed disruption produces a `DisruptionEvent` row** and a `disruptions` publish. (Kelin)
- [ ] **Sentinel opens one Band room per event**, persists `Incident`, recruits ≥3 agents (instant, same-account), seeds real context. (Dhruv)
- [ ] **≥3 agents across ≥3 frameworks** exchange **structured options** via @mention through Band. (Varun + Chaitanya + Dhruv)
- [ ] **Every option carries a real D&D cost** from real loaded tariffs. (Vraj data → Chaitanya Finance agent)
- [ ] **Affected importers are REAL** (loaded BoL), inference flagged. (Vraj)
- [ ] **Room activity streams to the dashboard feed** via `room_events`→`/ws`. (Rohan)
- [ ] **The thin thread runs end-to-end on real data**, repeatably (live or replay). (All)

> If the thread is RED at end of day, that's the standup topic for Day 3 AM — do not start breadth (extra agents/quorum/dispute) until the spine is green.
