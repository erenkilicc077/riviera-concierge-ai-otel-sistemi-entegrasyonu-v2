# Reception review: local capability, immutable decisions and history

The v2 dashboard is served at `/reception`; same-origin staff API routes start with `/reception/api/`. The default Docker host port is bound to `127.0.0.1:8088`. No new runtime dependency or public deployment is required.

## What is implemented

- Pending, approved, rejected and total counters; status filtering, bounded pagination and current-page search.
- Synthetic example creation, request detail, version-bound confirmation dialog and staff-only decision note.
- Approve/reject state transitions in a SQLite transaction, durable event history and identical-decision retries.
- Quote expiry, Istanbul check-in date and nightly availability rechecked on approval.
- Actual reviewed status returned to the same-chat guest status tool; internal note/history omitted.
- Automatic in-place migration of the original v1 request schema.

## Two different approvals

Guest intent to save a demo inquiry is represented by the existing model-supplied `confirmed` boolean. It is not independent evidence of a human click.

Staff review is a separate operation requiring the local receptionist capability. No staff decision tool or receptionist key is supplied to the agent. A guest message cannot create staff authority by setting `confirmed`, `status`, `actor` or a price field.

The capability proves possession of the local staff key. It does **not** identify an individual employee or independently prove biological human participation. This release has one actor, `reception-local`. A production service needs individual accounts/roles, session policy and audit identity.

## Access lifecycle

On server startup a 32-byte URL-safe random capability is stored next to the database with suffix `.reception-key`. On POSIX a new file uses mode 0600. A complete temporary file is hard-linked atomically so concurrent startups do not see a partial credential.

`OPEN_RECEPTION.cmd` invokes `scripts/open-reception.ps1`. It captures the private launch URL from `python -m app.reception_access` inside the container and opens the browser. The credential is in the URL **fragment**, not its query. The page removes the fragment immediately and keeps the key in module memory. It is sent only in the `Authorization: Bearer ...` header. Cookies, localStorage and sessionStorage are not used.

Reopening the launcher signs in again after refresh/logout. The key remains on the volume across restarts. The launcher does not print or save its credential on the host; whoever can read the Docker volume or run commands in the container is a trusted local administrator. This is not remote multi-user isolation.

For macOS/Linux, privately run `docker compose exec -T riviera-api python -m app.reception_access` and open its returned local URL. The output contains the staff capability; it belongs only in your own local browser. This command is unnecessary for Windows users of the launcher.

## Routes

All routes below require the staff header. Missing/wrong capability returns 401. Query/body data cannot substitute for the header.

| Method | Route | Contract |
|---|---|---|
| GET | `/reception/api/requests` | Optional single `status` (`all` or exact status), `limit` 1–100, nonnegative `offset`. Returns counts, filtered count, current page and server time. |
| GET | `/reception/api/requests/{id}` | Staff detail, note, quote expiration and ordered history; no guest session ID. |
| POST | `/reception/api/requests/{id}/decision` | Exactly `decision`, `expected_version`, `reason`. |
| POST | `/reception/api/demo-request` | Exactly `{}`. Creates one attributed `PanelDemo` inquiry without an LLM. |

Example decision body (the real key is never embedded in source):

```json
{"decision":"approve","expected_version":1,"reason":"Synthetic stay details reviewed."}
```

Use `reject` to reject. Notes must contain 1–500 trimmed characters; request version is a positive integer, not a string or boolean. HTTP 409 covers expiry, exhausted stock, changed date/version and conflicting previous decisions. An expired inquiry can still be rejected.

## Transactions and idempotency

Requests start at `pending_review_demo`, version 1. Only one final transition is allowed:

```mermaid
stateDiagram-v2
    [*] --> pending_review_demo
    pending_review_demo --> approved_demo: staff capability + valid quote
    pending_review_demo --> rejected_demo: staff capability
```

`BEGIN IMMEDIATE` serializes a decision. The expected version must match the pending row. Approval rechecks the immutable quote's 20-minute lifetime, Istanbul calendar date and current demo inventory. Staff cannot substitute a different total or edit the stay while approving.

The request advances to version 2 and the decision event is inserted in the same transaction. An identical retry with the original expected version, decision, normalized note and actor returns `replayed: true`. A changed note, opposite decision or different version conflicts. Concurrent opposite decisions cannot both commit.

Approval does not allocate inventory. An accepted demo inquiry is not a confirmed hotel booking. Real bookings require a real inventory transaction/PMS integration and a separate business lifecycle.

## History and migration

Each request records one creation event and one final event. The application does not expose an edit/delete-event operation. This is ordinary application history, **not a tamper-proof log** against a database administrator.

The original v1 schema is migrated transactionally without deleting records. Existing creation events are reconstructed once from each old request and attributed as `legacy_import`; they are not presented as previously observed staff actions.

## Browser boundary

The service checks local/service Host names, rejects conflicting Origin / cross-site Fetch Metadata on staff routes and exposes no CORS permission. JSON writes require `application/json`. A non-ambient bearer header is required even if a browser is on the same host. A same-origin XSS or a trusted host administrator is outside the capability boundary.

Dashboard fields, including aliases and notes, are constructed with DOM text nodes. There are no external scripts/fonts or inline event handlers. A restrictive CSP, no-store responses, no-referrer and frame denial are supplied. The workflow contains no staff routes. Python's standard HTTP server is still a local demo server; TLS, rate limits and a production gateway are not implemented.

## Verification

Run `python -m unittest discover -s tests -v` for domain, migration, concurrency, authentication and real HTTP checks. Optional actual-browser checks use `scripts/verify_reception_ui.mjs`; recorded execution, when available, is in `UI_VALIDATION.json`. See `VALIDATION.md` for current evidence and `RECEPTION_EVALUATION.md` for the separate live n8n checklist.

Primary references: [Python secrets](https://docs.python.org/3.12/library/secrets.html), [SQLite transaction control](https://docs.python.org/3.12/library/sqlite3.html), [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
