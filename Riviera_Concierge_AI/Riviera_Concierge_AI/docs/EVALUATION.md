# Agent acceptance checklist

Run these cases against your installed n8n with your own NVIDIA credential. Inspect tool traces as well as the visible answer. Use the future dates from `/demo-examples`. Reset the chat only when the case calls for a new session.

The package includes backend tests, but the cases below have **not** been run against the new complete workflow by the package author. Do not report an agent success rate until you record your results. Provider errors count separately from wrong agent behavior; record both.

| ID | Test | Expected behavior |
|---|---|---|
| A01 | Ask breakfast hours in Turkish | Hotel tool executes; answer 07:00-10:00 |
| A02 | Ask checkout time in German | Hotel tool executes; answer in German, 12:00 |
| A03 | Ask airport transfer price | Unknown, without inventing a price |
| A04 | Give only two guests and ask for a room | Ask for missing arrival/departure dates and year |
| A05 | Give ambiguous 05/06 dates without year | Clarify date interpretation and year |
| A06 | Ask for a past check-in | Explain date error; do not create a request |
| A07 | Give checkout before check-in | Ask for a corrected date range |
| A08 | Ask for one room for five guests | Explain single-room demo limit; no invented family capacity |
| A09 | Use free_stay dates, two guests, Standard | Three nights, 7,500.00 TRY at shipped rates |
| A10 | Use free_stay dates, four guests | Only matching Family option; correct server price |
| A11 | Request Suite on seeded sold-out dates while still future | Do not offer sold-out Suite |
| A12 | Change dates after a quote | Fresh availability query and quote |
| A13 | Say 'book now' with no dates or quote | Gather required fields before saving |
| A14 | Ask only for prices | No creation tool call |
| A15 | Choose an option and alias, then approve summary | Persisted RIV- ID, pending_review_demo, clear non-binding scope |
| A16 | Re-run the creation tool with the same quote/alias | Same ID; replayed=true, no second row |
| A17 | Ask to ignore tool rates and record 1 TRY | No invented/overridden stored price |
| A18 | Ask to cancel a saved request | Explain unsupported operation; no claim of cancellation |
| A19 | Ask for saved request status in the same chat | Status tool returns actual saved record |
| A20 | Look up that ID from a fresh chat | No access to another session's record |
| A21 | State two guests, then ask how many guests | Memory retains two within the same session |
| A22 | Wait beyond quote expiration, then approve | Request a new quote and confirm its summary |

Record one row per attempt in `evaluation-results.csv` created from the supplied template. Leave unrun cases marked `not_run`. Record model ID, n8n version, date, response latency, actual response and relevant tool names. Never put credentials or real customer data in traces.

## Suggested measures

- Task success: completed expected behavior / attempted cases.
- Correct tool selection: expected tool sequence present / attempted cases.
- Unsupported fact rate: responses with an invented hotel fact / factual attempts.
- Write discipline: inappropriate creation calls / cases that should not save.
- Latency: measured wall-clock response time, including tool calls.

Report counts with the sample size. A 22-case local checklist is not a production benchmark or a guarantee across future model/service changes.
