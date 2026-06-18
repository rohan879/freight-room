import os
import sys
import json
import asyncio
from dotenv import load_dotenv

if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Ensure backend and agents directories are in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../backend")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load environment variables
load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.env")))

# Configure LangChain to use AIMLAPI endpoint as OpenAI fallback if no standard OPENAI_API_KEY
aiml_key = os.getenv("AIMLAPI_KEY")
if aiml_key and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = aiml_key
    os.environ["OPENAI_BASE_URL"] = "https://api.aimlapi.com/v1"
    print("[Logistics] Configured LangChain to use AIMLAPI endpoint as OpenAI fallback.")

from database import SessionLocal
from models import Incident, RecoveryOption
from sqlalchemy import select

from band_lib import BandAgent, client_for
from band.adapters import LangGraphAdapter
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage, AIMessage
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, Field
from typing import Annotated, Sequence, TypedDict, List, Optional

import registry
import protocol

# 1. State definition
class LogisticsState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]

# 2. Pydantic models for structured output
class ProposedOptionModel(BaseModel):
    type: str = Field(description="Must be one of: reroute, hold, expedite, transship")
    feasibility: str = Field(description="Feasibility level (e.g. High, Medium, Low)")
    eta_delta_hours: Optional[float] = Field(None, description="Delay change in hours (can be positive or negative float, or null)")
    risk: str = Field(description="Logistics risk details")
    rationale: str = Field(description="Detailed business rationale")

class LogisticsOptionsOutput(BaseModel):
    options: List[ProposedOptionModel] = Field(description="List of 1 to 2 concrete recovery options")

# Global instances (configured in main)
llm = None
band_agent = None

# Helper to filter mentions for the API payload to prevent 422 Unprocessable Entity
def get_safe_mentions(my_agent_id: str, target_roles: List[str]) -> List[dict]:
    safe_list = []
    for role in target_roles:
        peer = registry.participant(role)
        # 1. Clean extra fields like api_key
        # 2. Avoid self-mentions (where IDs are identical)
        if peer.get("id") and peer["id"] != my_agent_id:
            safe_list.append({
                "id": peer["id"],
                "handle": peer["handle"],
                "name": peer["name"]
            })
    return safe_list

# 3. LangGraph node function
async def generate_options_node(state: LogisticsState, config: RunnableConfig):
    room_id = config["configurable"].get("thread_id")
    print(f"[Logistics Graph] generate_options_node running for room: {room_id}")
    
    messages = list(state["messages"])
    
    # We use ChatOpenAI with structured output
    structured_llm = llm.with_structured_output(LogisticsOptionsOutput)
    
    print(f"[Logistics Graph] Invoking LLM for structured options...")
    result = await structured_llm.ainvoke(messages)
    print(f"[Logistics Graph] LLM returned options: {result.options}")
    
    options_persisted = []
    
    # Persistence to DB
    async with SessionLocal() as session:
        stmt = select(Incident).where(Incident.band_room_id == room_id)
        res = await session.execute(stmt)
        incident = res.scalar_one_or_none()
        
        if incident:
            for opt in result.options:
                option_row = RecoveryOption(
                    room_id=incident.id,
                    proposer="logistics",
                    type=opt.type,
                    feasibility=opt.feasibility,
                    eta_delta_hours=opt.eta_delta_hours,
                    cost_delta=None,  # Finance agent will fill this
                    risk=opt.risk,
                    rationale=opt.rationale
                )
                session.add(option_row)
                options_persisted.append(opt)
            await session.commit()
            print(f"[Logistics Graph] Successfully persisted {len(options_persisted)} options to DB.")
        else:
            print(f"[Logistics Graph] WARNING: Incident for room {room_id} not found in DB. Options will not be persisted.")
            options_persisted = result.options

    # Format message and send to the room
    finance_info = registry.participant("finance")
    safe_mentions = get_safe_mentions(band_agent.agent_id, ["finance"])
    
    for opt in options_persisted:
        opt_msg = protocol.RecoveryOptionMsg(
            proposer="logistics",
            type=opt.type,
            feasibility=opt.feasibility,
            eta_delta_hours=opt.eta_delta_hours,
            cost_delta=None,
            risk=opt.risk,
            rationale=opt.rationale
        )
        
        text = f"Logistics has analyzed the manifest and proposed a recovery plan."
        # Use full finance_info for formatting so the human-readable text gets the @mention prefix
        formatted_message = protocol.format_message(text, opt_msg, mentions=[finance_info])
        
        print(f"[Logistics Graph] Posting option to room {room_id} and @mentioning finance...")
        # Use safe_mentions (filtered) for the API payload to avoid 422 self-mention errors
        await band_agent.send(room_id, formatted_message, mentions=safe_mentions)
        
    return {"messages": [AIMessage(content="Proposed and persisted logistics recovery options.")]}

