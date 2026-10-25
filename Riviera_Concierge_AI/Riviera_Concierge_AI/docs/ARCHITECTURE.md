# Architecture and business rules

The language model interprets messages and selects tools. Hotel facts, availability, quote prices and inquiry IDs are produced by the Python service. A language-model response is not evidence that a write happened; the creation tool must return a stored record.

```mermaid
flowchart TD
    Chat["n8n Chat Trigger"] --> Agent["Riviera agent"]
    Model["NVIDIA Nemotron API"] -. "language model" .-> Agent
    Memory["Conversation memory"] -. "session context" .-> Agent
    Agent --> Tools["HTTP tools"]
    Tools --> API["Python business API"]
    API --> DB["SQLite quotes and inquiries"]
    API --> Facts["Synthetic hotel data"]
    Staff["Local reception dashboard"] --> Review["Capability-protected review API"]
    Review --> DB
```

## Inference and persistence

In the default setup, n8n and the Python service run in Docker on the developer's computer. The NVIDIA model is called over the internet; no DGX Spark is required or used by this release. SQLite is on the `riviera_data` Compose volume. The startup script adds the existing n8n container to a named bridge network; the HTTP tools address `http://riviera-api:8000`.

The host browser uses `http://localhost:8088`. `localhost` inside the n8n container would refer to n8n itself, which is why the template uses the service name.

## Tool contracts

| Operation | Endpoint | Deterministic behavior |
|---|---|---|
| Hotel information | `GET /hotel` | Fixed source facts, unknown markers and Istanbul date |
| Availability and quote | `POST /availability` | Validates dates and party size; computes nightly occupancy and totals; creates expiring quote IDs |
| Save demo inquiry | `POST /requests` | Validates a conversation-owned quote, confirmation flag and alias; persists a snapshot |
| Read demo inquiry | `GET /requests/{id}?session_id=...` | Returns a stored inquiry for the supplied conversation scope |

Other public demo endpoints are `GET /health` and `GET /demo-examples`. A separate authenticated staff API lists/reviews requests; see [RECEPTION.md](RECEPTION.md). There are no cancellation, stay modification, payment, message-sending or real hotel reservation endpoints.

## Availability

All stays use half-open date ranges: arrival is included, departure is excluded. Stock is checked **per night**. The minimum stock across the requested stay determines whether the room type is offered. Two occupied records on different nights are not incorrectly added as simultaneous occupancy.

The database is seeded once, relative to its initial Istanbul calendar date. Suite is fully occupied from seed date +7 to +10; Family is fully occupied from +15 to +18; Standard has three of five rooms occupied from +7 to +9. Seeding is not repeated on restart. Pending inquiries do not reduce stock.

## Pricing and write semantics

The source stores integer kuruş values. Quotes multiply nightly price by the integer number of nights. API responses include decimal TRY strings for display; the model cannot pass its own total into the creation endpoint.

A quote is valid for 20 minutes. It belongs to the Chat Trigger session and contains an immutable stay/price snapshot. A request starts at `pending_review_demo` and can receive an authenticated staff decision, `approved_demo` or `rejected_demo`. No state holds inventory. An expired, unowned or unavailable quote cannot create a new request.

Creation is serialized with `BEGIN IMMEDIATE`. A database uniqueness constraint on `(session_id, quote_id)` ensures that concurrent retries with the same alias return one request ID. A different alias against an already-used quote returns a conflict. This is idempotency for the same quote, not global deduplication of every semantically similar inquiry.

## Trust boundaries

- Session IDs come from the Chat Trigger expression, not from `$fromAI()`.
- JSON request bodies are created with `JSON.stringify`, so strings are escaped as data.
- The API uses bound SQL parameters and validates business inputs.
- The agent's approval prompt and the model-supplied boolean are not a production human-authorization mechanism.
- Staff review uses a separate capability absent from the agent's tools. Decision actor is server-selected; version, quote validity and history are enforced together in a transaction.
- The local receptionist capability represents a shared role, not an individually authenticated employee. Its key is stored on the volume and is never included in the workflow.
- Session scoping is not user authentication. The local API has no production identity system.
- API request logging omits query strings and request bodies.
- Use synthetic data when recording or publishing the demo.

## Deliberate scope

This project demonstrates tool calling, API integration and deterministic business logic. It does not train an LLM, implement RAG, connect to a property-management system, reserve real inventory or establish production reliability. These boundaries make the implementation explainable and its behavior testable.
