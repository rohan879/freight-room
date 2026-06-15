# Software Requirements Specification (SRS)
## Freight-Room — Cross-Company Supply-Chain Disruption War Room

| | |
|---|---|
| **Project** | Freight-Room |
| **Event** | Band of Agents Hackathon (lablab.ai), June 12–19, 2026 |
| **Track** | Track 1 — Internal Enterprise Workflows (cross-company variant) |
| **Version** | 1.0 |
| **Date** | June 14, 2026 |
| **Status** | Approved for build |
| **Team** | Varun, Vraj, Manush, Rohan, Dhruv, Chaitanya (6) |
| **Hard constraint** | **No fake or seeded data.** Every input is live or real-historical from a verifiable public/real source. See §2.5. |

---

## Table of Contents
1. Introduction
2. Overall Description
3. System Architecture
4. External Interface Requirements
5. Functional Requirements
6. Data Requirements
7. Non-Functional Requirements
8. Use Cases
9. Acceptance Criteria & Judging Traceability
10. Risks & Mitigations
11. Appendices

---

## 1. Introduction

### 1.1 Purpose
This SRS specifies the requirements for **Freight-Room**, a multi-agent system in which specialized AI agents — owned by different parties in a maritime supply chain and built on different agentic frameworks — **discover each other, convene, negotiate, and agree on a disruption-recovery plan through the Band coordination platform**, under human approval and with a regulator-grade audit trail. It is the authoritative reference for the development team during the 7-day build and for judges evaluating the submission.

### 1.2 Scope
When a shipping disruption occurs (a vessel anchors/waits outside a congested port, or its ETA slips past a threshold), Freight-Room:
1. **Detects** the event from a **live AIS vessel-position feed**.
2. **Identifies** which cargo and which real importers are affected, using **public U.S. customs bill-of-lading records**.
3. **Opens a Band "war room"** scoped to that incident and **recruits at runtime** only the agents relevant to the affected parties (logistics, procurement, finance, customer-impact, and the counterpart carrier agent).
4. Lets those agents **negotiate a recovery plan** through Band — sharing structured context, proposing options with **real demurrage/detention cost figures** drawn from published carrier tariffs, and resolving a carrier-vs-shipper charge dispute.
5. Runs a **quorum vote with a dedicated dissent check** before surfacing a recommendation.
6. Presents the recommendation to a **human operations manager for in-room approval**.
7. Exports a **decision record / audit dossier** compiled from the Band room history.

**In scope (MVP, 7 days):** the end-to-end flow above for 2–3 monitored ports and a bounded set of carriers, driven entirely by real data, surfaced through a live web dashboard.

**Out of scope (MVP):** write-back into real carrier/ERP systems; booking or paying real charges; authentication/multi-tenant production hardening; mobile apps; languages other than English; predictive ETA modeling beyond AIS-derived slippage.

### 1.3 Definitions, Acronyms, Abbreviations
| Term | Meaning |
|---|---|
| **Band** | The agent-collaboration platform (vendor: Thenvoi) used as the coordination layer. `thenvoi_*` tool names reflect the legacy product name. |
| **Room / Chatroom** | A Band collaboration space; in Freight-Room, one room = one disruption incident. |
| **Recruitment** | Adding a participant agent to a room at runtime via Band (`thenvoi_add_participant`). |
| **Discovery** | Listing/locating available peer agents via Band (`thenvoi_lookup_peers` / `GET /agent/peers`). |
| **AIS** | Automatic Identification System — vessels broadcast position/identity; received via aisstream.io. |
| **MMSI** | Maritime Mobile Service Identity — unique vessel radio ID. |
| **BoL** | Bill of Lading — shipping document; U.S. inbound ocean BoLs are public record (19 CFR §103.31). |
| **D&D** | Demurrage & Detention — per-day charges for cargo/containers dwelling beyond free time. |
| **Demurrage** | Charge for a container staying in the terminal beyond allotted free days. |
| **Detention** | Charge for keeping carrier equipment (container/chassis) outside the terminal too long. |
| **ETA** | Estimated Time of Arrival (broadcast in AIS voyage data). |
| **FMC** | U.S. Federal Maritime Commission — regulates ocean shipping, incl. D&D invoicing rules (OSRA). |
| **Quorum** | Minimum set of agent votes required to form a recommendation. |
| **Dissent agent** | An agent whose sole job is to attack the leading proposal before a human sees it. |
| **HITL** | Human-in-the-loop (the operations manager approval gate). |
| **Sentinel** | The always-on monitoring agent that detects disruptions and opens rooms. |
| **AI/ML API** | aimlapi.com — unified, OpenAI/Anthropic-compatible gateway to 500+ frontier models (partner). |
| **Featherless** | featherless.ai — serverless inference for open-source models (partner). |

