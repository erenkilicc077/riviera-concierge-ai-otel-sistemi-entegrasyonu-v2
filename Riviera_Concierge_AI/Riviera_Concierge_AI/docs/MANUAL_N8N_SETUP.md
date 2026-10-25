# Manual n8n setup

Use this if your n8n version changes import labels. The JSON import is the primary setup path. Add every HTTP Request from the AI Agent Tool connector so it is registered as a tool. Keep the hostname fixed as shown.

## Main nodes

1. Chat Trigger, named exactly `When chat message received`, connected to AI Agent. Keep the chat private.
2. AI Agent: Source for Prompt = Connected Chat Trigger Node. System Message = contents of `docs/SYSTEM_PROMPT.txt`. Set Max Iterations to 8.
3. NVIDIA Nemotron Chat Model on the Chat Model connector. Select your saved credential and your working Nemotron model. The template uses `nvidia/nemotron-3.5-lightning-30b-a3b`. Cloud credential Base URL: `https://integrate.api.nvidia.com/v1`.
4. Simple Memory on the Memory connector. Use a custom/Define below session key:

```javascript
{{ $('When chat message received').first().json.sessionId }}
```

Context Window Length: 10. Add Calculator on the Tool connector if you want the arithmetic helper.

## HTTP tools

For each tool: add HTTP Request through Tool +. Set the name and Description below. Response Format: JSON. Under response options, enable Never Error so business validation errors are returned to the agent as JSON. Timeout: 10000 ms. Authentication: None for the trusted local API.

For POST: Send Body = on, Body Content Type = JSON, Specify Body = Using JSON. Set the entire JSON body field to Expression and paste the expression shown (without the export-only leading equals sign). Do not paste it into a normal Code node.

### Hotel_Info

**Description**

Get synthetic hotel facts, room types, request rules and today's Istanbul date. Null means unknown.

**Method:** GET

**URL**

```text
http://riviera-api:8000/hotel
```

### Check_Availability

**Description**

Get actual demo availability and server-priced 20-minute quotes. First collect complete dates including year and 1-4 guests. Single room only. This does not hold a room.

**Method:** POST

**URL**

```text
http://riviera-api:8000/availability
```

**JSON body — Expression mode**

```javascript
{{ JSON.stringify({ "session_id": $('When chat message received').first().json.sessionId, "check_in": $fromAI("check_in", "Guest-confirmed arrival date YYYY-MM-DD including year. Ask if missing or ambiguous.", "string"), "check_out": $fromAI("check_out", "Guest-confirmed departure date YYYY-MM-DD including year.", "string"), "guests": $fromAI("guests", "Total people in one room, integer 1-4. Ask if missing.", "number") }) }}
```

### Create_Demo_Request

**Description**

Save a non-binding demo inquiry ONLY after the guest explicitly confirms the summarized quote and gives a demo alias. Use a returned quote_id. No inventory, payment or real hotel reservation. Retries for the same quote and alias are idempotent.

**Method:** POST

**URL**

```text
http://riviera-api:8000/requests
```

**JSON body — Expression mode**

```javascript
{{ JSON.stringify({ "session_id": $('When chat message received').first().json.sessionId, "quote_id": $fromAI("quote_id", "Exact Q- identifier from the selected availability quote; never invent.", "string"), "guest_alias": $fromAI("guest_alias", "Guest-supplied demo nickname, 1-60 characters, no real contact data.", "string"), "confirmed": $fromAI("confirmed", "true only after explicit guest approval of the specific summary and non-binding demo save; otherwise do not call this tool.", "boolean") }) }}
```

### Get_Demo_Request

**Description**

Read a previously returned RIV- request ID for the current chat. Do not invent IDs or claim a real booking.

**Method:** GET

**URL**

```text
{{ 'http://riviera-api:8000/requests/' + encodeURIComponent($fromAI("request_id", "Exact RIV- identifier returned by the creation tool.", "string")) }}
```

Send Query Parameters = on. Add `session_id` with the following expression:

```javascript
{{ $('When chat message received').first().json.sessionId }}
```

## Verify the calls

Use Open Chat to run the acceptance scenario. `Check_Availability` should receive YYYY-MM-DD strings and a numeric guest count. `Create_Demo_Request` should receive a boolean confirmed flag, not the string "true". Session IDs come from Chat Trigger automatically. Inspect output JSON for successful tool results and business error codes.

The confirmation flag is supplied by the agent, not a trusted identity/approval system. This is a local non-binding demo.
