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
    try:
        while True:
            # Stub: in the future, this will stream from Redis pub/sub
            data = await websocket.receive_text()
            await websocket.send_text(f"Message received: {data}")
    except WebSocketDisconnect:
        print("WebSocket client disconnected")