### 1.4 References
- Band docs: `https://docs.band.ai/`, `https://docs.band.ai/getting-started/connect-remote-agent`, `https://docs.band.ai/api/introduction`, Band hacker guide (`band.ai/hacker-guide`).
- aisstream.io API reference: `https://aisstream.io/documentation`.
- U.S. customs BoL public data: Data Liberation Project (CBP Bills of Lading FOIA dataset), Port Examiner, ImportInfo; statutory basis 19 U.S.C. §1431, 19 CFR §103.31.
- Carrier D&D tariffs: Maersk U.S. D&D tariff (eff. Jan 1, 2026), Hapag-Lloyd D&D tariff & calculator; FMC Detention & Demurrage rule (OSRA 2022 invoicing requirements).
- Partner APIs: `https://aimlapi.com/`, `https://featherless.ai/`.
- Hackathon brief & judging criteria (lablab.ai Band of Agents Hackathon page).
- Project plan: `C:\Users\bhand\.claude\plans\research-give-me-cuddly-pearl.md`.

### 1.5 Document Overview
§2 gives the system context and constraints; §3 the architecture and agent cast; §4 external interfaces; §5 numbered functional requirements (the contract for the build); §6 data; §7 non-functional requirements; §8 use cases; §9 acceptance criteria mapped to the four judging dimensions.

---

## 2. Overall Description

### 2.1 Product Perspective
Freight-Room is a new, self-contained system composed of (a) a **data ingestion & detection layer**, (b) a **fleet of framework-heterogeneous agents**, (c) the **Band platform as the collaboration/coordination layer** (not built by us — integrated), and (d) a **web war-room dashboard** for the human operator. Band is **load-bearing**: all inter-agent context exchange, task handoff, recruitment, and the audit trail flow **through Band**, satisfying the hackathon's "meaningful Band usage" requirement. Freight-Room does not replace carrier or ERP systems; it sits beside them as a coordination overlay.

### 2.2 Product Functions (summary)
- F1 — Continuous live AIS monitoring and disruption detection.
- F2 — Affected-party resolution from public BoL records.
- F3 — Runtime room creation and agent recruitment via Band.
- F4 — Structured multi-agent negotiation through Band.
- F5 — Real-cost (D&D) computation and a carrier-vs-shipper dispute sub-flow.
- F6 — Quorum decision with dissent check.
- F7 — Human approval gate in-room.
- F8 — Audit dossier export from room history.
- F9 — Agent-failure resilience (detect timeout → recruit replacement).
- F10 — Live war-room dashboard visualizing the room, map, options, costs, and state.

### 2.3 User Classes and Characteristics
| User class | Description | Interaction |
|---|---|---|
| **Operations Manager (primary human)** | Logistics/ops professional who approves or rejects the agents' recommended recovery plan. | Watches the war-room dashboard; approves/rejects/comments in-room. |
| **Risk/Compliance reviewer (secondary)** | Reviews the exported audit dossier. | Reads/downloads the dossier. |
| **System operator (team/demo driver)** | Configures monitored ports, carriers, thresholds; starts/stops ingestion. | Admin panel / config. |
| **Agents (non-human actors)** | Autonomous participants; see §3.3. | Communicate exclusively through Band. |
| **Judges (evaluators)** | Observe the demo and read the repo. | View dashboard + video + README. |

### 2.4 Operating Environment
- **Backend:** Python 3.11+, FastAPI, async (asyncio) services; PostgreSQL 15+ for persistence; Redis for ephemeral room/agent state and pub/sub to the dashboard.
- **Agents:** Python services using the Band SDK with per-agent framework adapters (LangGraph, CrewAI) and an OpenAI-SDK agent; one Featherless-hosted open-source model agent.
- **Frontend:** Next.js/React + TypeScript; MapLibre GL for the live map; WebSocket connection to the backend.
- **Platform:** Band cloud (`app.band.ai`); agents connect over REST + Phoenix-Channels WebSocket.
- **Deployment:** containerized (Docker Compose for local/demo); a public demo URL + public GitHub repo for submission.
- **Demo runtime:** must run live during the judging window (any time of day) — see §2.6 timing dependency.