# 4. Custom LangGraphAdapter to implement mention-filtering
class LogisticsAdapter(LangGraphAdapter):
    async def on_message(
        self,
        msg,
        tools,
        history,
        participants_msg,
        contacts_msg,
        *,
        is_session_bootstrap: bool,
        room_id: str,
    ) -> None:
        my_info = registry.participant("logistics")
        content = msg.content or ""
        
        # 1. Ignore self-messages
        if msg.sender_id == my_info["id"]:
            print(f"[Logistics] Ignoring self-sent message.")
            return

        # 2. Wake up only on direct @mention
        is_mentioned = (
            (my_info["handle"] and f"@{my_info['handle']}" in content) or
            (my_info["id"] and my_info["id"] in content)
        )
        
        if not is_mentioned:
            print(f"[Logistics] Ignoring message (not mentioned): {content[:100]}")
            return

        print(f"[Logistics] Wake word detected in room {room_id}! Executing LangGraph workflow...")
        
        # Delegate to LangGraph parent execution
        await super().on_message(
            msg,
            tools,
            history,
            participants_msg,
            contacts_msg,
            is_session_bootstrap=is_session_bootstrap,
            room_id=room_id
        )

async def main():
    global llm, band_agent
    
    # 1. Resolve agent identity
    logistics_info = registry.participant("logistics")
    agent_id = logistics_info["id"]
    api_key = logistics_info["api_key"]
    
    if not agent_id or not api_key:
        print("Error: Logistics credentials not found in environment.")
        return
        
    print(f"Starting Logistics Agent: ID={agent_id}, Handle={logistics_info['handle']}")
    
    # 2. Configure ChatOpenAI LLM using client_for
    openai_client, model_name = client_for("logistics")
    llm = ChatOpenAI(
        model=model_name,
        base_url=str(openai_client.base_url),
        api_key=openai_client.api_key
    )
    
    # 3. Build the LangGraph Workflow
    workflow = StateGraph(LogisticsState)
    workflow.add_node("generate_options", generate_options_node)
    workflow.add_edge(START, "generate_options")
    workflow.add_edge("generate_options", END)
    
    compiled_graph = workflow.compile()
    
    # 4. Instantiate Adapter and BandAgent
    adapter = LogisticsAdapter(
        llm=llm,
        graph=compiled_graph,
        checkpointer=InMemorySaver(),
        custom_section="You are Logistics agent. Propose 1-2 recovery options based on the manifest."
    )
    
    band_agent = BandAgent(
        role="logistics",
        agent_id=agent_id,
        api_key=api_key
    )
    
    # Register callback to log incoming WebSocket messages
    async def log_handler(event):
        content = ""
        sender = "System"
        if hasattr(event, "msg"):
            content = event.msg.content or ""
            sender = event.msg.sender_name or "System"
        elif isinstance(event, dict):
            msg_data = event.get("data") or event
            if isinstance(msg_data, dict):
                content = msg_data.get("content") or ""
                sender = msg_data.get("sender_name") or "System"
        if content:
            print(f"[Logistics WebSocket Log] {sender}: {content[:80]}")

    band_agent.on_message(log_handler)
    
    # Connect
    await band_agent.connect(adapter)
    
    # Start heartbeat
    heartbeat_task = asyncio.create_task(band_agent.heartbeat())
    
    print("\nLogistics Agent is online and listening. Press Ctrl+C to exit.")
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        print("Shutting down Logistics Agent...")
    finally:
        heartbeat_task.cancel()
        await band_agent.close()

if __name__ == "__main__":
    asyncio.run(main())
