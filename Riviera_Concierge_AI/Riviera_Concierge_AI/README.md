![Riviera Concierge](assets/banner.svg)

# Riviera Concierge AI

A local, multilingual hotel agent prototype combining **n8n**, **NVIDIA Nemotron**, a **Python REST API** and **SQLite**. The model prepares non-binding inquiries; a separate **reception dashboard** lets staff review them. Python owns prices, validation and state transitions.

[Türkçe kurulum rehberi](BASLA_BURADAN.md) · [Architecture](docs/ARCHITECTURE.md) · [Agent evaluation](docs/EVALUATION.md) · [Validation status](docs/VALIDATION.md)

[Resepsiyon panelini başlat](RESEPSIYON_BASLAT.md) · [Türkçe geliştirme planı](docs/GELISTIRME_PLANI_TR.md) · [Mülakat anlatımı](docs/INTERVIEW_TR.md)

## What the prototype does

- Answers hotel questions from an explicit synthetic data source.
- Maintains short-term conversational context using n8n Simple Memory.
- Checks single-room availability against a seeded occupancy calendar.
- Returns server-calculated prices and expiring, conversation-scoped quotes.
- Saves an explicitly requested demo inquiry and returns its real database ID.
- Looks up a saved request from the same conversation scope.
- Handles repeated creation calls for the same quote and alias idempotently.
- Lists pending, approved and rejected inquiries in a responsive Turkish staff dashboard.
- Requires a separate local staff capability to approve or reject the reviewed request version.
- Records the decision, staff-only note and timestamp together with the status update.
- Rejects expired or unavailable quotes at approval and handles concurrent/retried decisions.

All hotel names, rates and inventory are fictional. Requests start as `pending_review_demo`; staff decisions produce `approved_demo` or `rejected_demo`. Even an approved demo inquiry does **not** hold inventory, take payment, send external notifications or create a real booking. No RAG pipeline or model training is claimed.

## Stack

| Layer | Implementation |
|---|---|
| Agent orchestration | n8n AI Agent with HTTP Request tools |
| Language model | NVIDIA-hosted Nemotron; default template selects `nvidia/nemotron-3.5-lightning-30b-a3b` |
| Conversation context | n8n Simple Memory, scoped by Chat Trigger session ID |
| Business rules and API | Python 3.12+ standard library; no pip dependencies |
| Persistence | SQLite on a named Docker volume |
| Staff interface | Same-origin HTML/CSS/JavaScript, independent local bearer capability, versioned approval and event history |
| Automated checks | Python unittest, real local HTTP tests, workflow checks and an optional Node.js expression check |

Hosted model availability and API quotas depend on the NVIDIA account and current service. Select your working model/credential if your catalog differs. Model inference runs remotely when this cloud configuration is used; this project has not been deployed on DGX Spark.

## Quick start with an existing local n8n

Requirements: Docker Desktop running, an existing n8n container, and a working NVIDIA credential already saved in n8n.

1. Extract the project. On Windows, double-click **START_DEMO.cmd**. It builds only the Python service and connects the existing `n8n` container to `riviera-concierge-net`. It does not replace the n8n container or its data volume.
2. Open `http://localhost:8088/health`; expect `ok: true`, version `2.0.0`. The script also opens the receptionist dashboard with a private local launch credential.
3. In n8n, create a **new workflow** and use **Import → From File** to select `workflows/riviera-concierge-nvidia.json`.
4. Open **NVIDIA Nemotron**, select your existing NVIDIA credential, and verify the selected model. Keep the credential Base URL at `https://integrate.api.nvidia.com/v1`.
5. Test with **Open Chat**. Keep the Chat Trigger private during local testing.
6. Double-click **TEST_BACKEND.cmd** to exercise the real API using synthetic data. This creates one synthetic inquiry in the local database.

## Review a request in the reception dashboard

1. Double-click **OPEN_RECEPTION.cmd** after the updated service is running. It privately reads the local staff capability from the container and opens `http://127.0.0.1:8088/reception`.
2. Select a pending inquiry. For a panel-only test, click **Örnek talep ekle**; this creates one clearly attributed synthetic inquiry without calling the LLM.
3. Read the stay/price, enter a short synthetic staff note and choose **Demo talebini onayla** or **Reddet**. Confirm the exact proposal in the dialog.
4. Inspect the new status and event history. A quote must still be valid and available to approve; expired inquiries can be rejected.
5. Ask the agent for that inquiry's status in the **same chat that created it**. Its status tool now reads the staff decision; staff notes are not returned to the guest API.

