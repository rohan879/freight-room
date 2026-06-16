# Day 2 — Varun · Negotiation Agents (Logistics + Carrier)
**Freight-Room · Tuesday, June 16, 2026**

> You built the Carrier spike yesterday (`agents/carrier_spike/main.py`, PydanticAI). Today you build the **two real negotiating agents on two different frameworks** that turn the Sentinel's seeded context into **structured recovery options** — the substance judges watch happen in the room. Cross-framework is a hard requirement: Logistics on **LangGraph**, Carrier on **PydanticAI**. Everything flows through Band with @mention handoffs.

## Objective
1. **Logistics agent** (`agents/logistics/main.py`, LangGraph) — proposes reroute/hold/expedite options.
2. **Carrier-Counterpart agent** (`agents/carrier/main.py`, PydanticAI) — represents the carrier; responds with tariff-grounded positions.
3. Both emit **structured `RecoveryOptionMsg`** (Dhruv's `protocol.py`), persist to `options`, and **@mention** the next agent.

## Prereqs
- Templates: `agents/sentinel_spike/main.py` (LangGraph) + `agents/carrier_spike/main.py` (PydanticAI) — copy their connect/heartbeat scaffold.
- `band_lib.BandAgent`, `model_router.client_for(role)`, Dhruv's `registry.py` + `protocol.py`.
- Day-1 finding: only wake on `@mention`; respond by @mentioning the next role; never self-mention.

## Tasks

### 1. Logistics agent (LangGraph, model `gpt-4o` via AI/ML API)
- Scaffold from `sentinel_spike/main.py`: `LangGraphAdapter(llm=ChatOpenAI(base_url=AIMLAPI, model="gpt-4o"))` + `BandAgent(role="logistics", BAND_AGENT_ID_LOGISTICS...)`.
- `on_message`: when @mentioned by the Sentinel with an incident manifest, generate **1–2 concrete options** (`type ∈ {reroute, hold, expedite, transship}`) with `feasibility`, `eta_delta_hours`, `risk`, `rationale`. Leave `cost_delta=None` (Finance fills it).
- Post via `protocol.format_message(...)` and **@mention `finance`** (to get costs) — `band_agent.send(room_id, text, mentions=[registry.participant("finance")])`.
- Persist each option to `options` (proposer="logistics").

### 2. Carrier-Counterpart agent (PydanticAI, model `claude-sonnet-4-6` via AI/ML API)
- Scaffold from `carrier_spike/main.py` (`PydanticAIAdapter`). Role `carrier`, `BAND_AGENT_ID_CARRIER`.
- Represents the **carrier's** position: when @mentioned, respond to the proposed options with carrier feasibility/constraints and (Day-3 dispute seed) reference real tariff terms. Day-2 minimum: post one structured counter-position and @mention back to Sentinel/Finance.
- Persist as an `option`/note (proposer="carrier").

### 3. Make handoffs explicit & visible
- Always include the human-readable @mention line + the fenced `json` option block (Dhruv's convention) so the dashboard feed and the next agent both parse cleanly.
- Use `registry.participant(role)` for the `mentions` payload (`{id, handle, name}`). Confirm the receiving agent actually wakes (mention-filter).

### 4. Wire room context
- On wake, the agent may need prior context: `await band_agent.get_context(room_id)` (same-account → full history) to read the manifest + earlier options before responding.
- Emit a `message`/`option_added` `room_events` payload (or let the Sentinel/bridge mirror room messages — coordinate with Rohan so the dashboard shows each option).

## Definition of Done
- [ ] Logistics agent online (LangGraph) → posts ≥1 structured option on Sentinel's @mention, @mentions Finance.
- [ ] Carrier agent online (PydanticAI) → posts a structured counter-position via @mention.
- [ ] Both persist to `options`; both parse/emit via `protocol.py`.
- [ ] Cross-framework confirmed (LangGraph + PydanticAI + Finance's framework = ≥3) collaborating in one room.

## Dependencies
- **Needs:** `registry.py` + `protocol.py` (Dhruv); seeded room + recruitment (Dhruv); `model_router` (Chaitanya/Day-1).
- **Provides:** the actual options/handoffs that Finance costs and the dashboard renders → the visible substance of the demo.

## Note (downstream)
- You own the **war-room dashboard** on Day 3 (map + structured room feed + options table from `options`). Keep that in mind as you shape the `room_events` you emit today.

## Gate contribution
Co-owns gate item 3 (≥3 agents across ≥3 frameworks exchanging structured options via Band).