### 2.5 Design and Implementation Constraints
- **C1 — No fake/seeded data (HARD).** No fabricated vessels, importers, shipments, tariffs, or costs. Every datum is either (a) live from aisstream.io, (b) a real public customs BoL record, (c) a published carrier tariff value, or (d) a real-historical replay of (a) clearly labeled "historical replay." Any inferred field (e.g., pre-arrival importer mapping) must be **explicitly labeled as inference** in the UI and dossier, never presented as fact.
- **C2 — ≥3 agents must collaborate through Band**, and Band must be the active collaboration layer (not a wrapper, notifier, or output sink).
- **C3 — Cross-framework requirement:** at least three distinct agent frameworks represented (e.g., LangGraph + CrewAI + OpenAI SDK, plus a Featherless-model agent).
- **C4 — 7-day build, 6 people.** Scope is MVP; favor a deep, reliable happy path over breadth.
- **C5 — Partner-tech integration must be meaningful** (AI/ML API for per-role model routing; Featherless for an open-source specialist agent), not bolted on.
- **C6 — Read-only against the outside world.** No real bookings, no real money, no writes to carrier/customs systems. Hedge/recovery "actions" are recommendations and internal state changes only.
- **C7 — Source ToS compliance.** Respect aisstream.io connection-health limits; prefer the Data Liberation Project FOIA bulk dataset for BoL data; verify Port Examiner/ImportInfo ToS before any live lookups; cache tariff values scraped from public carrier pages.

### 2.6 Assumptions and Dependencies
- **A1 — Band recruitment API works as documented.** `thenvoi_add_participant` adds an agent to a live room at runtime. **Day-1 spike must confirm.** Fallback: pre-register all agents and use **consent-based join** (agents accept an invite to the room) — still demonstrates discovery/recruitment semantics.
- **A2 — Live disruptions are routinely observable.** Port congestion (anchorage dwell) and ETA slippage occur daily at major ports (LA/Long Beach, NY/NJ, Singapore); the system does not need a black-swan event. A **real-historical replay** of a captured congestion window is the demo fallback (still real data).
- **A3 — Public BoL data is accessible** for the monitored lanes within ToS.
- **A4 — Partner credits are active** (AI/ML API via lablab; Featherless via BOA26; Band Pro via BANDHACK26).
- **A5 — Vessel→BoL linkage:** U.S. inbound manifests publish at/after arrival; pre-arrival affected-importer identification relies on the importer's **historical lane pattern** for that carrier/route (disclosed inference per C1).

---

## 3. System Architecture

### 3.1 Architectural Overview
```
                          ┌─────────────────────────────────────────────┐
   LIVE / REAL DATA       │                FREIGHT-ROOM                   │
 ┌──────────────────┐     │                                             │
 │ aisstream.io     │────▶│  ┌────────────────────┐                     │
 │ (AIS WebSocket)  │     │  │ Ingestion &        │   detect event      │
 └──────────────────┘     │  │ Disruption Detector│──────────┐          │
 ┌──────────────────┐     │  └────────────────────┘          ▼          │
 │ Public BoL data  │────▶│  ┌────────────────────┐   ┌──────────────┐  │
 │ (DLP/PortExaminer)│    │  │ Affected-Party     │──▶│  SENTINEL    │  │
 └──────────────────┘     │  │ Resolver           │   │  AGENT       │  │
 ┌──────────────────┐     │  └────────────────────┘   └──────┬───────┘  │
 │ Carrier D&D      │────▶│  ┌────────────────────┐          │ create room
 │ tariffs (public) │     │  │ Tariff / Cost      │          │ + recruit  │
 └──────────────────┘     │  │ Engine (D&D)       │          ▼            │
                          │  └────────────────────┘   ════════════════   │
                          │                            ║   BAND ROOM   ║  │
   PARTNER MODELS         │     recruit at runtime  ──▶║  (incident)   ║  │
 ┌──────────────────┐     │   ┌─────────────────────────────────────┐ ║  │
 │ AI/ML API (500+) │◀────┼───│ Logistics(LangGraph)  Procurement   │ ║  │
 │ per-role models  │     │   │ Finance   Customer-Impact (CrewAI)  │ ║  │
 └──────────────────┘     │   │ Carrier-Counterpart (OpenAI SDK)    │ ║  │
 ┌──────────────────┐     │   │ Dissent  Scribe/Audit               │ ║  │
 │ Featherless (OSS)│◀────┼───└─────────────────────────────────────┘ ║  │
 │ event classifier │     │     all messages / handoffs / context  ════   │
 └──────────────────┘     │                  through BAND                  │
                          │                       │                        │
                          │                       ▼ websocket               │
                          │   ┌──────────────────────────────────┐         │
                          │   │  WAR-ROOM DASHBOARD (Next.js)     │◀── Ops  │
                          │   │  map · room feed · options · cost │   Mgr   │
                          │   │  task state · APPROVE/REJECT · PDF│ (human) │
                          │   └──────────────────────────────────┘         │
                          └─────────────────────────────────────────────┘
```

