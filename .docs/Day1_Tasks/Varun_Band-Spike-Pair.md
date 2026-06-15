# Day 1 — Varun · Band Spike Pair / Second-Framework Agent
**Freight-Room · Monday, June 15, 2026**

> *(Reassigned from Rohan — your OpenAI-agent integration work on HexMaze + the OpenClaw agent skill makes you a strong second-agent builder.)*
> You make the spike "cross-framework" (a hard hackathon requirement) by bringing up the **second agent on a different framework**, and you turn Band's thin docs into the team's **empirical API reference** by probing the REST endpoints directly. You are Dhruv's pair on the critical path. (You pick up the dashboard on Day 3 — today you're on the spike.)

## Objective
1. Build **Agent B on a different framework** from Dhruv's LangGraph (use CrewAI / Pydantic AI / OpenAI adapter).
2. Co-run the cross-framework + recruitment tests (you are the agent that gets recruited).
3. **Document real Band API behavior** (response shapes, mention-filtering, recruitment semantics).

## Prerequisites
- Band account + Pro. Model key (AI/ML API via Chaitanya, or OpenAI fallback). `uv`, Python 3.11+.
- Pair channel open with Dhruv.

## Tasks

### 1. Register Agent B (different framework)
- app.band.ai/agents → New Agent → Remote Agent → name "Carrier-spike" → copy API Key + UUID → post as `BAND_AGENT_ID_B` / `BAND_API_KEY_B`.
- Install a **different adapter** than Dhruv to satisfy the cross-framework rule. Available adapters: LangGraph, **CrewAI**, **Pydantic AI**, **Anthropic**, **OpenAI/Codex**, Claude SDK, Parlant, ACP.
```bash
uv add "band-sdk[crewai]"     # or [openai] / [pydantic-ai]
```

### 2. Bring Agent B online
- Mirror Dhruv's `Agent.create(...) / await agent.start()` but with your adapter. Validate `GET /agent/me` (header `X-API-Key: <BAND_API_KEY_B>`).

### 3. Cross-framework messaging
- Join the room Dhruv created; exchange **@mention** messages A↔B. Confirm a LangGraph agent and a CrewAI/OpenAI agent genuinely interoperate through Band (this is the demo's headline).

### 4. Be the recruited agent (critical test)
- In Dhruv's test, Agent A calls `thenvoi_add_participant(B)` on a live room. Confirm from B's side: you start receiving messages, and you can pull prior context with `GET /agent/chats/{id}/context`.
- Then test the **fallback**: B accepts an invite / joins on consent. Record which path works cleanly.

### 5. ⭐ Probe the REST API directly (empirical reference)
Band's public docs are thin — capture **real** behavior with `httpx`/curl (header `X-API-Key`):
| Call | Record |
|---|---|
| `GET /api/v1/agent/me` | identity payload shape |
| `GET /api/v1/agent/peers` | how discovery lists peers (ids, names, availability) |
| `GET /api/v1/agent/chats` | active rooms shape |
| `GET /api/v1/agent/chats/{id}/context` | message history shape + whether it's mention-filtered |
| `GET /api/v1/agent/chats/{id}/participants` | participant list shape |
| `POST /api/v1/agent/chats/{id}/messages` | message body schema + mention syntax |
| `POST /api/v1/agent/chats/{id}/participants` | recruitment body schema + response |
- **Key question to answer:** does an agent see messages where it is NOT @mentioned? (Drives whether our agents must mention each other on every handoff.)

### 6. Co-author "Band API findings"
- With Dhruv, write the empirical reference (real JSON shapes, recruitment semantics, mention-filter rule, gotchas, rate-limit observations). This is the doc every agent author reads on Day 2.

## Definition of Done
- [ ] Agent B online on a non-LangGraph framework; `/agent/me` validates.
- [ ] A↔B cross-framework @mention exchange works.
- [ ] You confirmed recruitment from the recruited side (or fallback).
- [ ] **Empirical Band API findings documented** (shapes + mention-filter + recruitment).

## Dependencies
- **Needs:** Dhruv's room + recruitment driver; a model key (Chaitanya/OpenAI); repo from Rohan.
- **Provides:** the second framework (satisfies cross-framework rule) + the empirical API reference → unblocks all Day-2 agent authors.

## Note (downstream)
- The public **carrier D&D tariff + FMC** corpus collection (for cost-grounding + the carrier-dispute sub-flow) is owned by **Rohan/Vraj** on Day 2 — not a Day-1 task for you. You move to the **war-room dashboard** on Day 3.

## Gate contribution
Co-owns gate items 1 & 2 (recruitment locked; ≥2 cross-framework agents talking).
