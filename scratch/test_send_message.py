import asyncio
import os
import sys
import httpx
from dotenv import load_dotenv

load_dotenv()

async def test_send():
    api_key = os.getenv("BAND_API_KEY_A")
    # Use the last created room ID from task-715 log
    room_id = "16c30726-7f11-4b97-8631-c4e3677b2574"
    
    url = f"https://app.band.ai/api/v1/agent/chats/{room_id}/messages"
    headers = {"X-API-Key": api_key, "Content-Type": "application/json"}
    
    # Test case 1: mentions as null
    payload_null = {
        "message": {
            "content": "Test with null mentions",
            "mentions": None
        }
    }
    
    # Test case 2: mentions as empty string/other shapes if needed
    # (But let's check null first)
    
    async with httpx.AsyncClient() as client:
        print("Testing payload with 'mentions': null...")
        response = await client.post(url, headers=headers, json=payload_null)
        print(f"Status: {response.status_code}")
        print(f"Body: {response.text}")
        
        # Test case 3: If null fails, try mentioning the carrier (which is different ID)
        if response.status_code != 200 and response.status_code != 201:
            print("\nTesting payload mentioning the carrier...")
            carrier_id = "17c95606-9de8-4a50-b2a3-aaddcabaa27d"
            carrier_handle = "bhandari.varun04/carrier-spike"
            payload_carrier = {
                "message": {
                    "content": f"Test mentioning carrier @{carrier_handle}",
                    "mentions": [
                        {
                            "id": carrier_id,
                            "handle": carrier_handle,
                            "name": "Carrier-spike"
                        }
                    ]
                }
            }
            response_carrier = await client.post(url, headers=headers, json=payload_carrier)
            print(f"Status: {response_carrier.status_code}")
            print(f"Body: {response_carrier.text}")

if __name__ == "__main__":
    asyncio.run(test_send())