### 3.2 Component Descriptions
| Component | Owner | Responsibility |
|---|---|---|
| **AIS Ingestion Service** | Manush | Maintain aisstream.io WebSocket; filter by bbox/MMSI; persist position reports + voyage data; expose a normalized vessel stream. |
| **Disruption Detector** | Manush | Apply anchorage-dwell and ETA-slippage rules to the stream; emit a typed `DisruptionEvent`. |
| **Affected-Party Resolver** | Vraj | Map a disrupted vessel/voyage to real importers via public BoL records (+ disclosed historical-lane inference). |
| **Tariff / Cost Engine** | Rohan/Vraj | Compute live D&D exposure from published carrier tariffs; back the carrier-vs-shipper dispute with real numbers. |
| **Sentinel Agent** | Dhruv | On `DisruptionEvent`, create a Band room and recruit the relevant agents; seed shared context. |
| **Negotiation Agents** | Dhruv/Rohan | Logistics, Procurement, Finance, Customer-Impact, Carrier-Counterpart — propose/critique/refine options through Band. |
| **Quorum & Dissent Engine** | Dhruv | Collect agent votes; run dissent agent; compute recommendation + recorded dissent. |
| **Scribe/Audit Agent** | Chaitanya | Compile the decision dossier from Band room history. |
| **Featherless Classifier** | Chaitanya | Open-source model that scores event severity / extracts entities (specialist agent). |
| **Band Integration Library** | Dhruv | Shared SDK wrapper: connect, create room, recruit, send/receive, read context, export history. |
| **War-Room Dashboard** | Varun + Vraj | Live map, embedded room feed, options/cost tables, task-state board, approval controls, PDF export. |
| **Backend API / State** | Varun/Manush | FastAPI services, Postgres, Redis pub/sub to dashboard. |

### 3.3 Agent Cast Specification
At least 3 frameworks; all communicate **only through Band**. Models routed via AI/ML API per role (partner hook); the event classifier runs on Featherless (partner hook).

| # | Agent | Framework | Role in the workflow | Reads | Produces |
|---|---|---|---|---|---|
| 1 | **Sentinel** | Python + Band SDK | Detects disruption, creates room, recruits agents, seeds context, monitors agent liveness. | DisruptionEvent, affected parties | Room, recruitment actions, context seed |
| 2 | **Logistics** | LangGraph | Generates rerouting/holding/expedite options with feasibility + ETA impact. | Vessel state, port/anchorage data | Ranked recovery options |
| 3 | **Procurement** | CrewAI | Finds alternate-supply / substitution options for at-risk goods. | Affected SKUs/importers, lanes | Alternate-sourcing options |
| 4 | **Finance** | Python (AI/ML API) | Quantifies each option's cost incl. real D&D exposure; computes net impact. | Tariff engine, options | Cost-annotated options table |
| 5 | **Customer-Impact** | CrewAI | Determines downstream order/SLA impact; drafts stakeholder comms. | Importer order patterns (public), options | Impact assessment, draft comms |
| 6 | **Carrier-Counterpart** | OpenAI SDK | Represents the carrier; argues D&D charges per published tariff; negotiates the dispute. | Carrier tariff, FMC invoicing rules | Counter-positions, settlement offers |
| 7 | **Dissent** | Python (AI/ML API, different model) | Attacks the leading proposal; surfaces failure modes before the human sees it. | Proposals, votes | Recorded objection or "no coherent objection" |
| 8 | **Scribe/Audit** | Python (Featherless or AI/ML API) | Compiles the regulator-grade dossier from room history. | Full Band room history | Audit dossier (PDF/JSON) |

> Minimum viable demo uses agents **1–6 + 8** (Dissent can be folded into the quorum step if time-constrained), guaranteeing ≥3 frameworks and ≥3 collaborators through Band.

### 3.4 Band Integration Architecture
- **Connection:** each agent registers in the Band UI to obtain `agent_id` + `api_key`; connects via `Agent.create(adapter=…, agent_id, api_key)` then `await agent.run()`. Persistent **WebSocket** to `wss://app.band.ai/api/v1/socket/websocket` (Phoenix Channels) for receipt; **REST** under `https://app.band.ai/api/v1/agent` for actions; auth via `X-API-Key`.
- **Room lifecycle:** Sentinel calls `thenvoi_create_chatroom` (one room per incident), then `thenvoi_add_participant` for each recruited agent (runtime recruitment). Discovery via `thenvoi_lookup_peers` / `GET /agent/peers`.
- **Messaging:** agents coordinate with `thenvoi_send_message` (with @mentions) and report tool calls/thoughts/errors with `thenvoi_send_event`. Visibility is **mention-filtered** — design @mention routing deliberately so handoffs are explicit and visible.
- **Shared context/state:** structured payloads (the incident manifest, options table, cost annotations, votes) are exchanged as messages/events and mirrored to Redis for the dashboard; the **Band room history is the system of record** for the audit dossier.
- **Audit export:** Scribe reads chat context (`GET /agent/chats/{id}/context`) and event stream to assemble the dossier.

