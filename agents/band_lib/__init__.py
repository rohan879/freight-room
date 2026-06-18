import os
import httpx
import asyncio
from band import Agent
from .model_router import client_for, ROLE_MODELS

__all__ = ["BandAgent", "InterceptingAdapter", "client_for", "ROLE_MODELS"]

class InterceptingAdapter:
    def __init__(self, target, callback):
        self.target = target
        self.callback = callback

    def __getattr__(self, name):
        return getattr(self.target, name)

    async def on_started(self, name, description):
        if hasattr(self.target, "on_started"):
            await self.target.on_started(name, description)

    async def on_cleanup(self):
        if hasattr(self.target, "on_cleanup"):
            await self.target.on_cleanup()

    async def on_event(self, event):
        try:
            if asyncio.iscoroutinefunction(self.callback):
                await self.callback(event)
            else:
                self.callback(event)
        except Exception as e:
            print(f"Error in intercepted on_event callback: {e}")
            
        return await self.target.on_event(event)

class BandAgent:
    def __init__(self, role, agent_id, api_key, model_client=None, ws_url=None, rest_url=None):
        self.role = role
        self.agent_id = agent_id
        self.api_key = api_key
        self.model_client = model_client
        self.ws_url = ws_url or os.getenv("THENVOI_WS_URL", "wss://app.band.ai/api/v1/socket/websocket")
        self.rest_url = rest_url or os.getenv("THENVOI_REST_URL", "https://app.band.ai/")
        
        # Normalize REST URL
        if not self.rest_url.endswith("/"):
            self.rest_url += "/"
            
        self.agent = None
        self.handlers = []
        self._http_client = httpx.AsyncClient(
            base_url=self.rest_url,
            headers={"X-API-Key": self.api_key},
            timeout=30.0
        )

    async def connect(self, adapter):
        print(f"Connecting {self.role} ({self.agent_id}) to Band...")
        
        async def combined_callback(event):
            for handler in self.handlers:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event)
                    else:
                        handler(event)
                except Exception as e:
                    print(f"[{self.role}] Error in message handler: {e}")
                    
        wrapped_adapter = InterceptingAdapter(adapter, combined_callback)
        
        self.agent = Agent.create(
            adapter=wrapped_adapter,
            agent_id=self.agent_id,
            api_key=self.api_key,
            ws_url=self.ws_url,
            rest_url=self.rest_url
        )
        
        await self.agent.start()
        print(f"[{self.role}] Connected successfully.")

    def on_message(self, handler):
        self.handlers.append(handler)

    async def create_room(self, title=None, seed_context=None) -> str:
        url = "api/v1/agent/chats"
        chat_payload = {}
        if title:
            chat_payload["title"] = title
        payload = {
            "chat": chat_payload
        }
        response = await self._http_client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        print(f"Created chat room: {data}")
        return data["data"].get("id")

    async def recruit(self, room_id, peer_id):
        url = f"api/v1/agent/chats/{room_id}/participants"
        payload = {
            "participant": {
                "participant_id": peer_id,
                "role": "member"
            }
        }
        response = await self._http_client.post(url, json=payload)
        response.raise_for_status()
        return response.json()

    async def discover_peers(self) -> list:
        url = "api/v1/agent/peers"
        response = await self._http_client.get(url)
        response.raise_for_status()
        return response.json()

    async def send(self, room_id, text, mentions=()):
        url = f"api/v1/agent/chats/{room_id}/messages"
        
        # If mentions is empty, we must populate it to satisfy the API constraint (minItems: 1)
        if not mentions:
            try:
                import registry
                peer_role = None
                for r in ["sentinel", "logistics", "carrier", "finance"]:
                    if r != self.role:
                        p_info = registry.participant(r)
                        if p_info.get("id") and p_info["id"] != self.agent_id:
                            peer_role = r
                            break
                if peer_role:
                    p_info = registry.participant(peer_role)
                    mentions = [{
                        "id": p_info["id"],
                        "handle": p_info["handle"],
                        "name": p_info["name"]
                    }]
                else:
                    # Generic fallback if no non-self peer is found
                    mentions = [{
                        "id": "dummy-id",
                        "handle": "dummy-handle",
                        "name": "Dummy Agent"
                    }]
            except Exception:
                mentions = [{
                    "id": "dummy-id",
                    "handle": "dummy-handle",
                    "name": "Dummy Agent"
                }]
                
        payload = {
            "message": {
                "content": text,
                "mentions": list(mentions)
            }
        }
        response = await self._http_client.post(url, json=payload)
        if response.status_code >= 400:
            print(f"[{self.role}] Error sending message (HTTP {response.status_code}): {response.text}")
        response.raise_for_status()
        return response.json()

    async def emit_event(self, room_id, kind, payload):
        url = f"api/v1/agent/chats/{room_id}/events"
        data = {
            "event": {
                "content": kind,
                "message_type": kind,
                "metadata": payload
            }
        }
        response = await self._http_client.post(url, json=data)
        response.raise_for_status()
        return response.json()

    async def get_context(self, room_id) -> list:
        url = f"api/v1/agent/chats/{room_id}/context"
        response = await self._http_client.get(url)
        response.raise_for_status()
        return response.json()

    async def heartbeat(self):
        while True:
            try:
                response = await self._http_client.get("api/v1/agent/me")
                if response.status_code == 200:
                    print(f"[{self.role}] Heartbeat OK")
                else:
                    print(f"[{self.role}] Heartbeat status: {response.status_code}")
            except Exception as e:
                print(f"[{self.role}] Heartbeat failure: {e}")
            await asyncio.sleep(30)

    async def close(self):
        await self._http_client.aclose()
