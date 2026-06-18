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

# Configure Pydantic AI to use AIMLAPI endpoint as OpenAI fallback if no standard OPENAI_API_KEY
aiml_key = os.getenv("AIMLAPI_KEY")
if aiml_key and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = aiml_key
    os.environ["OPENAI_BASE_URL"] = "https://api.aimlapi.com/v1"
    print("[Finance] Configured Pydantic AI to use AIMLAPI endpoint as OpenAI fallback.")
elif not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = "mock-key-for-startup"
    print("[Finance] Dummy OPENAI_API_KEY configured for startup.")

from database import SessionLocal
from models import Incident, RecoveryOption, DisruptionEvent, Vessel, BolRecord
from cost import compute_dd_exposure
from sqlalchemy import select

from band_lib import BandAgent, client_for
from band.adapters import PydanticAIAdapter
from pydantic_ai import Agent as PydanticAgent
from pydantic import BaseModel, Field
from typing import Optional, List

import registry
import protocol

# Global instances
band_agent = None
llm_client = None
model_name = None

class FinanceAnnotation(BaseModel):
    rationale: str = Field(description="1-2 sentence financial rationale citing the tariff rules, free days, and source URL.")

# Helper to filter mentions for the API payload to prevent 422 Unprocessable Entity
def get_safe_mentions(my_agent_id: str, target_roles: List[str]) -> List[dict]:
    safe_list = []
    for role in target_roles:
        peer = registry.participant(role)
        if peer.get("id") and peer["id"] != my_agent_id:
            safe_list.append({
                "id": peer["id"],
                "handle": peer["handle"],
                "name": peer["name"]
            })
    return safe_list

async def process_logistics_option(room_id: str, content: str):
    print(f"[Finance Agent] Processing message in room {room_id}")
    
    # Parse proposed option from the message
    opt_msg = protocol.parse_option(content)
    if not opt_msg:
        print("[Finance Agent] Message did not contain a valid RecoveryOptionMsg JSON block. Ignoring.")
        return
        
    if opt_msg.proposer not in ["logistics", "procurement"]:
        print(f"[Finance Agent] Ignoring option from non-logistics/procurement proposer: {opt_msg.proposer}")
        return
        
    print(f"[Finance Agent] Extracted option of type: {opt_msg.type}, ETA delta: {opt_msg.eta_delta_hours} hours")

    # 1. Resolve room context (carrier, port, equipment type, and baseline delay)
    carrier_name = "Maersk"
    port_name = "Port of Los Angeles"
    equipment_type = "Dry 40ft"
    baseline_days = 5.0
    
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
                # Calculate expected dwell from event if available
                # Kelin's detector might store dwell_minutes or eta_slip_hours in basis/metadata
                # Fallback to standard baseline if not clear
                # DB schema has type, severity, detected_at, basis, captured_at
                # Parse basis or default to 5 days
                # Let's inspect the event
                vessel_stmt = select(Vessel).where(Vessel.mmsi == event.mmsi)
                vessel_res = await session.execute(vessel_stmt)
                vessel = vessel_res.scalar_one_or_none()
                if vessel:
                    bol_stmt = select(BolRecord).where(BolRecord.vessel_name == vessel.name).limit(1)
                    bol_res = await session.execute(bol_stmt)
                    bol = bol_res.scalar_one_or_none()
                    if bol:
                        carrier_name = bol.carrier or carrier_name
                        if bol.cargo_desc and "reefer" in bol.cargo_desc.lower():
                            equipment_type = "Reefer 40ft"

        # 2. Compute D&D costs
        # Baseline days calculation
        option_eta_delta = opt_msg.eta_delta_hours or 0.0
        option_days = max(0.0, baseline_days + (option_eta_delta / 24.0))
        
        print(f"[Finance Agent] Calculating D&D for Carrier: {carrier_name}, Port: {port_name}, Equip: {equipment_type}")
        baseline_cost_data = await compute_dd_exposure(session, carrier_name, port_name, equipment_type, int(baseline_days))
        option_cost_data = await compute_dd_exposure(session, carrier_name, port_name, equipment_type, int(option_days))

        if baseline_cost_data.get("available") and option_cost_data.get("available"):
            baseline_amount = baseline_cost_data["amount"]
            option_amount = option_cost_data["amount"]
            cost_delta = option_amount - baseline_amount
            free_days = option_cost_data["free_days"]
            source_url = option_cost_data["source_url"]
            delta_label = f"${cost_delta:.2f}"
            rationale_text = (
                f"D&D cost delta of {delta_label} calculated using {carrier_name} tariff rules "
                f"({free_days} free days). Source: {source_url}"
            )
        else:
            baseline_amount = 0.0
            option_amount = 0.0
            cost_delta = None
            free_days = option_cost_data.get("free_days", 0)
            source_url = option_cost_data.get("source_url") or "No cited tariff source matched"
            delta_label = "unavailable"
            rationale_text = (
                "D&D tariff unavailable for this carrier/port/equipment combination; "
                f"{option_cost_data.get('basis') or baseline_cost_data.get('basis')}"
            )

        print(f"[Finance Agent] Baseline D&D: ${baseline_amount:.2f}, Option D&D: ${option_amount:.2f}, Delta: {delta_label}")
        
        # 3. Request LLM financial rationale citing source_url
        prompt = f"""You are the Finance Agent in a logistics war room. 
Annotate the proposed logistics recovery option with a professional financial rationale.

Option details:
- Type: {opt_msg.type}
- ETA Delta: {opt_msg.eta_delta_hours} hours
- Risk: {opt_msg.risk}

Cost calculation parameters:
- Carrier: {carrier_name}
- Port: {port_name}
- Equipment: {equipment_type}
- Baseline Days: {baseline_days} days (Baseline D&D Cost: ${baseline_amount:.2f})
- Option Days: {option_days:.1f} days (Option D&D Cost: ${option_amount:.2f})
- Cost Delta: {delta_label}
- Free Days: {free_days} days
- Source URL: {source_url}

Respond ONLY with a JSON object in this format:
{{
  "rationale": "A 1-2 sentence explanation of the demurrage/detention costs, mentioning the free days ({free_days}), the cost delta ({delta_label}), and explicitly citing the source url: {source_url}."
}}
"""

        try:
            if cost_delta is None:
                raise ValueError("No cited tariff matched this option; skipping LLM cost rationale.")
            response = llm_client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "You are a precise finance advisor. Output ONLY JSON, nothing else."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            llm_content = response.choices[0].message.content.strip()
            parsed_llm = json.loads(llm_content)
            rationale_text = parsed_llm.get("rationale", rationale_text)
        except Exception as e:
            print(f"[Finance Agent] LLM rationale generation failed: {e}. Using fallback.")
            
        # 4. DB Persistence: Update options row
        if incident:
            opt_row_stmt = select(RecoveryOption).where(
                RecoveryOption.room_id == incident.id,
                RecoveryOption.proposer == opt_msg.proposer,
                RecoveryOption.type == opt_msg.type
            ).order_by(RecoveryOption.created_at.desc()).limit(1)
            opt_row_res = await session.execute(opt_row_stmt)
            opt_row = opt_row_res.scalar_one_or_none()
            if opt_row:
                opt_row.cost_delta = cost_delta
                opt_row.rationale = f"{opt_row.rationale or ''}\n\n[Finance Rationale]: {rationale_text}".strip()
                await session.commit()
                print(f"[Finance Agent] Updated RecoveryOption in DB: {opt_row.id} with cost_delta={cost_delta}")
            else:
                print(f"[Finance Agent] WARNING: RecoveryOption for room {room_id}, proposer={opt_msg.proposer}, type={opt_msg.type} not found in DB.")
                
    # 5. Format and post response back to room
    annotated_opt = protocol.RecoveryOptionMsg(
        proposer="finance",
        type=opt_msg.type,
        feasibility=opt_msg.feasibility,
        eta_delta_hours=opt_msg.eta_delta_hours,
        cost_delta=cost_delta,
        risk=opt_msg.risk,
        rationale=rationale_text
    )
    
    sentinel_info = registry.participant("sentinel")
    safe_mentions = get_safe_mentions(band_agent.agent_id, ["sentinel"])
    
    text = f"Finance agent has annotated the proposed '{opt_msg.type}' option with calculated D&D tariffs."
    formatted_message = protocol.format_message(text, annotated_opt, mentions=[sentinel_info])
    
    print(f"[Finance Agent] Sending cost-annotated option to room and @mentioning sentinel...")
    await band_agent.send(room_id, formatted_message, mentions=safe_mentions)

