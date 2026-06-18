import os
import sys
import json
import asyncio
from dotenv import load_dotenv

# Ensure backend and agents directories are in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../backend")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load environment variables
load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.env")))

# Configure Pydantic AI fallback
aiml_key = os.getenv("AIMLAPI_KEY")
if aiml_key and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = aiml_key
    os.environ["OPENAI_BASE_URL"] = "https://api.aimlapi.com/v1"
    print("[Customer-Impact] Configured Pydantic AI fallback.")

from database import SessionLocal
from models import Incident, RecoveryOption, DisruptionEvent, AffectedParty
from sqlalchemy import select

from band_lib import BandAgent, client_for
from band.adapters import PydanticAIAdapter
from typing import List

import registry
import protocol

# Global instances
band_agent = None
llm_client = None
model_name = None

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

async def process_customer_impact(room_id: str):
    print(f"[Customer-Impact Agent] Assessing customer impact in room {room_id}...")
    
    # 1. Resolve room context (affected parties / importers)
    affected_importers_text = ""
    async with SessionLocal() as session:
        stmt = select(Incident).where(Incident.band_room_id == room_id)
        res = await session.execute(stmt)
        incident = res.scalar_one_or_none()
        if incident:
            event_stmt = select(DisruptionEvent).where(DisruptionEvent.id == incident.event_id)
            event_res = await session.execute(event_stmt)
            event = event_res.scalar_one_or_none()
            if event:
                party_stmt = select(AffectedParty).where(AffectedParty.event_id == event.id)
                party_res = await session.execute(party_stmt)
                parties = party_res.scalars().all()
                if parties:
                    affected_importers_text = "\n".join([
                        f"- Importer: {p.importer_name}, Cargo: {p.cargo_desc or 'General Cargo'}"
                        for p in parties
                    ])

    # 2. Prepare LLM prompt
    prompt = f"""You are the Customer-Impact Agent in a supply chain war room.
Analyze these affected importers/cargo and assess the downstream order and SLA (Service Level Agreement) impact.
Draft a professional, concise stakeholder communication update to inform them of the disruption.

Affected Cargo List:
{affected_importers_text or '- No importer records found.'}

Determine:
- Downstream SLA/order risks and penalties.
- A stakeholder comms note draft summarizing the delay and cargo impact, explicitly addressing the importers listed above (e.g. Costco, Target, or whoever is in the cargo list).

Respond ONLY with a valid JSON block inside a Markdown code block like this:
```json
{{
  "proposer": "customer_impact",
  "type": "sla_assessment",
  "feasibility": "High",
  "eta_delta_hours": 0.0,
  "cost_delta": null,
  "risk": "<summary of SLA/order risks and penalties>",
  "rationale": "<draft of the stakeholder communication update>"
}}
```
"""

    try:
        response = llm_client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "You are a customer relationship and logistics expert. Output ONLY JSON, nothing else."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"}
        )
        llm_content = response.choices[0].message.content.strip()
        opt = protocol.parse_option(llm_content)
        if opt:
            # 3. Persist option to DB
            async with SessionLocal() as session:
                stmt = select(Incident).where(Incident.band_room_id == room_id)
                res = await session.execute(stmt)
                incident = res.scalar_one_or_none()
                if incident:
                    option_row = RecoveryOption(
                        room_id=incident.id,
                        proposer="customer_impact",
                        type=opt.type,
                        feasibility=opt.feasibility,
                        eta_delta_hours=opt.eta_delta_hours,
                        cost_delta=None,
                        risk=opt.risk,
                        rationale=opt.rationale
                    )
                    session.add(option_row)
                    await session.commit()
                    print(f"[Customer-Impact] Persisted customer impact assessment to DB.")

            # 4. Format and post response back to room, @mentioning sentinel
            sentinel_info = registry.participant("sentinel")
            safe_mentions = get_safe_mentions(band_agent.agent_id, ["sentinel"])
            
            text = "Customer-Impact agent has assessed SLA exposure and drafted stakeholder communications."
            formatted_message = protocol.format_message(text, opt, mentions=[sentinel_info])
            
            await band_agent.send(room_id, formatted_message, mentions=safe_mentions)
    except Exception as e:
        print(f"[Customer-Impact Agent] Failed to process customer impact: {e}")

class CustomerImpactAdapter(PydanticAIAdapter):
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
        my_info = registry.participant("customer_impact")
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

        print(f"[Customer-Impact Agent] Wake word detected in room {room_id}! Generating SLA/comms assessment...")
        asyncio.create_task(process_customer_impact(room_id))

async def main():
    global band_agent, llm_client, model_name
    
    cust_info = registry.participant("customer_impact")
    agent_id = cust_info["id"]
    api_key = cust_info["api_key"]
    
    if not agent_id or not api_key:
        print("Error: Customer-Impact agent credentials not found in environment.")
        return
        
    print(f"Starting Customer-Impact Agent: ID={agent_id}, Handle={cust_info['handle']}")
    
    # Configure LLM Client
    llm_client, model_name = client_for("customer_impact")
    
    adapter = CustomerImpactAdapter(
        model=f"openai:{model_name}",
        custom_section="You are the Customer-Impact agent. Assess SLA and order impacts and draft stakeholder communications."
    )
    
    band_agent = BandAgent(
        role="customer_impact",
        agent_id=agent_id,
        api_key=api_key
    )
    
    # Connect
    await band_agent.connect(adapter)
    
    # Start heartbeat
    heartbeat_task = asyncio.create_task(band_agent.heartbeat())
    
    print("\nCustomer-Impact Agent is online and listening. Press Ctrl+C to exit.")
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        print("Shutting down Customer-Impact Agent...")
    finally:
        heartbeat_task.cancel()
        await band_agent.close()

if __name__ == "__main__":
    asyncio.run(main())
