import sys
import os
import asyncio

# Simulate running from agents directory by adding workspace root and backend to path
workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
backend_dir = os.path.join(workspace_root, "backend")
if backend_dir not in sys.path:
    sys.path.append(backend_dir)
if workspace_root not in sys.path:
    sys.path.append(workspace_root)

# Try importing
try:
    from backend.events import publish_room_event
    print("✅ Successfully imported publish_room_event from backend.events")
except ImportError as e:
    print(f"❌ Failed import: {e}")
    sys.exit(1)

async def test_publish():
    try:
        await publish_room_event(
            kind="room_created",
            room_id="test_room_123",
            ts="2026-06-16T19:00:00Z",
            payload={"test": "data"}
        )
        print("✅ Successfully published test room event to Redis!")
    except Exception as e:
        print(f"❌ Failed to publish: {e}")

if __name__ == "__main__":
    asyncio.run(test_publish())
