# Day 2 — Dhruv · Sentinel + Room Orchestration (CRITICAL PATH)
**Freight-Room · Tuesday, June 16, 2026**

> You proved recruitment yesterday (`agents/run_recruitment_test.py`) and own `band_lib`. Today you turn the spike into the **real Sentinel**: it listens for a disruption, **opens a Band room, recruits the right agents at runtime, and seeds the structured context** that drives the negotiation. You also own the two shared interfaces everyone codes against (`registry.py`, `protocol.py`). This is the spine — if your piece is solid, the thin thread closes.

## Objective
1. **Sentinel agent** (`agents/sentinel/main.py`): `disruptions` → create room → `Incident` → recruit → seed → drive first handoff.
2. **Shared interfaces:** `agents/registry.py` (role→id/handle/name) and `agents/protocol.py` (structured option schema).
3. **Room/Incident state:** persist `Incident(band_room_id, phase)` + `Participant` rows; advance `phase`.

## Prereqs
- `band_lib.BandAgent` (your wrapper) + `agents/run_recruitment_test.py` (your proven flow — reuse it).
- Day-1 finding: **same-account recruitment = instant `active`**; **@mention required** every handoff. Register all agents under one account (Contract A).
- `affected_party_resolver.resolve_affected_parties()` (Vraj's data); `models.py` Incident/Participant.

## Tasks

### 1. `agents/registry.py` (shared — publish first, ~11 AM)
```python
# ROLE -> {agent_id, handle, name}, loaded from BAND_AGENT_ID_<ROLE> / handles
ROLES = ["sentinel", "logistics", "carrier", "finance"]   # Day-2 cast
def participant(role): ...      # -> {"id":..., "handle":..., "name":...} for mentions
def all_recruitable(): ...      # roles the Sentinel pulls in (everyone but sentinel)
```
Populate handles by calling `/agent/me` per agent once and caching, or from env. Varun/Chaitanya import this to build `mentions=[participant("...")]`.

### 2. `agents/protocol.py` (shared)
Pydantic models for structured negotiation (Varun/Chaitanya produce, you persist):
```python
class RecoveryOptionMsg(BaseModel):
    proposer: str; type: str; feasibility: str
    eta_delta_hours: float | None; cost_delta: float | None
    risk: str | None; rationale: str | None
```
Convention: agents post a human line that **@mentions** the next agent, plus a fenced ```json block``` with the `RecoveryOptionMsg`. Provide `parse_option(text)` + `format_message(text, option, mentions)` helpers so everyone serializes identically.

### 3. Sentinel agent (`agents/sentinel/main.py`)
Mirror `run_recruitment_test.py` structure (LangGraph adapter, `BandAgent`, heartbeat). Then:
1. **Connect** Sentinel; subscribe to Redis `disruptions`.
2. On a disruption msg:
   - `room_id = await sentinel.create_room(...)`; insert `Incident(band_room_id=room_id, event_id, phase="detected")`.
   - `parties = await resolve_affected_parties(session, vessel=..., carrier=..., arrival_port=...)` → real importers (note `inferred` flags).
   - **Recruit** each role from `registry.all_recruitable()`: `await sentinel.recruit(room_id, participant(role)["id"])` → insert `Participant` rows (`status="active"` same-account). Emit `agent_recruited` to `room_events` (via Rohan's bridge / Redis).
   - **Seed context:** post one structured message that @mentions Logistics (kick off) containing the incident manifest: vessel, port, disruption type/severity, **affected importers (real, with inference labels)**, and the baseline D&D exposure placeholder (Finance fills real numbers). Advance `phase="negotiating"`.
3. **Drive handoffs:** the @mention chain is Sentinel→Logistics→(Carrier/Finance)→back. Keep the Sentinel listening; when options have been posted by the cast, advance `phase` (Day-2: stop at "options_collected"; quorum/human gate are Day 3).
4. **Publish `room_events`** at each step (`room_created`, `agent_recruited`, `phase_change`) so the dashboard shows the room forming.

### 4. Room title / seed nuance
`BandAgent.create_room()` currently sends `{"chat": {}}` (server titles it "New Session"). Either (a) accept the default and rely on the seeded first message for context, or (b) extend the wrapper to PATCH the title to `Incident #<id> — <vessel> @ <port>`. (a) is fine for Day 2; do (b) only if quick.

## Definition of Done
- [ ] `registry.py` + `protocol.py` published early; Varun/Chaitanya unblocked.
- [ ] Sentinel subscribes to `disruptions` and, per event, **creates a room + `Incident` + `Participant` rows**.
- [ ] **≥3 agents recruited at runtime** (instant/active) and visibly added to the room.
- [ ] Seeded context message includes **real affected importers** and @mentions the first agent.
- [ ] `room_events` published for room_created / agent_recruited / phase_change.

## Dependencies
- **Needs:** `disruptions` publishes (Kelin); resolver data loaded (Vraj); Redis bridge contract (Rohan); agents online (Varun/Chaitanya).
- **Provides:** the room + recruitment + seed + shared `registry.py`/`protocol.py` → unblocks every agent author and the dashboard.

## Gate contribution
Owns gate item 2 (Sentinel opens room, recruits, seeds) and the shared protocol that makes item 3 possible. **The spine runs through you.**
