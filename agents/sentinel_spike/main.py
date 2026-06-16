import os
import asyncio
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# We must adjust openai env variables if we use AIMLAPI as a routing partner
aiml_key = os.getenv("AIMLAPI_KEY")
if aiml_key and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = aiml_key
    os.environ["OPENAI_BASE_URL"] = "https://api.aimlapi.com/v1"
    print("Configured LangChain to use AIMLAPI endpoint as OpenAI fallback.")

from band_lib import BandAgent  # noqa: E402
from band.adapters import LangGraphAdapter  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402

async def main():
    agent_id = os.getenv("BAND_AGENT_ID_A")
    api_key = os.getenv("BAND_API_KEY_A")
    
    if not agent_id or not api_key:
        print("WARNING: BAND_AGENT_ID_A or BAND_API_KEY_A not found in environment.")
        # Try fallbacks from standard environment variables
        agent_id = os.getenv("BAND_AGENT_ID")
        api_key = os.getenv("BAND_API_KEY")
        if not agent_id or not api_key:
            print("Error: No Band Agent ID or API Key configured.")
            return

    # Use gpt-4o as the default model via AIMLAPI
    model_name = "gpt-4o"
    print(f"Initializing Sentinel-spike agent with model {model_name}...")
    
    # Partner hook: point ChatOpenAI at AI/ML API
    api_key_to_use = os.getenv("OPENAI_API_KEY")
    base_url_to_use = os.getenv("OPENAI_BASE_URL")
    
    llm = ChatOpenAI(
        model=model_name,
        base_url=base_url_to_use,
        api_key=api_key_to_use
    )
    
    adapter = LangGraphAdapter(
        llm=llm,
        checkpointer=InMemorySaver(),
        custom_section="You are Sentinel-spike, always-on monitoring agent that detects maritime disruptions."
    )
    
    band_agent = BandAgent(
        role="Sentinel-spike",
        agent_id=agent_id,
        api_key=api_key
    )
    
    # Custom message handler to log messages received
    async def log_handler(event):
        print(f"** [Sentinel-spike Handler] Received event callback: {event}")

    band_agent.on_message(log_handler)
    
    # Connect and run
    await band_agent.connect(adapter)
    
    # Start the heartbeat task in the background
    heartbeat_task = asyncio.create_task(band_agent.heartbeat())
    
    print("Sentinel-spike agent is online and listening. Press Ctrl+C to exit.")
    try:
        # Keep running
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        print("Shutting down...")
    finally:
        heartbeat_task.cancel()
        await band_agent.close()

if __name__ == "__main__":
    asyncio.run(main())
