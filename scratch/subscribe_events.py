import asyncio
import json
import os
import sys
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))
load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../.env")))

from redis_client import get_redis_client

async def main():
    redis_client = get_redis_client()
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("room_events")
    print("Listening for room_events on Redis...")
    
    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message:
                data = json.loads(message["data"])
                print(f"📥 [room_events] Received event: {data}")
            await asyncio.sleep(0.1)
    except Exception as e:
        print(f"Error in subscriber: {e}")
    finally:
        await redis_client.aclose()

if __name__ == "__main__":
    asyncio.run(main())
