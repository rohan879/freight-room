# Day 3 — Dhruv · Quorum + Dissent + Decision Layer (CRITICAL PATH)
**Freight-Room · Wednesday, June 17, 2026**

> You built the Sentinel + the shared interfaces. Today you add the part that makes this a *decision* system, not a chat: after options are collected, agents **vote**, a **Dissent agent** attacks the leading option, and you produce **one recommendation with recorded dissent** for the human. You also fix the foundation the bigger room needs (**distinct Band agents**) and own the phase machine + the human-decision loop back into the room. This is your PromptConsensus wheelhouse.

## Objective
1. **Distinct-agent registry**: real `BAND_AGENT_ID_<ROLE>` for every role; drop the reuse-fallbacks; add `procurement, customer_impact, dissent`.
2. **Dissent agent** + **quorum vote** → recommendation; extend the phase machine.
3. **Human-decision loop**: Sentinel subscribes to Redis `decisions`, posts the human decision into the room, sets phase.
4. Migrate Sentinel's room_events to the **single `events.publish_room_event` shape** (Contract B).

## Prereqs
- `agents/sentinel/main.py`, `agents/registry.py`, `agents/protocol.py`; `models.py` (`Vote`, `Dissent`, `Decision`, `Incident.phase`).
- Day-1 finding: same-account recruitment instant/active; @mention required; self-mention = 422.

## Tasks

### 1. Distinct agents + registry (do FIRST — unblocks Chaitanya's new agents)
- In the Band UI (shared account) register distinct remote agents: `logistics, carrier, finance, procurement, customer_impact, dissent` (sentinel already exists). Put `BAND_AGENT_ID_<ROLE>`/`BAND_API_KEY_<ROLE>` in the secret store + `.env`.
- `registry.py`: extend `ROLES`; **remove the "reuse Sentinel/Carrier keys" fallbacks** (lines ~33-38) now that each role is real; `all_recruitable()` → `["logistics","carrier","finance","procurement","customer_impact"]` (dissent recruited at evaluation time, or up-front — your call).
- This kills the `logistics_peer["id"] == sentinel_agent.agent_id` self-mention special-case in `sentinel/main.py` — simplify that seed handoff to always @mention real logistics.

### 2. Dissent agent (`agents/dissent/main.py`)
- Scaffold from `agents/finance/main.py` (mention-gated adapter). Model: `client_for("dissent")` (`google/gemma-3-4b-it` — a *different* model = genuine adversary).
- Trigger: Sentinel @mentions dissent during `evaluating`. Read options from DB (`RecoveryOption` for the incident) or `get_context(room_id)`.
- Job: attack the **leading** option — surface the strongest concrete objection (cost blow-up, infeasibility, SLA breach, tariff misread). Write a `Dissent` row (`target_option_id`, `objection`, `material` bool, `basis`). Post the objection in-room (@mention sentinel). If it can't find a coherent objection, say so explicitly (that *strengthens* the recommendation).

### 3. Quorum vote → recommendation (in Sentinel)
- On `options_collected`, advance phase to `evaluating`, then collect a quorum. Two viable Day-3 approaches (pick the simpler that works):
  - **(a) Agents vote:** Sentinel @mentions logistics/carrier/finance/procurement asking each to post a `Vote` (option_id + confidence 0-1 + rationale) via a small protocol addition; Sentinel tallies.
  - **(b) Sentinel tallies:** Sentinel computes a weighted score per option from existing fields (feasibility, eta_delta, cost_delta) + writes synthetic `Vote` rows attributed to each agent's stated position. Faster, fewer round-trips.
- Compute the **leading option**; @mention `dissent`; fold the recorded dissent in. If dissent is `material`, mark the recommendation "contested" (still surface it, flagged). Persist the recommendation (e.g., a `Decision`-precursor or a field on `Incident`/a `recommendation` room_event).
- Advance phase to `awaiting_approval`; publish `phase_change`.

### 4. Human-decision loop
- Subscribe the Sentinel to a Redis **`decisions`** channel (Rohan's endpoint publishes `{incident_id, action, actor, reason, option_id}`).
- On a decision: post it into the Band room (@mention the cast: "Ops Manager APPROVED option #N — proceeding"), set `Incident.phase = approved|rejected`, publish a `decision` room_event. (Day-3 stops here; Day-4 = dossier.)

### 5. room_events reconciliation (Contract B)
- Replace the Sentinel's ad-hoc `redis_client.publish("room_events", json.dumps({...flat...}))` calls with `events.publish_room_event(kind, room_id, ts, payload)` using the agreed payloads. Coordinate with Rohan (owner) + Varun (renderer).

## Definition of Done
- [ ] Distinct agents registered; `registry.py` reuse-fallbacks removed; self-mention special-case gone.
- [ ] Dissent agent online → writes `Dissent` row + posts objection on @mention.
- [ ] Quorum produces a single recommendation (+ recorded dissent); phase → `awaiting_approval`.
- [ ] Sentinel consumes Redis `decisions` → posts decision in room + sets `approved|rejected`.
- [ ] All Sentinel room_events go through `events.publish_room_event` (one shape).

## Dependencies
- **Needs:** distinct agent registrations (you + team); Rohan's decision endpoint + `decisions` channel; Vraj's real importers for a meaningful seed.
- **Provides:** the decision layer + recommendation + phase transitions → Varun renders them, Rohan's endpoint completes them.

## Gate contribution
Owns gate items 1 & 3 (distinct agents; quorum+dissent→recommendation) and the Sentinel half of item 6 (human decision into the room). **The decision spine runs through you.**
