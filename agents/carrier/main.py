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

# We must adjust openai env variables if we use AIMLAPI as a routing partner
aiml_key = os.getenv("AIMLAPI_KEY")
if aiml_key and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = aiml_key
    os.environ["OPENAI_BASE_URL"] = "https://api.aimlapi.com/v1"
    print("[Carrier] Configured Pydantic AI to use AIMLAPI endpoint as OpenAI fallback.")

from database import SessionLocal
from models import Incident, RecoveryOption, DisruptionEvent, Vessel, BolRecord
from cost import compute_dd_exposure
from fmc_rules import fmc_dispute_facts_text
from sqlalchemy import select

from band_lib import BandAgent, client_for
from band.adapters import PydanticAIAdapter
from pydantic_ai import Agent as PydanticAgent
from pydantic_ai.models.openai import OpenAIModel
from pydantic import BaseModel, Field
from typing import Optional

import registry
import protocol

# 1. Structured output definition
class CarrierCounterPosition(BaseModel):
    type: str = Field(description="Must be one of: reroute, hold, expedite, transship")
    feasibility: str = Field(description="Carrier feasibility (e.g. High, Medium, Low)")
    eta_delta_hours: Optional[float] = Field(None, description="Expected delay delta in hours")
    cost_delta: Optional[float] = Field(None, description="Additional tariff cost or waiver amount (positive or negative float)")
    risk: str = Field(description="Risks or constraints from the carrier perspective")
    rationale: str = Field(description="Tariff reference or contract basis for this position")

# Global instances (configured in main)
model = None
pydantic_agent = None
band_agent = None