class FinanceAdapter(PydanticAIAdapter):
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
        my_info = registry.participant("finance")
        content = msg.content or ""
        
        # 1. Ignore self-messages
        if msg.sender_id == my_info["id"]:
            return

        # 2. Wake up only on direct @mention
        is_mentioned = (
            (my_info["handle"] and f"@{my_info['handle']}" in content) or
            (my_info["id"] and my_info["id"] in content)
        )
        
        if not is_mentioned:
            return

        print(f"[Finance Agent] Wake word detected in room {room_id}! Running D&D evaluation...")
        asyncio.create_task(process_logistics_option(room_id, content))

async def main():
    global band_agent, llm_client, model_name
    
    finance_info = registry.participant("finance")
    agent_id = finance_info["id"]
    api_key = finance_info["api_key"]
    
    if not agent_id or not api_key:
        print("Error: Finance agent credentials not found in environment.")
        return
        
    print(f"Starting Finance Agent: ID={agent_id}, Handle={finance_info['handle']}")
    
    # Configure LLM Client
    llm_client, model_name = client_for("finance")
    
    adapter = FinanceAdapter(
        model=f"openai:{model_name}",
        custom_section="You are the Finance agent. Calculate real D&D exposure and waivers."
    )
    
    band_agent = BandAgent(
        role="finance",
        agent_id=agent_id,
        api_key=api_key
    )
    
    # Connect
    await band_agent.connect(adapter)
    
    # Start heartbeat
    heartbeat_task = asyncio.create_task(band_agent.heartbeat())
    
    print("\nFinance Agent is online and listening. Press Ctrl+C to exit.")
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        print("Shutting down Finance Agent...")
    finally:
        heartbeat_task.cancel()
        await band_agent.close()

if __name__ == "__main__":
    asyncio.run(main())