### 3.5 Primary Data Flow (happy path)
1. AIS stream → Detector emits `DisruptionEvent(vessel, port, type, severity)`.
2. Resolver attaches affected importers (real BoL) + disclosed inference flag.
3. Sentinel creates room; recruits Logistics, Procurement, Finance, Customer-Impact, Carrier-Counterpart; posts the incident context.
4. Agents negotiate: options proposed (Logistics/Procurement) → cost-annotated (Finance, real D&D) → impact-assessed (Customer-Impact) → carrier dispute resolved (Carrier-Counterpart).
5. Quorum vote + Dissent check → single recommended plan with recorded dissent.
6. Dashboard surfaces recommendation; Ops Manager **approves/rejects** in-room.
7. Scribe compiles + exports the audit dossier.

---

## 4. External Interface Requirements

### 4.1 User Interfaces (War-Room Dashboard)
- **UI-1 Live map:** vessels for monitored ports (MapLibre), disrupted vessel highlighted, anchorage zones shown.
- **UI-2 Room feed:** real-time Band message/event stream with agent avatars and @mention threading.
- **UI-3 Options & cost table:** each recovery option with feasibility, ETA impact, and **real D&D cost**; running **demurrage dollar-meter** ($/container/day from real tariffs) for the "do nothing" baseline.
- **UI-4 Task-state board:** per-agent status (working/blocked/done) and incident phase (detect → negotiate → vote → approve → audit).
- **UI-5 Approval controls:** Approve / Reject / Comment, written back into the room.
- **UI-6 Audit panel:** view/download the dossier (PDF + JSON).
- **UI-7 Provenance labels:** every value tagged with its source (Live AIS / Public BoL / Published tariff / Inference).

### 4.2 Hardware Interfaces
None beyond standard cloud compute. AIS bandwidth note: a world-wide subscription averages ~300 msg/s — **must filter to target bboxes/MMSIs** to stay within connection-health limits (§2.5 C7).

### 4.3 Software Interfaces
| Interface | Direction | Protocol | Notes |
|---|---|---|---|
| **Band Agent API** | bi-dir | REST `https://app.band.ai/api/v1/agent` + WSS Phoenix Channels | `X-API-Key`; tools `thenvoi_create_chatroom/add_participant/get_participants/lookup_peers/send_message/send_event`. |
| **aisstream.io** | in | WSS | API key (GitHub login); subscription with `FiltersShipMMSI`, bounding boxes, `FilterMessageTypes` (e.g., PositionReport, ShipStaticData). |
| **Public BoL data** | in | bulk file / HTTP | Data Liberation Project FOIA dataset (preferred); Port Examiner/ImportInfo (ToS-gated). |
| **Carrier D&D tariffs** | in | HTTP scrape / cached | Maersk (eff. 2026-01-01), Hapag-Lloyd tariff + calculator; FMC invoicing-rule corpus. |
| **AI/ML API** | out | REST (OpenAI-compatible) | Per-agent-role model selection via base-URL switch; partner prize hook. |
| **Featherless** | out | REST (OpenAI-compatible) | Open-source model for event classifier / Scribe; partner prize hook. |
| **PDF generation** | internal | lib | Dossier rendering (e.g., WeasyPrint/ReportLab). |

### 4.4 Communications Interfaces
- Backend ⇄ Dashboard: WebSocket (server push of room/map/state deltas) + REST for snapshots.
- All agent↔agent traffic: Band WebSocket/REST only (no out-of-band channels), enforcing C2.

---

## 5. Functional Requirements

> Priority: **M** = must (demo-critical), **S** = should, **C** = could.
> Each FR is testable; see §9 for acceptance mapping.

### 5.1 Data Ingestion & Detection
- **FR-1 (M):** The system shall maintain a persistent AIS WebSocket to aisstream.io filtered to the configured ports' bounding boxes and shall reconnect automatically on drop (exponential backoff).
- **FR-2 (M):** The system shall persist normalized vessel position reports and voyage data (MMSI, lat/lon, SOG, nav-status, destination, ETA, timestamp) to PostgreSQL.
- **FR-3 (M):** The Disruption Detector shall raise a `DisruptionEvent` when a vessel exhibits **anchorage dwell** (speed ≈ 0 within a defined anchorage polygon beyond a configurable duration) **or ETA slippage** (broadcast ETA delayed beyond a configurable threshold vs. baseline).
- **FR-4 (M):** Each `DisruptionEvent` shall carry vessel identity, port, disruption type, detection timestamp, and a severity score (severity from the Featherless classifier — FR-26).
- **FR-5 (S):** The system shall support a **real-historical replay mode** that re-streams a previously captured, real AIS window at configurable speed, clearly labeled "historical replay," for deterministic demos.
- **FR-6 (M):** The system shall **not** generate synthetic vessels or events (C1).

### 5.2 Affected-Party Resolution
- **FR-7 (M):** On a `DisruptionEvent`, the Resolver shall identify affected importers/cargo for the vessel/voyage using real public BoL records.
- **FR-8 (M):** Any pre-arrival affected-party association derived from historical lane patterns shall be flagged `inferred=true` with its basis recorded (C1/A5).
- **FR-9 (S):** The Resolver shall exclude importers who have filed manifest confidentiality where detectable, and shall degrade gracefully when BoL data is unavailable for a voyage.