async def run_carrier_decision(room_id: str, message_content: str):
    print(f"[Carrier Flow] Running decision for room: {room_id}")
    
    # 1. Resolve room context (carrier name, port name, and tariffs)
    carrier_name = ""
    port_name = ""
    equipment_type = "dry"
    tariff_cost = None
    tariff_info = "No published tariff on file for this carrier/port/equipment combination; no cost was inferred."
    
    async with SessionLocal() as session:
        stmt = select(Incident).where(Incident.band_room_id == room_id)
        res = await session.execute(stmt)
        incident = res.scalar_one_or_none()
        if incident:
            event_stmt = select(DisruptionEvent).where(DisruptionEvent.id == incident.event_id)
            event_res = await session.execute(event_stmt)
            event = event_res.scalar_one_or_none()
            if event:
                port_name = event.port or port_name
                vessel_stmt = select(Vessel).where(Vessel.mmsi == event.mmsi)
                vessel_res = await session.execute(vessel_stmt)
                vessel = vessel_res.scalar_one_or_none()
                if vessel:
                    bol_stmt = select(BolRecord).where(BolRecord.vessel_name == vessel.name).limit(1)
                    bol_res = await session.execute(bol_stmt)
                    bol = bol_res.scalar_one_or_none()
                    if bol:
                        carrier_name = bol.carrier or carrier_name
                        if bol.cargo_desc and any(word in bol.cargo_desc.lower() for word in ["reefer", "refrigerated", "temperature"]):
                            equipment_type = "reefer"

        if carrier_name and port_name:
            tariff_cost = await compute_dd_exposure(session, carrier_name, port_name, equipment_type, days=7)
            if tariff_cost.get("available"):
                tiers = "; ".join(
                    f"{tier['range']}: {tier['days']} day(s) at ${tier['rate']}/day"
                    for tier in tariff_cost["tier_breakdown"]
                ) or "within free time"
                tariff_info = (
                    f"Carrier={carrier_name}; Port={port_name}; Equipment={equipment_type}; "
                    f"Free days={tariff_cost['free_days']}; Seven-day exposure=${tariff_cost['amount']:.2f}; "
                    f"Current meter=${tariff_cost['per_day']:.2f}/day; Tier breakdown={tiers}; "
                    f"Source={tariff_cost['source_url']}; Basis={tariff_cost['basis']}"
                )
            else:
                tariff_info = f"{tariff_cost['basis']} Source: no cited tariff source matched."
        else:
            missing = []
            if not carrier_name:
                missing.append("carrier")
            if not port_name:
                missing.append("port")
            tariff_info = f"Missing {' and '.join(missing)} context; no tariff cost was inferred."

    print(f"[Carrier Flow] Resolved Carrier: {carrier_name or 'unknown'}, Port: {port_name or 'unknown'}")
    
    # 2. Pull message history from Band room for context
    history_logs = []
    try:
        ctx_data = await band_agent.get_context(room_id)
        if isinstance(ctx_data, list):
            for msg in ctx_data:
                sender = msg.get("sender_name") or "User"
                content = msg.get("content") or ""
                history_logs.append(f"[{sender}]: {content}")
    except Exception as e:
        print(f"[Carrier Flow] Failed to fetch chat context: {e}")
        
    room_history_text = "\n".join(history_logs) if history_logs else f"[User]: {message_content}"
    
    # 3. Formulate Prompt
    prompt = f"""
You are the Carrier-Counterpart agent representing carrier '{carrier_name}'.
The Freight-Room has detected a disruption at port '{port_name}'.

Active Demurrage / Detention Tariff Terms:
{tariff_info}

FMC Detention/Demurrage Dispute Facts:
{fmc_dispute_facts_text()}

Here is the conversation history in the room:
{room_history_text}

Logistics has proposed recovery options. As the Carrier:
1. Formulate a structured counter-position.
2. Select one of the logistics option types that is most feasible/acceptable for the carrier (or suggest a modified hold/reroute/expedite/transship).
3. Determine carrier feasibility (e.g. High, Medium, Low), eta_delta_hours, and carrier's proposed cost_delta only if the tariff terms above include a cited available tariff amount.
4. If no cited tariff is on file, set cost_delta to null and state that no published tariff is on file for this lane.
5. Provide risk details and a clear rationale referencing the specific tariff/free-time terms when available, plus the FMC dispute facts.

Ground your response only in the provided tariff rows and FMC facts. Do not invent carrier names, free days, per-day rates, or waiver amounts.
"""
    print(f"[Carrier Flow] Invoking PydanticAI model...")
    result = await pydantic_agent.run(prompt)
    print(f"[Carrier Flow] Model returned counter-position: {result.output}")
    if not tariff_cost or not tariff_cost.get("available"):
        result.output.cost_delta = None
        result.output.rationale = (
            f"{result.output.rationale}\n\n"
            f"No published tariff on file matched carrier={carrier_name or 'unknown'}, "
            f"port={port_name or 'unknown'}, equipment={equipment_type}; no tariff amount was inferred. "
            "Carrier position is grounded in FMC billing/dispute rules instead."
        ).strip()
    
    # 4. DB Persistence
    async with SessionLocal() as session:
        stmt = select(Incident).where(Incident.band_room_id == room_id)
        res = await session.execute(stmt)
        incident = res.scalar_one_or_none()
        
        if incident:
            option_row = RecoveryOption(
                room_id=incident.id,
                proposer="carrier",
                type=result.output.type,
                feasibility=result.output.feasibility,
                eta_delta_hours=result.output.eta_delta_hours,
                cost_delta=result.output.cost_delta,
                risk=result.output.risk,
                rationale=result.output.rationale,
                source="published_tariff" if tariff_cost and tariff_cost.get("available") else "fmc_rule",
                basis=tariff_info,
            )
            session.add(option_row)
            await session.commit()
            print(f"[Carrier Flow] Saved counter-position to DB.")
        else:
            print(f"[Carrier Flow] WARNING: Incident not found in DB. Counter-position will not be saved.")
            
    # Post response to room and mention Sentinel
    await post_carrier_reply(room_id, result.output)

# Helper to filter mentions for the API payload to prevent 422 Unprocessable Entity
def get_safe_mentions(my_agent_id: str, target_roles: list[str]) -> list[dict]:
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

