import asyncio
import sys
import os
import json
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))
load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../.env")))

from redis_client import get_redis_client

async def main():
    client = get_redis_client()
    pubsub = client.pubsub()
    await pubsub.subscribe("test_channel")
    print("Subscribed successfully!")
    
    # Publish in background
    async def publisher():
        await asyncio.sleep(1)
        await client.publish("test_channel", "hello world")
        print("Published successfully!")
        
    asyncio.create_task(publisher())
    
    # Try receiving
    try:
        for _ in range(5):
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if msg:
                print(f"Received: {msg}")
                break
    finally:
        await pubsub.unsubscribe("test_channel")
        await client.aclose()

if __name__ == "__main__":
    asyncio.run(main())
