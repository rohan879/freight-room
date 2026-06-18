# Day 3 — Chaitanya · New Agents (Procurement + Customer-Impact)
**Freight-Room · Wednesday, June 17, 2026**

> You own the partner-model layer; today you grow the room. Two new agents widen the cast and — critically — **add a third agent framework (CrewAI)** to make the cross-framework story undeniable. Procurement finds alternate supply when cargo is stuck; Customer-Impact translates the disruption into downstream order/SLA pain. Both follow the proven Day-2 agent template, so this is pattern-replication + keeping the partner models load-bearing.

## Objective
1. **Procurement agent** (`agents/procurement/main.py`, **CrewAI** — new framework).
2. **Customer-Impact agent** (`agents/customer_impact/main.py`).
3. Keep **AI/ML API + Featherless** load-bearing: add roles to `model_router`, update `Model_Map.md`.

## Prereqs
- Templates: `agents/logistics/main.py` (LangGraph, structured output, persist, mention-gated) and `agents/finance/main.py` (PydanticAI). Copy the **mention-gating + `get_safe_mentions` + `protocol.format_message`** pattern exactly.
- Dhruv's distinct agent registrations (`BAND_AGENT_ID_PROCUREMENT`, `BAND_AGENT_ID_CUSTOMER_IMPACT`) + `registry.py` roles. `model_router.client_for(role)`.

## Tasks

### 1. Procurement agent (CrewAI)
- `uv add crewai` (or `band-sdk[crewai]` if the adapter is packaged). Use the **CrewAI Band adapter** (mirror how `carrier` uses `PydanticAIAdapter`); if no first-party CrewAI adapter exists, wrap a CrewAI crew inside a thin adapter that implements the same mention-gated `on_message` and calls `band_agent.send`.
- Trigger: @mentioned by Logistics/Sentinel. Job: propose **alternate-supply / substitution / partial-shipment** options for the at-risk cargo (use the affected importers + cargo_desc from the incident). Emit a structured `RecoveryOptionMsg` (`type` e.g. `alt_supply`, `substitute`, `partial_release`), persist a `RecoveryOption` (`proposer="procurement"`), and @mention **finance** for costing (same handoff as logistics).
- Model: add `"procurement"` to `model_router.ROLE_MODELS` (a capable model — e.g. `gpt-4o` or a strong open model).

### 2. Customer-Impact agent
- Scaffold from `finance/main.py` (PydanticAI or LangGraph — your call; pick a *different* model via `model_router` to keep variety). 
- Trigger: @mentioned during negotiation. Job: for the **real affected importers**, assess downstream **order/SLA impact** and draft a short **stakeholder comms** note; emit a structured note/option (`proposer="customer_impact"`), persist, and @mention sentinel. Keep it grounded in the incident's real importer list (no invented customers — C1).

### 3. Keep partner integrations honest
- Add both roles to `model_router.ROLE_MODELS` and update `.docs/Model_Map.md` (role → model → provider → rationale) so the partner-prize narrative matches what runs.
- Confirm both new agents actually route through **AI/ML API** (the partner). Note latency so a slow agent doesn't stall the @mention chain.
- (If time) sanity-check the Featherless `classify_event()` is still on the live detector path (your Day-2 wiring).

### 4. Recruitment wiring
- Coordinate with Dhruv so `all_recruitable()` includes `procurement` (+ `customer_impact` if you want it in every room) and the Sentinel seeds/@mentions them in the handoff chain. Confirm they're recruited **active** (same-account) and wake on @mention.

## Definition of Done
- [ ] Procurement agent online on **CrewAI**, posts a structured alt-supply option, @mentions finance, persists.
- [ ] Customer-Impact agent online, posts grounded SLA-impact note for the real importers, persists.
- [ ] Both routed through AI/ML API; `model_router` + `Model_Map.md` updated.
- [ ] Both recruited into the room and wake on @mention (cross-framework count now ≥3: LangGraph + PydanticAI + CrewAI).

## Dependencies
- **Needs:** distinct agent creds + registry roles (Dhruv); real importers in the incident (Vraj); the established agent template (Day 2).
- **Provides:** a bigger, multi-framework room + the procurement/customer dimensions → strengthens originality + the cross-framework requirement + both partner prizes.

## Gate contribution
Co-owns gate item 2 (≥5 agents across ≥3 frameworks, incl. CrewAI Procurement).
