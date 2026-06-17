from fastapi import FastAPI, WebSocket, WebSocketDisconnect, BackgroundTasks
from database import engine
from redis_client import get_redis_client
import asyncio
import os
import subprocess


app = FastAPI(title="Freight-Room Backend")

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"WebSocket client connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        print(f"WebSocket client disconnected. Total connections: {len(self.active_connections)}")

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                print(f"Error broadcasting to WebSocket client: {e}")

manager = ConnectionManager()
redis_listener_task = None

async def redis_broadcast_listener():
    print("Started background listener for Redis 'room_events' channel")
    while True:
        redis_client = get_redis_client()
        pubsub = redis_client.pubsub()
        try:
            await pubsub.subscribe("room_events")
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = message["data"]
                    # Forward structured events directly to all connected dashboard WebSockets
                    await manager.broadcast(data)
        except asyncio.CancelledError:
            print("Redis broadcast listener cancelled")
            break
        except Exception as e:
            print(f"Error in Redis broadcast listener: {e}. Retrying in 5 seconds...")
            await asyncio.sleep(5)
        finally:
            try:
                await pubsub.unsubscribe("room_events")
            except Exception:
                pass
            try:
                await redis_client.aclose()
            except Exception:
                pass

@app.on_event("startup")
async def startup():
    global redis_listener_task
    # Verify DB connection
    try:
        from sqlalchemy import text
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        print("Successfully connected to Neon Postgres")
    except Exception as e:
        print(f"Failed to connect to Neon Postgres: {e}")

    redis_listener_task = asyncio.create_task(redis_broadcast_listener())

@app.on_event("shutdown")
async def shutdown():
    global redis_listener_task
    if redis_listener_task:
        redis_listener_task.cancel()
        try:
            await redis_listener_task
        except asyncio.CancelledError:
            pass

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "freight-room-backend"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep the WebSocket connection open and accept messages/pings from client
            # Drop the demo "Client says:" echo and raw-string publishes.
            data = await websocket.receive_text()
            print(f"Received WebSocket message from client: {data}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.post("/demo/replay")
async def trigger_replay(background_tasks: BackgroundTasks, file_path: str = None, speed: int = 20):
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    replay_script = os.path.join(backend_dir, "replay.py")

    if not os.path.exists(replay_script):
        return {"status": "error", "message": f"replay.py not found at {replay_script}"}

    # Replay only re-streams a REAL captured window (no synthetic fallback, C1),
    # so a capture file path is required.
    if not file_path:
        return {"status": "error", "message": "file_path is required (a real data/captures/*.jsonl window)."}
    if not os.path.exists(file_path):
        return {"status": "error", "message": f"Capture file not found: {file_path}"}

    def run_replay():
        cmd = ["uv", "run", "python", replay_script, file_path, "--speed", str(speed)]
        print(f"Running replay command: {' '.join(cmd)}")
        subprocess.run(cmd, capture_output=True, text=True)

    background_tasks.add_task(run_replay)
    return {"status": "triggered", "message": f"Kicked off replay of {file_path} (speed={speed})"}

