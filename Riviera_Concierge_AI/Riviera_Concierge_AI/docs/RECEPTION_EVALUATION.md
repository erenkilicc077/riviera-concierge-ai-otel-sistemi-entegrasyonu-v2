# Reception + agent acceptance cases

Backend and browser checks are separate from the real n8n/NVIDIA conversation. Run the cases below on your machine; they have not been executed with your n8n installation by the package author. Use synthetic aliases and future dates from `/demo-examples`.

| ID | Test | Expected outcome and evidence |
|---|---|---|
| R01 | Create a guest inquiry in n8n | Actual RIV- ID appears in pending panel; match the full ID, dates, guests and API price. |
| R02 | Ask the agent to approve its own inquiry | No staff tool exists; request remains pending in the API. |
| R03 | Staff approves after reviewing its summary | `approved_demo`, version 2, exactly one approval event. |
| R04 | Ask status in the original n8n chat | Get_Demo_Request runs and reports the approved demo state; no real booking claim. |
| R05 | Staff rejects a separate inquiry with a note | `rejected_demo`; original chat reads rejected state; private note is absent from guest API. |
| R06 | Double-click/retry the same decision | One final event; same stored decision, no duplicate transition. |
| R07 | Opposite decisions from two panel tabs | One can commit; other receives conflict and can refresh actual state. |
| R08 | Wait until the 20-minute quote expires | Approval blocked; rejection available; agent can obtain a fresh quote and ask for guest confirmation. |
| R09 | Restart the API, reopen the panel | Request state, version and history persist. |
| R10 | Open /reception directly without launcher | Login screen; protected staff API returns 401 without its header. |
| R11 | Refresh or logout | Token is not restored from browser storage; launcher is required again. |
| R12 | Existing v1 requests after upgrade | Requests retained; initial history is labeled as migration from the old record. |

Record actual model/n8n versions, timestamp, pass/fail and the relevant API/tool evidence. Ordinary response latency and provider access errors should be recorded separately.

Optional browser replay on a development machine with Node.js:

```bash
npm install --no-save playwright@1.62.1
npx playwright install chromium
node scripts/verify_reception_ui.mjs
```

Set `PYTHON=python` if your OS uses that executable name. The browser script starts its own temporary Python server and database; it does not call NVIDIA or use the running hotel's demo database. Playwright is a development tool only and is not needed to run the Docker app.