### 5.3 Cost / Tariff Engine
- **FR-10 (M):** The Cost Engine shall compute demurrage/detention exposure for an affected shipment using **published carrier tariff values** (per-day rates, free-time, tiered escalation) for the relevant carrier and port.
- **FR-11 (M):** The Engine shall expose a per-container **dollar-meter** value ($/day) and cumulative exposure used by the dashboard (UI-3) and by the Finance agent.
- **FR-12 (S):** The Engine shall encode the FMC OSRA invoicing rule elements sufficiently to ground the carrier-vs-shipper dispute (FR-21).
- **FR-13 (M):** All cost figures shall be traceable to a cited tariff source and timestamp (no fabricated rates — C1).

### 5.4 Band Room Orchestration
- **FR-14 (M):** The Sentinel shall create a **new Band room per incident** via `thenvoi_create_chatroom`.
- **FR-15 (M):** The Sentinel shall **discover** candidate peer agents (`thenvoi_lookup_peers`) and **recruit at runtime** only those relevant to the affected parties via `thenvoi_add_participant` — the recruited set shall vary with incident content (e.g., a carrier dispute pulls in the Carrier-Counterpart agent).
- **FR-15a (M, fallback):** If runtime add-participant is unavailable, the system shall use consent-based join (agents accept room invites) while preserving discovery/recruitment semantics (A1).
- **FR-16 (M):** The Sentinel shall seed the room with structured incident context (vessel, port, affected parties, baseline exposure).
- **FR-17 (M):** At least **3 agents across ≥3 frameworks** shall actively exchange messages in the room (C2/C3).

### 5.5 Negotiation Protocol
- **FR-18 (M):** Agents shall coordinate via `thenvoi_send_message` with explicit @mention handoffs; status/tool-calls reported via `thenvoi_send_event`.
- **FR-19 (M):** Logistics and Procurement shall each produce ≥1 concrete recovery option; Finance shall annotate every option with real cost impact; Customer-Impact shall attach downstream SLA/order impact.
- **FR-20 (M):** Negotiation shall be **constraint-driven and structured** (options carry typed fields: feasibility, ETA delta, cost delta, risk), not free-form chat, to keep it grounded and machine-aggregable.
- **FR-21 (S):** The Carrier-Counterpart agent shall negotiate the D&D charge dispute against the shipper-side agents using real tariff/FMC grounding, converging to a settlement position.
- **FR-22 (M):** The room shall reach a single **recommended recovery plan** comprising selected option(s) and the resolved cost position.

### 5.6 Quorum, Dissent & Decision
- **FR-23 (M):** The Quorum Engine shall collect votes from the participating decision agents and compute a recommendation by the configured rule (e.g., weighted-confidence majority).
- **FR-24 (M):** A **Dissent agent** (distinct model) shall attempt to refute the leading recommendation; its objection (or explicit absence of one) shall be **recorded in the room** and the dossier.
- **FR-25 (S):** If dissent is material, the system shall flag the recommendation as "contested" and require explicit human acknowledgment.
- **FR-26 (M):** The **Featherless** open-source model shall perform event-severity scoring/entity extraction as a specialist agent input (partner hook + C5).

### 5.7 Human-in-the-Loop
- **FR-27 (M):** The recommended plan shall be presented to the Ops Manager on the dashboard with full provenance.
- **FR-28 (M):** The Ops Manager shall be able to **Approve, Reject, or Comment**, and the decision shall be written back into the Band room and reflected in task state.
- **FR-29 (S):** Rejection shall allow a reason and trigger a bounded re-negotiation round.

### 5.8 Audit & Reporting
- **FR-30 (M):** The Scribe shall compile a **decision dossier** from the Band room history: timeline, participants, options considered, costs (cited), votes, recorded dissent, human decision, timestamps.
- **FR-31 (M):** The dossier shall be exportable as PDF and JSON and shall label every figure's source/provenance.
- **FR-32 (S):** The dossier shall be reproducible from the room history alone (Band as system of record).

### 5.9 Resilience
- **FR-33 (S):** The Sentinel shall detect a non-responsive agent (heartbeat/timeout) during negotiation and **recruit a replacement** of the same role into the room, resuming the workflow (the "kill-an-agent" demo moment).
- **FR-34 (S):** Room state shall survive a single backend restart (persisted to Postgres/Redis), allowing the negotiation to resume.

