# Validation status

Recorded at UTC: 2026-10-25T19:35:25.127351+00:00. Python 3.12.14.

| Check | Result |
|---|---|
| Python business, real HTTP, workflow and publishing tests | 84 passed, no failures or errors |
| Additional real local HTTP smoke | Health, availability, price, save, idempotent retry and status passed |
| Template JavaScript expressions | 5 expressions exercised with local stub inputs; no n8n runtime |
| Reception dashboard in actual Chromium | 12 browser checks passed; desktop 1536x1100 and mobile 390x844; see UI_VALIDATION.json |
| Docker image build and Windows startup script | Not executed in this environment |
| Template import into an actual n8n instance | Not executed in this environment |
| Complete agent with live NVIDIA inference | Not executed in this environment |
| Multilingual agent acceptance checklist | Pending local execution by the project owner |

`VALIDATION.json` contains the machine-readable snapshot. No NVIDIA or other external-provider key was used. Staff checks used temporary local capabilities, which are not included in the package. The local HTTP smoke database was temporary.

This report separates tested Python behavior from unverified integration behavior. The workflow JSON was checked for its graph, credential absence, fixed tool hosts, conversation expressions and JSON escaping. These checks do not establish n8n-version compatibility, model tool-selection quality, production readiness, response latency or cloud cost.

The reception checks cover local role authorization, private notes, versioned decisions, quote expiry, concurrent/idempotent writes, migration and persistent history. Browser execution, when recorded, uses a temporary local API and synthetic data; it does not use n8n or NVIDIA. UI_VALIDATION.json records its separate execution timestamp. The container has not been built here and the Windows launchers require validation on Windows.

Run `python -m scripts.collect_validation` from the project root to regenerate this report after changes. Run the full n8n checklist separately and record your actual model and n8n version before sharing a demo.
