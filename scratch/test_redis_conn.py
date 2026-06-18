import os
from dotenv import load_dotenv
import redis.asyncio as redis
import asyncio
import sys

load_dotenv()

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

async def test_conn(url, label):
    print(f"Testing async connection to {label}...")
    try:
        client = redis.from_url(
            url, 
            socket_connect_timeout=5.0, 
            socket_timeout=5.0
        )
        await client.ping()
        print(f"SUCCESS: Connection successful for {label}!")
        await client.aclose()
        return True
    except Exception as e:
        print(f"FAILED: Connection failed for {label}: {e}")
        return False

async def main():
    url_ssl = os.getenv("REDIS_URL")
    await test_conn(url_ssl, "SSL (rediss://)")

if __name__ == "__main__":
    asyncio.run(main())