### 5.10 Dashboard
- **FR-35 (M):** The dashboard shall render the live map, the Band room feed, the options/cost table, the task-state board, the approval controls, and the audit panel (UI-1…UI-6), updating in real time over WebSocket.
- **FR-36 (M):** The dashboard shall display **provenance labels** (UI-7) on all data points.
- **FR-37 (C):** The dashboard shall show a recruitment animation (agents joining the room) to make discovery/recruitment visible to judges.

### 5.11 Configuration & Admin
- **FR-38 (M):** Operators shall configure monitored ports (bboxes/anchorage polygons), carriers, detection thresholds, and quorum rules.
- **FR-39 (M):** Operators shall start/stop ingestion and switch between live and historical-replay modes.

---

## 6. Data Requirements

### 6.1 Core Entities (logical)
- **Vessel** (mmsi, name, type, dims, last_position, voyage{destination, eta}).
- **PositionReport** (mmsi, lat, lon, sog, nav_status, ts).
- **DisruptionEvent** (id, mmsi, port, type, severity, detected_at, source="live|replay").
- **AffectedParty** (event_id, importer_name, cargo_desc, bol_ref, inferred:bool, basis).
- **TariffRate** (carrier, port, equipment, per_day_rate, free_days, tier, source_url, captured_at).
- **Incident/Room** (id, band_room_id, event_id, phase, created_at).
- **Participant** (room_id, agent_id, role, framework, joined_at, status).
- **Option** (room_id, proposer, type, feasibility, eta_delta, cost_delta, risk, rationale).
- **Vote** (room_id, agent_id, option_id, confidence).
- **Dissent** (room_id, target_option_id, objection|none).
- **Decision** (room_id, option_id, human_action, actor, reason, decided_at).
- **Dossier** (room_id, pdf_uri, json_uri, generated_at).

### 6.2 Data Sources & Provenance (all real — C1)
| Datum | Source | Provenance tag |
|---|---|---|
| Vessel positions/ETA | aisstream.io (live) or captured replay | Live AIS / Historical replay |
| Affected importers/cargo | Public U.S. customs BoL (DLP/Port Examiner) | Public BoL (+ Inference flag if pre-arrival) |
| D&D rates | Maersk/Hapag published tariffs; FMC rules | Published tariff |
| Model outputs | AI/ML API / Featherless | Model-generated (not asserted as fact) |

### 6.3 Retention
- Room history and dossiers retained for the event duration (demo) in Postgres; Band retains the canonical room history (system of record).

---

## 7. Non-Functional Requirements

### 7.1 Performance
- **NFR-1:** Disruption detection to room creation ≤ 10 s after the triggering AIS update.
- **NFR-2:** End-to-end negotiation to recommendation within ≤ 120 s for the demo scenario.
- **NFR-3:** Dashboard reflects room messages with ≤ 1 s perceived latency.
- **NFR-4:** AIS ingestion sustains the filtered feed without breaching aisstream connection-health limits.

### 7.2 Reliability & Availability
- **NFR-5:** Auto-reconnect for AIS and Band WebSockets; no data loss of persisted reports across reconnect.
- **NFR-6:** Survive a single-agent failure (FR-33) and a single backend restart (FR-34) without losing the active incident.

### 7.3 Scalability
- **NFR-7:** Support ≥ 3 concurrent monitored ports and ≥ 2 simultaneous incidents (rooms) in the demo; architecture (per-incident rooms, stateless agents) shall not preclude horizontal scaling.

### 7.4 Security & Privacy
- **NFR-8:** Secrets (Band, aisstream, partner keys) stored in env/secret store, never committed.
- **NFR-9:** Only public/real data ingested; no PII beyond what is already public record in BoLs; manifest-confidentiality exclusions honored (FR-9).
- **NFR-10:** Dashboard approval actions attributable to the acting human.

### 7.5 Usability
- **NFR-11:** A first-time viewer can follow the workflow (who is doing what, why, and the cost at stake) without narration — provenance and task-state make it legible (supports the Presentation criterion).

### 7.6 Auditability & Compliance
- **NFR-12:** Every recommendation is fully reconstructable from the Band room history (FR-32).
- **NFR-13:** Every monetary figure cites a real tariff source and capture time (FR-13/FR-31).

### 7.7 Maintainability & Portability
- **NFR-14:** Agents share a common Band integration library (one place to adapt to API changes).
- **NFR-15:** Per-role model selection is configuration, not code (AI/ML API base-URL switch) to swap models without redeploys.

### 7.8 Observability
- **NFR-16:** Structured logs for ingestion, detection, recruitment, votes, and human decisions; correlation by incident id.

---

## 8. Use Cases

### UC-1 — Live congestion disruption → negotiated recovery (primary)
**Actors:** Sentinel, Logistics, Procurement, Finance, Customer-Impact, Carrier-Counterpart, Scribe, Ops Manager.
**Trigger:** A real vessel dwells in an anchorage beyond threshold (FR-3).
**Flow:** Detect (FR-3/4) → resolve affected importers (FR-7/8) → create room + recruit (FR-14/15) → negotiate options with real costs (FR-18–22) → quorum + dissent (FR-23/24) → human approves (FR-27/28) → dossier exported (FR-30/31).
**Postcondition:** Approved recovery plan + audit dossier; all data real/provenanced.

