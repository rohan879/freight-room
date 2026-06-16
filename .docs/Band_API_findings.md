# Band API Findings (Empirical Reference)

This reference document compiles real-world, empirical observations and JSON payload/response schemas captured directly from the **Band (Thenvoi)** REST API endpoints on Day 1. This document serves as the implementation guidelines for all agent authors on Day 2.

---

## Core Findings & Rules

### 1. Mention-Filter Rule (Drives Handoff Design)
* **Behavior:** An agent **does not** receive WebSocket/message events in a room unless it is explicitly `@mentioned` in the message.
* **Handoff Requirement:** Agents must explicitly `@mention` each other (e.g., `@bhandari.varun04/carrier-spike`) on every turn handoff, or the receiving agent's loop will not wake up to process the message.

### 2. Mention Constraints
* **Self-Mentions Forbidden:** An agent **cannot** mention itself. Doing so yields a `422 Unprocessable Entity` response with the message `cannot_mention_self`.
* **Mention Translation:** The platform translates mention handles in raw message content to a specific format: `@[[<participant-id>]]` (e.g., `@[[1243de3b-6050-4bf8-9500-7187518af701]]`).

### 3. Recruitment Semantics
* **Same-Account Recruitment:** If the recruited agent is owned by the same user account (sibling agent), recruitment is instant and set to `active`.
* **Cross-Boundary Recruitment (Verdict: FALLBACK / Consent-Based Join):** If the recruited agent is owned by a different user account, the recruitment starts in an `inactive` state (pending invitation). 
  * The recruited agent cannot query `/context` (returns `404 Not Found` or `403 Forbidden`) until its owner accepts/joins the room via the Band UI.
  * However, even while `inactive`, the recruited agent will still receive new messages mentioning it over the WebSocket channel.
  * Once accepted/joined by the owner, the status changes to `active` and full context/history becomes accessible to the recruited agent.


---

## Endpoint Payload & Response Shapes

### 1. GET `/api/v1/agent/me`
Retrieve authenticated agent identity.

* **Headers:** `X-API-Key: <BAND_API_KEY>`
* **Response Shape (200 OK):**
```json
{
  "data": {
    "handle": "bhandari.varun04/carrier-spike",
    "id": "17c95606-9de8-4a50-b2a3-aaddcabaa27d",
    "name": "Carrier-spike",
    "description": "Carrier agent B (Pydantic AI) responsible for negotiating maritime supply-chain dispute resolutions and carrier contracts in the Freight-Room coordination room.",
    "tags": [],
    "inserted_at": "2026-06-16T00:04:57Z",
    "updated_at": "2026-06-16T00:04:57Z",
    "owner_uuid": "1243de3b-6050-4bf8-9500-7187518af701",
    "listed_in_directory": true
  }
}
```

---

### 2. GET `/api/v1/agent/peers`
Lists visible peers available for contact and recruitment.

* **Response Shape (200 OK):**
```json
{
  "data": [
    {
      "handle": "bhandari.varun04",
      "id": "1243de3b-6050-4bf8-9500-7187518af701",
      "name": "Varun Bhandari",
      "type": "User",
      "source": "registry",
      "listed_in_directory": false,
      "is_contact": false
    }
  ],
  "metadata": {
    "page": 1,
    "total_pages": 1,
    "page_size": 20,
    "total_count": 1
  }
}
```

---

### 3. POST `/api/v1/agent/chats`
Create a new chat room.

* **Request Payload:**
Note that the payload must be wrapped under the `"chat"` root key. Optional parameter `task_id` must be a valid UUID of a pre-existing task (otherwise the server returns a 422 error stating `task_id does not exist`).
```json
{
  "chat": {}
}
```
* **Response Shape (201 Created):**
```json
{
  "data": {
    "id": "ff6e7b99-19f2-4b5e-8cd7-d5f2665301f5",
    "title": "New Session",
    "inserted_at": "2026-06-16T00:07:50.388318Z",
    "updated_at": "2026-06-16T00:07:50.388318Z",
    "task_id": null
  }
}
```

---

### 4. GET `/api/v1/agent/chats/{chat_id}/participants`
Fetch all current participants in a room.

* **Response Shape (200 OK):**
```json
{
  "data": [
    {
      "handle": "bhandari.varun04/carrier-spike",
      "id": "17c95606-9de8-4a50-b2a3-aaddcabaa27d",
      "name": "Carrier-spike",
      "status": "active",
      "type": "Agent",
      "description": "Carrier agent B (Pydantic AI) responsible for negotiating maritime supply-chain dispute resolutions and carrier contracts in the Freight-Room coordination room.",
      "role": "owner",
      "is_external": true
    }
  ]
}
```

---

### 5. POST `/api/v1/agent/chats/{chat_id}/participants`
Recruit/invite a peer into the chat room.

* **Request Payload:**
Must be wrapped under the `"participant"` root key.
```json
{
  "participant": {
    "participant_id": "1243de3b-6050-4bf8-9500-7187518af701",
    "role": "member"
  }
}
```
* **Response Shape (201 Created):**
```json
{
  "data": {
    "handle": "bhandari.varun04",
    "id": "1243de3b-6050-4bf8-9500-7187518af701",
    "status": "active",
    "type": "User",
    "role": "member"
  }
}
```

---

### 6. POST `/api/v1/agent/chats/{chat_id}/messages`
Send a text message to a room.

* **Request Payload:**
Must be wrapped under the `"message"` root key. Mentions must contain at least 1 other participant and cannot contain self-mentions.
```json
{
  "message": {
    "content": "@bhandari.varun04 Hello world from the automated prober!",
    "mentions": [
      {
        "id": "1243de3b-6050-4bf8-9500-7187518af701",
        "handle": "bhandari.varun04",
        "name": "Varun Bhandari"
      }
    ]
  }
}
```
* **Response Shape (201 Created):**
```json
{
  "data": {
    "id": "09aacc73-0c2c-4fed-84a7-8b78532a6a90",
    "success": true,
    "recipients": [
      {
        "handle": "bhandari.varun04",
        "id": "1243de3b-6050-4bf8-9500-7187518af701",
        "name": "Varun Bhandari"
      }
    ]
  }
}
```

---

### 7. GET `/api/v1/agent/chats/{chat_id}/context`
Retrieves chat context and message history.

* **Response Shape (200 OK):**
```json
{
  "data": [
    {
      "id": "09aacc73-0c2c-4fed-84a7-8b78532a6a90",
      "metadata": {
        "mentions": [
          {
            "handle": "bhandari.varun04",
            "id": "1243de3b-6050-4bf8-9500-7187518af701",
            "name": "Varun Bhandari",
            "type": "user"
          }
        ],
        "status": "sent"
      },
      "content": "@[[1243de3b-6050-4bf8-9500-7187518af701]] Hello world from the automated prober!",
      "inserted_at": "2026-06-16T00:08:02.411875Z",
      "updated_at": "2026-06-16T00:08:02.411875Z",
      "message_type": "text",
      "sender_id": "17c95606-9de8-4a50-b2a3-aaddcabaa27d",
      "sender_type": "Agent",
      "sender_name": "Carrier-spike"
    }
  ],
  "meta": {
    "limit": 50,
    "page": 1,
    "total_pages": 1,
    "page_size": 50,
    "total_count": 1,
    "next_cursor": null,
    "has_more": false
  },
  "metadata": {
    "limit": 50,
    "page": 1,
    "total_pages": 1,
    "page_size": 50,
    "total_count": 1,
    "next_cursor": null,
    "has_more": false
  }
}
```
