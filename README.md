# Dellivery NDR rescue pilot

A single-process Python pilot for delivery recovery. It polls the TMS, opens a multilingual web chat, confirms proposed actions, and records the TMS result and timeline in an operations console.

## Run locally

Python 3.12 or newer is sufficient. No third-party packages are required.

1. Create a sandbox tenant with `POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants` and JSON `{"name":"My pilot"}`.
2. Set `TMS_API_KEY` to the returned key.
3. Run `python app.py` and open `http://localhost:8080`.

The poller imports all pages at the TMS rate limit. The first full import can take over a minute. Select a shipment to open its customer chat, send a message, or take over as an operator. The web chat link is the pilot channel. Link delivery to real customer devices requires a messaging provider connection.

## Deployment

Run `docker build -t dellivery-pilot .` and `docker run --rm -p 8080:8080 -e TMS_API_KEY -e ENABLE_EVAL=1 -v pilot-data:/data dellivery-pilot` with the key set in the environment. Use one instance with a persistent volume. The image listens on `PORT` and stores SQLite data at `DB_PATH`. This pilot console is intended for a controlled environment. Operator authentication, customer link delivery, shared storage and provider delivery receipts are needed before a public production rollout.

| Variable | Purpose |
| --- | --- |
| `TMS_API_KEY` | Tenant key for background polling and recovery |
| `TMS_BASE` | TMS base URL, defaults to the supplied sandbox |
| `ENABLE_EVAL=1` | Enables the exact evaluation hooks |
| `PORT` | HTTP port, defaults to 8080 |
| `DB_PATH` | SQLite file location |
| `BRAND_CONFIG` | Optional path to a brand policy JSON file |
| `CHAT_DELIVERY_URL` | Optional provider bridge endpoint for chat invitations and reminders |
| `PUBLIC_BASE_URL` | Public origin used to construct customer chat links |

The optional bridge receives JSON with `delivery_id`, `phone`, `text` and `chat_url`. It should deliver the link to the customer and deduplicate by the supplied `Idempotency-Key`. The outbox retries failed requests. Without a bridge, the console provides a chat link for manual pilot use. Provider acceptance is recorded in the timeline, and delivery receipts are outside this pilot.

## Evaluation hooks

`POST /api/eval/conversations` accepts `{"awb":"…","tms_api_key":"…"}`. It reads the NDR from the supplied tenant and returns `{"conversation_id":"…","messages":[{"text":"…"}]}`.

`POST /api/eval/conversations/{id}/messages` accepts `{"text":"…"}`. It returns `{"messages":[{"text":"…"}]}` after acting on the message. A proposal requires customer confirmation before a write. STOP is applied immediately. Evaluation keys are held in process memory. Set the polling key on restart to resume pending writes for that tenant.

## Behavior

The agent uses deterministic English, Hindi, Hinglish and Tamil parsing and localized prompts. No customer data is sent to an LLM. It validates pincodes with the TMS before proposing an address update. It accepts delivery slots within three days in IST, excluding Sunday. A reminder is recorded after one hour of silence and the case is handed to operations after two hours. STOP suppresses contact for the customer within the tenant. Abusive interactions close without a shipment write.

The TMS client paces requests, follows pagination, and retries transient failures with backoff. Each write uses a stable key derived from the tenant, NDR and action. The intent and exact payload are saved before sending. The background worker retries pending intents with the same key after a lost response.

Brand overrides in `brands.json` are keyed by the TMS brand name. Supported settings include `tone` (polite or concise), `languages`, `allowed_actions` and `cost_per_contact_inr`.

## Tests and evaluation

Run `python -m unittest discover -s tests -v`. To evaluate the supplied pack, run `python evaluate.py /path/to/sample_conversations.jsonl`. The harness scores action classification across the provided turns. It does not measure payload accuracy, delivery success or generalization to unseen conversations. The supplied 300 examples scored 300/300 on action labels during development.

The console's rescued percentage counts scheduled re-attempts, address updates and prepaid conversions as rescue candidates. Actual delivered rescues and RTO rate require downstream shipment status and a comparison cohort. The API also reports estimated cost per rescue using the configured per-contact cost.

## Walkthrough

See [discovery](docs/discovery.md) for workflow, targets and scope, and [rollout notes](docs/rollout.md) for the five-day plan and an incorrect-reschedule incident role-play.
