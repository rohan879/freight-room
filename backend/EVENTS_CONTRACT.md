# Contract B: room_events Channel Payload Specifications

This contract defines the structured schemas for the `room_events` Redis channel payload. All agents and backend services must publish events matching these structures to ensure the live dashboard parses them correctly.

The overall wrapper is `RoomEventSchema`:
```json
{
  "kind": "room_created | agent_recruited | message | option_added | phase_change | decision",
  "room_id": "string (the band room ID or active incident ID)",
  "ts": "string (ISO-8601 UTC timestamp, e.g. '2026-06-17T22:20:00Z')",
  "payload": {}
}
```

---

## Payload Structures per Kind

### 1. `room_created`
Fired when a new war room / incident response room is instantiated.
*   **Payload keys:**
    ```json
    {
      "incident_id": 1,
      "vessel": "COSCO SHIPPING TAURUS",
      "port": "Port of Baltimore",
      "detected_at": "2026-06-17T22:20:00Z"
    }
    ```

### 2. `agent_recruited`
Fired when a new participant agent joins the war room.
*   **Payload keys:**
    ```json
    {
      "agent_id": "sentinel-01",
      "role": "sentinel | carrier | logistics | finance",
      "framework": "langchain | pydantic-ai | autogen | crewai",
      "status": "active | pending"
    }
    ```

### 3. `message`
Fired when any agent posts a chat message or update in the band room.
*   **Payload keys:**
    ```json
    {
      "sender": "sentinel-01 | carrier-agent | logistics-agent | finance-agent",
      "text": "The message text or update details."
    }
    ```

### 4. `option_added`
Fired when a new recovery option is proposed in the room.
*   **Payload keys:**
    ```json
    {
      "option_id": 12,
      "proposer": "carrier-agent",
      "type": "reroute | alternate_port | speed_up | wait",
      "feasibility": "high | medium | low",
      "eta_delta_hours": 24.5,
      "cost_delta": 15000.00,
      "rationale": "Description of why this option is proposed."
    }
    ```

### 5. `phase_change`
Fired when the negotiation process switches phases.
*   **Payload keys:**
    ```json
    {
      "old_phase": "detected | discovery | negotiation | agreement | completed",
      "new_phase": "discovery | negotiation | agreement | completed"
    }
    ```

### 6. `decision`
Fired when a decision has been recorded (approved or rejected).
*   **Payload keys:**
    ```json
    {
      "action": "approve | reject",
      "actor": "human-operator",
      "reason": "Reasons explaining the decision.",
      "option_id": 12
    }
    ```