The launch credential is removed from the address bar immediately and is not stored in localStorage, sessionStorage or cookies. Reloading requires reopening the launcher. The key lives next to the database on the Docker volume, outside project source. It represents **one shared local receptionist role**, not individual employee accounts. See [reception details](docs/RECEPTION.md) and [manual reception checks](docs/RECEPTION_EVALUATION.md).

If your n8n container has a different name:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-demo.ps1 -N8nContainer YOUR_CONTAINER_NAME
```

On macOS/Linux with an existing container named `n8n`:

```bash
docker compose up -d --build
docker network connect riviera-concierge-net n8n
```

Run the network command only if n8n is not already connected. For an entirely separate new n8n instance, see [fresh setup](docs/FRESH_SETUP.md).

## Try a complete conversation

First open `http://localhost:8088/demo-examples` and use the returned future `free_stay` dates.

1. Ask the breakfast hours, then ask the checkout time in German.
2. Provide exact arrival/departure dates, year and two guests; ask for a Standard quote.
3. Verify the total: three nights at the seeded Standard rate is **7,500.00 TRY**.
4. Say you want to save a demo inquiry using alias **DemoGuest**.
5. Confirm the assistant's summary; expect a returned `RIV-...` request ID and `pending_review_demo`.
6. Ask for that request's status in the same chat.
7. Review it in the staff panel within the quote's 20-minute lifetime, then ask for status again.

Verify the relevant tool execution trace as well as the visible answer. Complete the [evaluation checklist](docs/EVALUATION.md) before publishing claims about agent quality.

## Run automated checks

Python 3.12 or newer is sufficient; there are no third-party Python packages to install.

```bash
python -m unittest discover -s tests -v
```

Optional, with Node.js installed:

```bash
node scripts/validate_workflow.mjs
```

Rebuild the import template after editing its prompt or generator:

```bash
python scripts/build_workflow.py
```

See [validation status](docs/VALIDATION.md) for what was actually exercised. Backend tests and expression checks do not prove that an LLM will always choose the correct tool.

## Files to explore

| File | Purpose |
|---|---|
| `app/domain.py` | Pricing, date validation, occupancy, quotes, request persistence and idempotency |
| `app/server.py` | Local JSON HTTP interface and bounded request parsing |
| `app/reception_access.py` | Persistent private local staff capability and launcher |
| `app/static/` | Turkish receptionist dashboard; untrusted fields rendered as text |
| `data/hotel.json` | Synthetic hotel facts and room inventory |
| `workflows/riviera-concierge-nvidia.json` | Credential-free n8n import template |
| `docs/SYSTEM_PROMPT.txt` | Agent instructions and tool-use policies |
| `docs/MANUAL_N8N_SETUP.md` | Field-by-field setup if import behavior differs in your n8n version |
| `tests/` | Business, HTTP and workflow checks |
| `docs/PUBLISH.md` | GitHub release steps, demo recording plan and LinkedIn drafts |
| `docs/INTERVIEW_TR.md` | Turkish explanation of design decisions and limitations |

## Scope and limitations

- The HTTP server is a trusted **local demo** using Python's development-oriented standard HTTP server. Do not expose it publicly as a production service.
- Chat sessions scope records; this is not authenticated user identity. A production system needs application authentication and authorization.
- The guest's `confirmed` flag is model-supplied and is **not independently verified guest consent**. The separate staff API requires a capability absent from the agent tools; it authorizes the local receptionist role, not a uniquely identified human.
- Pending and approved demo inquiries do not reduce stock. The seeded calendar is a demonstration, not a live property management system.
- Simple Memory is short-term context. Database inquiries persist on disk; chat memory is not a durable transcript archive.
- The host port binds to `127.0.0.1`; containers on the shared Docker network can reach the API. Guest endpoints have no account authentication. Staff endpoints require the separate receptionist key. Anyone controlling the local host/Docker volume is trusted.
- Event records are application history, not a tamper-proof external audit service. Individual staff accounts, TLS, rate limits and a production web server are outside this release.
- Model messages, relevant history and tool results may be sent to the selected cloud provider. Use synthetic data in public demos.
- The n8n template's node shapes were checked against documentation/source, but import and end-to-end inference must be verified in your installed n8n. Docker is required to exercise the supplied startup scripts.

## References

- [n8n NVIDIA credentials](https://docs.n8n.io/integrations/builtin/credentials/nvidia)
- [n8n HTTP Request tools](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.httprequest)
- [n8n model-filled tool parameters](https://docs.n8n.io/build/integrate-ai/ai-examples/use-ai-for-parameters)
- [n8n Simple Memory](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.memorybufferwindow)
- [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Python SQLite](https://docs.python.org/3.12/library/sqlite3.html)

MIT licensed project code. NVIDIA models and n8n have their own licenses and service terms. This is an independent portfolio project by Eren Kılıç, without vendor affiliation or endorsement.
