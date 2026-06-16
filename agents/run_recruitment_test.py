import os
import sys
import asyncio
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# We must adjust openai env variables if we use AIMLAPI as a routing partner
aiml_key = os.getenv("AIMLAPI_KEY")
if aiml_key and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = aiml_key
    os.environ["OPENAI_BASE_URL"] = "https://api.aimlapi.com/v1"
    print("Configured OpenAI clients to use AIMLAPI endpoint.")

from band_lib import BandAgent  # noqa: E402
from band.adapters import LangGraphAdapter, PydanticAIAdapter  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402

async def run_test():
    agent_id_a = os.getenv("BAND_AGENT_ID_A")
    api_key_a = os.getenv("BAND_API_KEY_A")
    agent_id_b = os.getenv("BAND_AGENT_ID_B") or os.getenv("BAND_AGENT_ID")
    api_key_b = os.getenv("BAND_API_KEY_B") or os.getenv("BAND_API_KEY")

    if not agent_id_a or not api_key_a:
        print("ERROR: BAND_AGENT_ID_A and BAND_API_KEY_A must be set in your .env file.")
        print("Sentinel-spike requires its own remote agent registration.")
        sys.exit(1)
        
    if not agent_id_b or not api_key_b:
        print("ERROR: BAND_AGENT_ID_B and BAND_API_KEY_B (or BAND_AGENT_ID/BAND_API_KEY) must be set in your .env file.")
        sys.exit(1)

    print("\n" + "="*60)
    print("STARTING DAY 1 RUNTIME RECRUITMENT TEST")
    print("="*60)
    print(f"Agent A (Sentinel-spike): ID={agent_id_a}")
    print(f"Agent B (Carrier-spike):  ID={agent_id_b}")
    print("-"*60)

    # 1. Initialize Adapters
    # Agent A (LangGraph)
    llm = ChatOpenAI(
        model="gpt-4o",
        base_url=os.getenv("OPENAI_BASE_URL"),
        api_key=os.getenv("OPENAI_API_KEY")
    )
    adapter_a = LangGraphAdapter(
        llm=llm,
        checkpointer=InMemorySaver(),
        custom_section="You are Sentinel-spike, an always-on monitoring agent."
    )
    
    # Agent B (Pydantic AI)
    adapter_b = PydanticAIAdapter(
        model="openai:gpt-4o-mini",
        custom_section="You are Carrier-spike, a freight agent negotiating tariff dispute resolutions."
    )

    # 2. Instantiate BandAgent Wrappers
    agent_a = BandAgent(role="Sentinel-spike", agent_id=agent_id_a, api_key=api_key_a)
    agent_b = BandAgent(role="Carrier-spike", agent_id=agent_id_b, api_key=api_key_b)

    # Register message callbacks to track reception
    received_messages_a = []
    received_messages_b = []

    async def on_msg_a(event):
        print(f"📥 [Sentinel-spike Received] {event}")
        received_messages_a.append(event)

    async def on_msg_b(event):
        print(f"📥 [Carrier-spike Received] {event}")
        received_messages_b.append(event)

    agent_a.on_message(on_msg_a)
    agent_b.on_message(on_msg_b)

    try:
        # 3. Connect both agents
        await agent_a.connect(adapter_a)
        await agent_b.connect(adapter_b)
        
        # Start heartbeats in background
        hb_a = asyncio.create_task(agent_a.heartbeat())
        hb_b = asyncio.create_task(agent_b.heartbeat())

        # 4. Agent A creating a room
        print("\n[Step 1] Agent A creating chat room...")
        room_id = await agent_a.create_room("Sentinel Disruption Room", "Vessel ANNA MAERSK is delayed.")
        print(f"Room Created! ID: {room_id}")

        # 5. Peer discovery check
        print("\n[Step 2] Agent A discovering peers...")
        peers = await agent_a.discover_peers()
        print(f"Peers available: {peers}")
        
        # Verify Agent B is listed or discoverable
        peer_ids = [p.get("id") for p in peers.get("data", [])]
        print(f"Discoverable Peer IDs: {peer_ids}")

        # 6. Runtime recruitment of B by A
        print(f"\n[Step 3] Agent A recruiting Agent B ({agent_id_b}) into room...")
        recruitment_res = await agent_a.recruit(room_id, agent_id_b)
        print(f"Recruitment response: {recruitment_res}")

        # Wait a bit for the platform to process recruitment
        await asyncio.sleep(2)

        # 7. Agent A sends message mentioning Agent B
        # Let's get Agent B's handle from me endpoint
        me_b = await agent_b._http_client.get("api/v1/agent/me")
        me_b.raise_for_status()
        handle_b = me_b.json()["data"]["handle"]
        
        print(f"\n[Step 4] Agent A sending message to room mentioning @{handle_b}...")
        msg_text = f"@{handle_b} Sentinel-spike has detected anchorage congestion. Please report your capacity."
        
        # Formulate mentions payload
        mentions = [
            {
                "id": agent_id_b,
                "handle": handle_b,
                "name": "Carrier-spike"
            }
        ]
        
        send_res = await agent_a.send(room_id, msg_text, mentions=mentions)
        print(f"Message sent: {send_res}")

        # Wait for delivery
        print("Waiting for Carrier-spike to receive message...")
        await asyncio.sleep(5)

        # 8. Agent B pulls context
        print("\n[Step 5] Agent B pulling chat context/history...")
        context = await agent_b.get_context(room_id)
        print(f"Carrier-spike context: {context}")

        # 9. Agent B replies mentioning Agent A
        me_a = await agent_a._http_client.get("api/v1/agent/me")
        me_a.raise_for_status()
        handle_a = me_a.json()["data"]["handle"]
        
        print(f"\n[Step 6] Agent B sending reply mentioning @{handle_a}...")
        reply_text = f"@{handle_a} Understood. Carrier-spike is online and ready to negotiate."
        mentions_reply = [
            {
                "id": agent_id_a,
                "handle": handle_a,
                "name": "Sentinel-spike"
            }
        ]
        
        reply_res = await agent_b.send(room_id, reply_text, mentions=mentions_reply)
        print(f"Reply sent: {reply_res}")

        # Wait for delivery
        print("Waiting for Sentinel-spike to receive reply...")
        await asyncio.sleep(5)

        # Clean up tasks
        hb_a.cancel()
        hb_b.cancel()

        print("\n" + "="*60)
        print("TEST COMPLETED SUCCESSFULLY!")
        print("="*60)
        print(f"Total messages received by A: {len(received_messages_a)}")
        print(f"Total messages received by B: {len(received_messages_b)}")
        print("="*60)

    except Exception as e:
        print(f"\n❌ Test Failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await agent_a.close()
        await agent_b.close()

if __name__ == "__main__":
    asyncio.run(run_test())
