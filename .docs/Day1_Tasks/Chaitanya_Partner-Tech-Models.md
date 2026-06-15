# Day 1 — Chaitanya · Partner Tech & Models
**Freight-Room · Monday, June 15, 2026**

> Two partner prizes ($1,000 cash + $1,000 credits for AI/ML API; inference credits for Featherless) are won by **meaningful** integration, not bolted-on calls. You make both load-bearing on Day 1: AI/ML API becomes our **per-agent-role model router**, and a Featherless open-source model becomes a real **specialist agent** (event-severity classifier). You also publish the "model map" that gives the team its partner-prize narrative.

## Objective
1. Validate + wrap **AI/ML API** as the per-role model router (the partner hook every agent uses).
2. Validate **Featherless** and ship an event-severity **classifier prototype**.
3. Publish the **model map** (which model per agent role) + smoke-test cost/latency.

## Prerequisites
- Claim **AI/ML API** coupon via lablab → key `AIMLAPI_KEY`. Claim **Featherless** access with promo `BOA26` → key `FEATHERLESS_KEY`. Post both to the secret store.
- `openai` Python SDK (both APIs are OpenAI-compatible).

## Tasks

### 1. Validate AI/ML API (OpenAI-compatible)
- Base URL **`https://api.aimlapi.com/v1`**, auth = Bearer key. Confirm with the OpenAI SDK:
```python
from openai import OpenAI
api = OpenAI(api_key="<AIMLAPI_KEY>", base_url="https://api.aimlapi.com/v1")
r = api.chat.completions.create(
    model="gpt-4o",
    messages=[{"role":"user","content":"ping"}], max_tokens=16)
print(r.choices[0].message.content)
```
- Try a couple model ids to confirm multi-model access: `gpt-4o`, `google/gemma-3-4b-it`, `mistralai/Mistral-7B-Instruct-v0.2`, plus a Claude id. Note which respond + rough latency.

### 2. Build `model_router` (the partner hook)
- Small util: given an **agent role**, return a configured OpenAI-compatible client + model id, all via AI/ML API. This is what makes "different frontier model per role" real and one-line to use.
```python
ROLE_MODELS = {
  "logistics":  "gpt-4o",
  "finance":    "mistralai/Mistral-7B-Instruct-v0.2",
  "carrier":    "claude-3-5-sonnet",     # via AI/ML API id
  "dissent":    "google/gemma-3-4b-it",  # different model = genuine adversary
}
def client_for(role):
    return OpenAI(api_key=AIMLAPI_KEY, base_url="https://api.aimlapi.com/v1"), ROLE_MODELS[role]
```
- Hand this to Dhruv/Varun so their Band agents pull models through it (also usable as `ChatOpenAI(base_url=..., model=...)` for LangGraph).

### 3. Validate Featherless (OpenAI-compatible)
- Base URL **`https://api.featherless.ai/v1`** (confirm on the Featherless setup guide), auth = Bearer `FEATHERLESS_KEY`. Smoke-test a small fast model, e.g. **`Qwen2.5-1.5B-Instruct`** (also note `Qwen2.5-0.5B-Instruct`, and `Qwen2.5-Coder-1.5B-Instruct` for any code tasks).

### 4. Event-severity classifier prototype (Featherless specialist agent — SRS FR-26)
- Function `classify_event(event) -> {severity: 0-1, entities: {...}}`:
  - Input: a normalized disruption (vessel, port, dwell minutes / ETA-slip hours, vessel type).
  - Output: a severity score + extracted entities, on a **Featherless open-source model** — this is our "specialized open-source model as one agent" story (mirrors the PlutusAudit-on-Featherless winner pattern).
- Keep it a clean, importable function; Day 2 Manush wires it into the detection pipeline to populate `DisruptionEvent.severity`.

### 5. Publish the model map (partner-prize narrative)
- Short `.docs/Model_Map.md`: each agent role → model + provider (AI/ML API vs Featherless) + 1-line rationale (why that model for that role). This doubles as the slide that wins "Best Use of AI/ML API" and "Best Use of Featherless."

### 6. Smoke-test cost/latency
- Rough per-call latency + token cost for the routed models so we can size the ~90-second demo and avoid a slow agent stalling the room.

## Definition of Done
- [ ] AI/ML API validated; ≥3 distinct models reachable; `model_router` shared with agent authors.
- [ ] Featherless validated; `classify_event()` returns severity + entities on an OSS model.
- [ ] `.docs/Model_Map.md` published.
- [ ] Latency/cost notes captured.

## Dependencies
- **Needs:** keys (your own claims); repo location (Rohan).
- **Provides:** `model_router` + keys → unblocks Dhruv/Varun's agents; `classify_event()` → Manush's Day-2 detection; the partner-prize narrative.

## Gate contribution
Owns gate item 6 (both partner APIs validated; router + classifier working).
