from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from .config import settings
from .database import engine
from .redis_client import get_redis_client
import asyncio

app = FastAPI(title="FreightRoom Backend")

@app.on_event("startup")
async def startup():
    # Verify DB connection
    try:
        from sqlalchemy import text
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        print("Successfully connected to Neon Postgres")
    except Exception as e:
        print(f"Failed to connect to Neon Postgres: {e}")

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "freightroom-backend"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    redis = get_redis_client()
    pubsub = redis.pubsub()
    await pubsub.subscribe("room_events")
    
    try:
        # Task to listen for Redis messages and push to WS
        async def redis_listener():
            async for message in pubsub.listen():
                if message["type"] == "message":
                    await websocket.send_text(message["data"])
        
        listener_task = asyncio.create_task(redis_listener())
        
        while True:
            # Keep connection alive and allow client to send pings/msgs
            data = await websocket.receive_text()
            # Example: publish client message back to the room
            await redis.publish("room_events", f"Client says: {data}")
            
    except WebSocketDisconnect:
        listener_task.cancel()
        await pubsub.unsubscribe("room_events")
        print("WebSocket client disconnected")