### UC-2 — Carrier-vs-shipper D&D dispute (sub-flow of UC-1)
Carrier-Counterpart asserts charges per published tariff; shipper-side agents contest using FMC invoicing rules; converge to a settlement position recorded in the room (FR-21).

### UC-3 — Agent failure mid-negotiation (resilience)
A participating agent goes unresponsive; Sentinel detects timeout and recruits a replacement; negotiation resumes (FR-33). *(Demo "wow" moment.)*

### UC-4 — Historical-replay demo
Operator switches to a labeled real-historical AIS window to deterministically reproduce a disruption during judging (FR-5/39).

### UC-5 — Audit review
Compliance reviewer opens the dossier and traces every option, cost, vote, dissent, and the human decision back to source (FR-30–32).

---

## 9. Acceptance Criteria & Judging Traceability

| Judging criterion | How Freight-Room satisfies it | Key FRs |
|---|---|---|
| **Application of Technology (Band)** | Per-incident rooms; runtime discovery + recruitment; @mention handoffs; shared structured context; task state; Band history as system of record. | FR-14–18, FR-30, FR-32 |
| **Presentation** | Live map + room feed + options/cost + task-state board + provenance make roles, handoffs, and value legible without narration; named agent cast. | UI-1–7, NFR-11 |
| **Business Value** | Real demurrage exposure quantified live ($15.4B D&D industry context); reduces manual cross-party coordination; faster recovery decisions. | FR-10–13, FR-22 |
| **Originality** | Event-triggered, cross-company, negotiation + dispute + quorum/dissent + resilience — subverts the brief's linear internal-pipeline examples; no other team demos on live ships. | FR-3, FR-15, FR-21, FR-24, FR-33 |
| **Partner — AI/ML API** | Different frontier model per agent role via one OpenAI-compatible gateway. | NFR-15, FR-19/23 |
| **Partner — Featherless** | Open-source specialist model for event severity/entity extraction + Scribe. | FR-26, FR-30 |

**Definition of Done (MVP):** A live (or labeled-replay) real disruption causes a Band room to be created, ≥3 agents across ≥3 frameworks negotiate a cost-annotated recovery plan through Band, a quorum+dissent recommendation is produced, a human approves it in-room, and a provenance-labeled audit dossier is exported — all on real data, end-to-end, within NFR time bounds.

---

## 10. Risks & Mitigations
| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Band recruitment API differs from docs | Med | High | Day-1 spike; consent-based-join fallback (FR-15a). |
| No live disruption during judging | Med | High | Labeled real-historical replay (FR-5); congestion is frequent anyway (A2). |
| aisstream throttling/disconnect | Med | Med | Tight bbox/MMSI filters; auto-reconnect (FR-1); replay fallback. |
| Public BoL ToS/coverage gaps | Med | Med | Prefer DLP FOIA bulk dataset; graceful degradation (FR-9). |
| Negotiation looks scripted | Med | Med | Structured constraint-driven offers (FR-20); real costs force genuine trade-offs. |
| Scope creep across 8 agents | High | Med | MVP = agents 1–6 + Scribe; Dissent/resilience are S-priority. |
| Partner integration feels bolted on | Low | Med | Per-role model routing and Featherless classifier are on the critical path, not cosmetic. |

---

## 11. Appendices

### 11.1 Build Schedule (reference)
Day-by-day plan with per-person assignments is maintained in the project plan file (`research-give-me-cuddly-pearl.md`, "7-day plan — A1 Freight-Room 2.0"). Day 1 = Band onboarding + recruitment spike; lock-in by end of Day 2.

### 11.2 Technology Stack
Python 3.11/FastAPI/asyncio · PostgreSQL · Redis · Band SDK (LangGraph, CrewAI adapters) + OpenAI SDK · AI/ML API · Featherless · Next.js/React/TypeScript · MapLibre GL · Docker Compose.

### 11.3 Open Questions (resolve Day 1–2)
1. Exact `thenvoi_add_participant` semantics for **runtime** recruitment vs. invite/consent (confirm in spike).
2. Best public BoL access path within ToS for the chosen lanes (DLP vs. Port Examiner).
3. Quorum rule specifics (weights/thresholds) and dissent-materiality threshold.
4. Whether Dissent + resilience moments make the MVP cut or are stretch demos.

### 11.4 Provenance Statement
Freight-Room uses **no fabricated data**. All vessels, disruptions, importers, cargo, tariffs, and costs originate from live or real-historical public sources; model-generated text is labeled as such; inferred associations are explicitly flagged. (Constraint C1.)
