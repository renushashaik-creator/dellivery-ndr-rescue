# Dellivery NDR rescue pilot

A single-process Python pilot for delivery recovery. It polls the TMS, opens a multilingual web chat, confirms proposed actions, and records the TMS result and timeline in an operations console.

**Live pilot** [Dellivery NDR Rescue](https://dellivery-ndr-rescue-1trh.onrender.com) · **Source** [Public GitHub repository](https://github.com/renushashaik-creator/dellivery-ndr-rescue)

## Evaluator access

Open the live pilot to view the ops console. The pilot has no login screen or test account. Select a shipment and use **Open customer chat** to try the conversation, or select **Take over** to try the operator flow. Use sandbox data only. The Free Render instance may take about 50 seconds to wake and can lose local SQLite data on restart.

See [architecture](ARCHITECTURE.md), [discovery](docs/discovery.md), [deployment](docs/deployment.md) and the [AI usage log](docs/ai-usage.md).

See [contributing](CONTRIBUTING.md) for branch conventions and integration checks.

See [submission details](docs/submission.md) for evaluator access and the three-line project description.

See the [interview guide](docs/interview-guide.md) to walk through the implementation and its trade-offs.

For focused brand, integration and conversation checks, see [module verification](docs/module-verification.md) or run `python verify_modules.py`.

## Quick demo

With Python 3.12 or newer and internet access, run `python demo.py`. It creates a fresh sandbox tenant and opens a temporary local pilot database. The terminal prints the ops console and a customer chat URL. Press Ctrl+C to stop it. The demo disables outbound voice, messaging and model calls.

The pilot has no login screen. The local demo requires no test username or password. Evaluation requests supply their own TMS sandbox key. Do not use real customer data for a public demo.

## Feature status

| Feature | Status |
| --- | --- |
| TMS polling, retries and idempotent writes | Implemented and tested against the sandbox |
| English, Hinglish, Hindi and Tamil chat | Implemented, with confirmation and human takeover |
| Address serviceability and opt-out | Implemented and sandbox tested |
| Bonus pincode and Hindi/Tamil scripts | Verified on the hosted pilot with fresh sandbox shipments |
| Ops console and timeline | Implemented |
| Sample evaluation | 300/300 structured outcomes on the development pack |
| Optional OpenAI fallback | Implemented; paused after API credit exhaustion |
| Twilio voice and WhatsApp invitations | Implemented for opted-in pilot numbers; paused after account authentication failed |
| Hosted deployment | Live on Render Free with ephemeral storage |

## Environment example

Copy [`.env.example`](.env.example) to `.env` for Docker Compose and fill in your sandbox key. Compose reads the file automatically. When running Python directly, set the environment variables in your shell. The application does not load `.env` itself.

## Run locally

Python 3.12 or newer is sufficient. No third-party packages are required.

1. Create a sandbox tenant with `POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants` and JSON `{"name":"My pilot"}`.
2. Set `TMS_API_KEY` to the returned key.
3. Run `python app.py` and open `http://localhost:8080`.

The poller imports all pages at the TMS rate limit. The first full import can take over a minute. Select a shipment to open its customer chat, send a message, or take over as an operator. The web chat link is the pilot channel. Link delivery to real customer devices requires a messaging provider connection.

## Deployment

Run `docker compose up --build -d` with `TMS_API_KEY` set in the environment. Set `ENABLE_EVAL=1` for evaluator deployments. Alternatively run `docker build -t dellivery-pilot .` and `docker run --rm -p 8080:8080 -e TMS_API_KEY -e ENABLE_EVAL=1 -v pilot-data:/data dellivery-pilot`. Use one instance with a persistent volume. The image listens on `PORT` and stores SQLite data at `DB_PATH`. This pilot console is intended for a controlled environment. Operator authentication, shared storage and provider delivery receipts are needed before a public production rollout.

The GitHub Actions workflow runs unit tests, an HTTP smoke test and a Docker build on pushes and pull requests. The included Render blueprint uses Free hosting and ephemeral SQLite storage. A durable rollout requires persistent storage.

The Pilot availability workflow checks the public console daily through 31 January 2027. Scheduled checks can be delayed and do not guarantee uptime.

See [deployment](docs/deployment.md) for the health check, persistent storage and evaluator setup.

See [provider setup](docs/providers.md) for OpenAI, Twilio voice and WhatsApp configuration and live tests.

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
| `MODEL_FALLBACK=1` | Enables optional model classification for unrecognized phrasing |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | OpenAI API key and optional model name for fallback classification |
| `VOICE_ENABLED=1` | Enables the optional outbound voice worker |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` | Twilio account and caller number for voice |

The optional bridge receives JSON with `delivery_id`, `phone`, `text` and `chat_url`. It should deliver the link to the customer and deduplicate by the supplied `Idempotency-Key`. The outbox retries failed requests. Without a bridge, the console provides a chat link for manual pilot use. Provider acceptance is recorded in the timeline, and delivery receipts are outside this pilot.

## Outbound voice

With voice enabled and the Twilio settings supplied, a case with an issued chat, one reminder and two hours of silence is eligible for one outbound call. The call speaks a localized message directing the customer to the chat. A brand can disable calls with `voice_enabled: false`. STOP suppresses the call. A lost call response goes to the desk for review, and the worker never automatically redials. Calls may incur provider charges. Enable this only for a consented pilot cohort.

The integration uses the [Twilio Calls API](https://www.twilio.com/docs/voice/api/call-resource) and [Twilio text-to-speech](https://www.twilio.com/docs/voice/twiml/say/text-speech). The call request is covered by mocked tests. Live calling requires a Twilio account, an eligible caller number and a permitted destination.

## Evaluation hooks

`POST /api/eval/conversations` accepts `{"awb":"…","tms_api_key":"…"}`. It reads the NDR from the supplied tenant and returns `{"conversation_id":"…","messages":[{"text":"…"}]}`.

`POST /api/eval/conversations/{id}/messages` accepts `{"text":"…"}`. It returns `{"messages":[{"text":"…"}]}` after acting on the message. A proposal requires customer confirmation before a write. STOP is applied immediately. Evaluation keys are held in process memory. Set the polling key on restart to resume pending writes for that tenant.

## Behavior

The agent uses deterministic English, Hindi, Hinglish and Tamil parsing and localized prompts. An optional OpenAI Responses API fallback classifies unfamiliar phrasing as refusal, prepaid or other. It sends only a fixed vocabulary of common words, with unknown words and numbers omitted. It never sends raw messages, shipment identifiers, addresses or phone numbers. Model suggestions still require customer confirmation. The fallback uses structured outputs and defaults to `gpt-4.1-mini`. If unavailable, the agent asks the customer to clarify. See the [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs).

The agent validates pincodes with the TMS before proposing an address update. It accepts delivery slots within three days in IST, excluding Sunday. A reminder is recorded after one hour of silence following contact and the case is handed to operations after two hours. STOP suppresses contact for the customer within the tenant. Abusive interactions close without a shipment write.

The TMS client paces requests, follows pagination, and retries transient failures with backoff. Each write uses a stable key derived from the tenant, NDR and action. The intent and exact payload are saved before sending. The background worker retries pending intents with the same key after a lost response.

Brand overrides in `brands.json` are keyed by the TMS brand name. Supported settings include `tone` (polite or concise), `languages`, `allowed_actions` and `cost_per_contact_inr`.

## Tests and evaluation

See the [test coverage matrix](docs/testing.md) for HTTP hook scenarios and live sandbox commands.

Run `python -m unittest discover -s tests -v`. To evaluate the supplied pack, run `python evaluate.py /path/to/sample_conversations.jsonl`. The harness scores action classification across the provided turns.

The harness also compares address fields and re-attempt dates and slots. The supplied pack scored 300/300 on structured outcomes after tuning. This is a development-set result.

Run `RUN_LIVE_TMS=1 python -m unittest discover -s tests -p test_live_tms.py -v` to create a fresh sandbox tenant and verify all five writes, including a lost response after a successful reschedule. On PowerShell, set `$env:RUN_LIVE_TMS='1'` before running the command. Run `python smoke.py` for the HTTP smoke check.

## Timeline and measurement

Audit events contain fixed labels and known action or reason codes. Customer, operator and agent messages are kept separately as operational conversation data so the chat and desk can display the conversation. The audit timeline omits free-text details. Existing databases are migrated on startup. Conversation data and pending action payloads remain in the pilot database and require an appropriate retention policy.

The background sync imports TMS timeline entries and deduplicates them. Writes trigger an immediate sync; initial imports for the full cohort are staggered to share the 30-request limit. Selecting a case shows local and imported events in time order. A shipment snapshot is refreshed periodically.

`GET /api/metrics` returns contacted cases, resolved cases, rescue candidates, delivered rescues, RTO rate, re-attempt success, median resolution time, contact latency and estimated cost per rescue. Contact means a chat was opened, a customer replied or the chat provider accepted the invitation. RTO rate uses observed terminal TMS statuses, including RTO confirmation. Re-attempt success uses terminal outcomes of cases with a re-attempt. Unknown outcomes are excluded from these rates and displayed as unavailable. A delivered rescue requires a delivered TMS status and a prior rescue action. Cost uses the configured per-contact estimate.

## Walkthrough

See [discovery](docs/discovery.md) for workflow, targets and scope, and [rollout notes](docs/rollout.md) for the five-day plan and an incorrect-reschedule incident role-play.
