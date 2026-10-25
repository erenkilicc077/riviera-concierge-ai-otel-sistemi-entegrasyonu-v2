# Local API contract

API responses are JSON; `/reception` also serves the HTML staff dashboard. Hotel facts and prices are synthetic. Guest routes have chat scoping rather than authenticated user accounts. Staff routes require an independent local capability; there is no production identity system.

| Method and path | Inputs | Success |
|---|---|---|
| GET /health | None | ok, version, demo |
| GET /hotel | None | Hotel facts, room types, today_istanbul and policies |
| GET /demo-examples | None | Future example dates and original seeded occupancy dates |
| POST /availability | session_id, check_in, check_out, guests | List of server-priced quotes with exact quote_id and expires_at |
| POST /requests | session_id, quote_id, guest_alias, confirmed | 201 for new inquiry, 200 for idempotent replay |
| GET /requests/{id} | session_id query parameter | Saved inquiry scoped to that chat |

## Availability request shape

The dates below are illustrative; replace with future dates from /demo-examples.

```json
{"session_id":"demo-chat-1","check_in":"2027-01-22","check_out":"2027-01-25","guests":2}
```

The API validates the calendar, departure order, 1-30 nights, 1-4 guests, a future horizon of 365 days and the session ID. A quote includes room type, date range, nights, party size, integer minor-unit prices, display TRY strings and its expiry. Only matching rooms appear.

## Inquiry creation

```json
{"session_id":"demo-chat-1","quote_id":"Q-<exact-returned-id>","guest_alias":"DemoGuest","confirmed":true}
```

Use the exact returned quote ID. Do not send a model-calculated price or new stay dates. The server uses the quote snapshot. Use a nickname rather than real contact data.

An inquiry starts at `pending_review_demo`, version 1 and `inventory_reserved: false`. Staff review can produce `approved_demo` or `rejected_demo`, version 2. A replay of an existing creation returns its actual current status. None of these states holds inventory or creates a real booking. The guest confirmation boolean remains model-supplied.

Staff listing, details, decision body, access lifecycle and idempotency are documented in [RECEPTION.md](RECEPTION.md). Guest status responses include the actual status/version/review timestamp but omit private staff notes and history.

## Error envelope

```json
{"demo":true,"error":{"code":"invalid_stay","message":"check_out must be 1 to 30 nights after check_in."}}
```

| HTTP status | Examples |
|---|---|
| 400 | Malformed JSON, invalid Content-Length/transfer format |
| 401 | Missing or invalid local receptionist capability |
| 403 | Untrusted Host, cross-origin staff access |
| 404 | Unknown route, quote or inquiry not available for that chat |
| 409 | Expired quote, missing confirmation, conflicting request alias, changed occupancy |
| 413 | Empty or oversized JSON body |
| 415 | Request Content-Type is not application/json |
| 422 | Invalid/missing/extra business fields, invalid dates or guest count |
| 503 | Database temporarily unavailable |

Requests use a 32 KiB JSON body limit and a local socket timeout. SQL uses bound parameters. Listing all inquiries is available only through the authenticated staff API. Query parameters and bodies are omitted from ordinary HTTP logs.