# 5. Format and post message back to Sentinel
async def post_carrier_reply(room_id: str, data: CarrierCounterPosition):
    opt_msg = protocol.RecoveryOptionMsg(
        proposer="carrier",
        type=data.type,
        feasibility=data.feasibility,
        eta_delta_hours=data.eta_delta_hours,
        cost_delta=data.cost_delta,
        risk=data.risk,
        rationale=data.rationale
    )
    
    sentinel_info = registry.participant("sentinel")
    safe_mentions = get_safe_mentions(band_agent.agent_id, ["sentinel"])
    
    text = f"Carrier counterpart has posted a tariff-grounded counter-position."
    # Use full sentinel_info for formatting so the human-readable text gets the @mention prefix
    formatted_message = protocol.format_message(text, opt_msg, mentions=[sentinel_info])
    
    print(f"[Carrier Flow] Sending counter-position to room and @mentioning sentinel...")
    # Use safe_mentions (filtered) for the API payload to avoid 422 self-mention errors
    await band_agent.send(room_id, formatted_message, mentions=safe_mentions)

# 4. Custom PydanticAIAdapter to implement mention-filtering
class CarrierAdapter(PydanticAIAdapter):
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
        my_info = registry.participant("carrier")
        content = msg.content or ""
        
        # 1. Ignore self-messages
        if msg.sender_id == my_info["id"]:
            print(f"[Carrier] Ignoring self-sent message.")
            return

        # 2. Wake up only on direct @mention
        is_mentioned = (
            (my_info["handle"] and f"@{my_info['handle']}" in content) or
            (my_info["id"] and my_info["id"] in content)
        )
        
        if not is_mentioned:
            print(f"[Carrier] Ignoring message (not mentioned): {content[:100]}")
            return

        print(f"[Carrier] Wake word detected in room {room_id}! Running Carrier decision flow...")
        
        # Run the carrier decision flow asynchronously with error logging
        async def safe_run():
            try:
                await run_carrier_decision(room_id, content)
            except Exception as e:
                print(f"[Carrier Flow Error] Exception during carrier decision: {e}")
                import traceback
                traceback.print_exc()
        asyncio.create_task(safe_run())

async def main():
    global model, pydantic_agent, band_agent
    
    # 1. Resolve agent identity
    carrier_info = registry.participant("carrier")
    agent_id = carrier_info["id"]
    api_key = carrier_info["api_key"]
    
    if not agent_id or not api_key:
        print("Error: Carrier credentials not found in environment.")
        return
        
    print(f"Starting Carrier Agent: ID={agent_id}, Handle={carrier_info['handle']}")
    
    # 2. Configure PydanticAI model using standard environment fallback
    model = "openai:claude-sonnet-4-6"
    
    # 3. Build the PydanticAI agent
    pydantic_agent = PydanticAgent(
        model,
        output_type=CarrierCounterPosition,
        system_prompt="You are a professional ocean carrier representative negotiating supply chain disruptions."
    )
    
    # 4. Instantiate Adapter and BandAgent
    adapter = CarrierAdapter(
        model="openai:claude-sonnet-4-6", # placeholder for adapter initialization
        custom_section="You are Carrier agent. Negotiate tariff dispute resolutions."
    )
    
    band_agent = BandAgent(
        role="carrier",
        agent_id=agent_id,
        api_key=api_key
    )
    
    # Register WebSocket log callback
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
            print(f"[Carrier WebSocket Log] {sender}: {content[:80]}")

    band_agent.on_message(log_handler)
    
    # Connect
    await band_agent.connect(adapter)
    
    # Start heartbeat
    heartbeat_task = asyncio.create_task(band_agent.heartbeat())
    
    print("\nCarrier Agent is online and listening. Press Ctrl+C to exit.")
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        print("Shutting down Carrier Agent...")
    finally:
        heartbeat_task.cancel()
        await band_agent.close()

if __name__ == "__main__":
    asyncio.run(main())
