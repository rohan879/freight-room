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
    print("Configured Pydantic AI to use AIMLAPI endpoint as OpenAI fallback.")
elif not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = "mock-key-for-startup"
    print("No API key found. Configured dummy OPENAI_API_KEY for startup.")

from band_lib import BandAgent
from band.adapters import PydanticAIAdapter

async def main():
    agent_id = os.getenv("BAND_AGENT_ID_B")
    api_key = os.getenv("BAND_API_KEY_B")
    
    if not agent_id or not api_key:
        print("WARNING: BAND_AGENT_ID_B or BAND_API_KEY_B not found in environment.")
        print("Please configure them in your .env file or export them before running.")
        # Try fallbacks from standard environment variables
        agent_id = os.getenv("BAND_AGENT_ID")
        api_key = os.getenv("BAND_API_KEY")
        if not agent_id or not api_key:
            return

    # Use gpt-4o-mini as the default model
    model_name = "openai:gpt-4o-mini"
    print(f"Initializing Carrier-spike agent with model {model_name}...")
    
    adapter = PydanticAIAdapter(
        model=model_name,
        custom_section="You are Carrier-spike, a freight agent participating in a supply chain coordination war room."
    )
    
    band_agent = BandAgent(
        role="Carrier-spike",
        agent_id=agent_id,
        api_key=api_key
    )
    
    # Custom message handler to log messages received
    async def log_handler(message):
        print(f"** [Carrier-spike Handler] Received message callback: {message}")

    band_agent.on_message(log_handler)
    
    # Connect and run
    await band_agent.connect(adapter)
    
    # Start the heartbeat task in the background
    heartbeat_task = asyncio.create_task(band_agent.heartbeat())
    
    print("Carrier-spike agent is online and listening. Press Ctrl+C to exit.")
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
