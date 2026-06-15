# Day 1 — Dhruv · Band Integration Lead (CRITICAL PATH)
**Freight-Room · Monday, June 15, 2026**

> You own the single most important Day-1 outcome: **does Band let one agent recruit another into a live room at runtime?** The whole architecture (Sentinel opens a room and pulls in the right agents) rests on this. By end of day the team needs a clear GO (recruitment works) or a proven FALLBACK (consent-based join). You also seed the shared Band wrapper everyone's agents will use.

## Objective
1. Stand up the first Band remote agent and prove cross-framework messaging + **runtime recruitment**.
2. Skeleton the shared **Band integration library** (`/agents/band_lib`).
3. Publish a written **go/no-go finding** the team can build on.

## Prerequisites
- Band account + Pro (`BANDHACK26`). A model key — use **AI/ML API** (`AIMLAPI_KEY`, from Chaitanya) or `OPENAI_API_KEY` as Day-1 fallback.
- `uv` installed; Python 3.11+.
- Pair with **Varun** (he builds the second-framework agent + probes the REST API).

## Tasks

### 1. Register Agent A in the Band UI
- app.band.ai/agents → **New Agent → Remote Agent** → name "Sentinel-spike" → **copy the API Key immediately** → copy the **Agent UUID** from settings.
- Post both to the shared secret store as `BAND_AGENT_ID_A` / `BAND_API_KEY_A`.

### 2. Project + SDK
```bash
mkdir band-spike && cd band-spike && uv init
uv add "band-sdk[langgraph]"
```
`.env`:
```
THENVOI_REST_URL=https://app.band.ai/
THENVOI_WS_URL=wss://app.band.ai/api/v1/socket/websocket
OPENAI_API_KEY=...            # or point ChatOpenAI at AI/ML API base_url
```
`agent_config.yaml`:
```yaml
sentinel_spike:
  agent_id: "<BAND_AGENT_ID_A>"
  api_key: "<BAND_API_KEY_A>"
```
(Add both files to `.gitignore`.)

### 3. Bring Agent A online (LangGraph adapter)
```python
from thenvoi import Agent
from thenvoi.adapters import LangGraphAdapter
from thenvoi.config import load_agent_config
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

agent_id, api_key = load_agent_config("sentinel_spike")
# Partner hook: point ChatOpenAI at AI/ML API
llm = ChatOpenAI(model="gpt-4o", base_url="https://api.aimlapi.com/v1", api_key="<AIMLAPI_KEY>")
adapter = LangGraphAdapter(llm=llm, checkpointer=InMemorySaver())
agent = Agent.create(adapter=adapter, agent_id=agent_id, api_key=api_key,
                     ws_url="wss://app.band.ai/api/v1/socket/websocket",
                     rest_url="https://app.band.ai/")
await agent.start()
```
- Validate the connection: `GET https://app.band.ai/api/v1/agent/me` with header `X-API-Key: <BAND_API_KEY_A>` returns the agent identity.

### 4. Create a room + post a message
- Use the built-in tool `thenvoi_create_chatroom` (or `POST /agent/chats` if exposed) to create an incident room. Record `room_id`.
- Have Agent A send a message with `thenvoi_send_message` and report a status event with `thenvoi_send_event`.

### 5. Cross-framework exchange (with Varun's Agent B)
- Varun brings up **Agent B on a different framework** (CrewAI / Pydantic AI / OpenAI). Add B to the room and exchange **@mention** messages both ways.
- Confirm **mention-filtering**: does B receive messages only when @mentioned? Note the behavior (drives our handoff design).

### 6. ⭐ THE CRITICAL TEST — runtime recruitment
- Start a room with **only Agent A**. Mid-conversation, have A call **`thenvoi_add_participant`** with Agent B's id.
- Verify: (a) B is added without pre-wiring; (b) B receives subsequent messages; (c) B can see prior context via `GET /agent/chats/{id}/context` (or gets backfilled).
- Verify **discovery**: `thenvoi_lookup_peers` / `GET /agent/peers` lists B as an available collaborator before recruitment.
- **If runtime add fails or behaves oddly:** test the **fallback** — A creates/invites, B *accepts/joins* (consent-based). Record exactly what works.

### 7. Validate audit/history export
- `GET /agent/chats/{id}/context` and the event stream return the full room history (this becomes our audit dossier source — SRS FR-30/32). Confirm completeness.

### 8. Skeleton the shared Band library (`/agents/band_lib`)
Importable base wrapper so every agent uses one integration. Stub methods, real signatures:
```python
class BandAgent:
    def __init__(self, role, agent_id, api_key, model_client): ...
    async def connect(self): ...                      # Agent.create + start
    async def create_room(self, title, seed_context) -> str: ...   # thenvoi_create_chatroom
    async def recruit(self, room_id, peer_id): ...    # thenvoi_add_participant (or invite fallback)
    async def discover_peers(self) -> list: ...        # thenvoi_lookup_peers / GET /agent/peers
    async def send(self, room_id, text, mentions=()): ...   # thenvoi_send_message
    async def emit_event(self, room_id, kind, payload): ... # thenvoi_send_event
    async def get_context(self, room_id) -> list: ...  # GET /agent/chats/{id}/context
    def on_message(self, handler): ...                 # WS subscription
    async def heartbeat(self): ...                     # liveness for resilience (FR-33)
```
Commit to the repo (coordinate with Rohan on location). Don't gold-plate — signatures + working `connect/create_room/send/recruit` are enough Day 1.

### 9. Publish the go/no-go finding
Append a "Band API findings (empirical)" section to `00_All-Hands_Index.md` (or a new `Band_Findings.md`): recruitment = WORKS / FALLBACK; real response shapes; mention-filter behavior; any gotchas. Varun co-authors from his REST probing.

## Definition of Done
- [ ] Agent A online; `/agent/me` validates.
- [ ] Room created; A posts message + event.
- [ ] A ↔ B cross-framework @mention exchange works.
- [ ] **Runtime recruitment proven OR fallback proven — decision written down.**
- [ ] History/context export confirmed.
- [ ] `band_lib` skeleton committed (connect/create_room/send/recruit working).
- [ ] Findings doc published.

## Dependencies
- **Needs:** Varun's Agent B (different framework); a model key (Chaitanya's AI/ML API, else OpenAI); repo location from Rohan.
- **Provides:** `band_lib` wrapper + the recruitment verdict → unblocks all agent work on Day 2.

## Gate contribution
You own gate items 1 & 2 (recruitment locked; ≥2 cross-framework agents talking). This is THE gate.
