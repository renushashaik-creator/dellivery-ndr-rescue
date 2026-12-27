# Architecture

## Flow

```mermaid
flowchart LR
  TMS[TMS sandbox] -->|paginated NDR feed| Poll[Poller]
  Poll --> Agent[Conversation orchestrator]
  Agent <--> Chat[WhatsApp-style web chat]
  Agent -->|optional invitation| Bridge[Messaging bridge]
  Agent -->|optional opted-in template invitation| WhatsApp[Twilio WhatsApp]
  Agent -->|confirmed action and idempotency key| TMS
  TMS -->|shipment snapshots and timeline| Sync[Sync worker]
  Agent --> DB[(SQLite)]
  Sync --> DB
  DB --> Ops[Ops console]
  Ops -->|takeover and confirmed action| Agent
  Agent -->|optional one-call follow-up| Voice[Twilio Voice]
  Agent -.->|optional minimized intent input| Model[OpenAI Responses]
```

The orchestrator is implemented in `app.py` and `agent.py`. The agent parses supported languages locally. Optional model classification handles unfamiliar refusal and prepaid phrasing using a fixed vocabulary. The model cannot write to the TMS. A customer confirms each proposed action before the application writes it.

## Data model

| Table | Purpose |
| --- | --- |
| `sessions` | Tenant, NDR, shipment, conversation state, proposal and pending write intent |
| `events` | Timestamped audit labels and known action or reason codes |
| `transcript` | Operational conversation text for the customer and desk |
| `opted` | Tenant-scoped shipment and contact suppression identifiers |
| `outbox` | Pending chat invitations and reminders with stable delivery IDs |
| `channel_contacts` | Phone numbers needed for configured outbound channels |
| `observations` | Latest TMS status, next sync time and retry count |
| `tms_events` | Fingerprints used to deduplicate imported timeline events |

## Failure handling

The TMS client shares a per-key sliding window and retries transient failures with backoff. Before a write, the application persists the exact payload and a stable idempotency key. A lost response can therefore be retried with the same key. A pending write is recovered by the worker when its tenant key is available.

The chat outbox retries invitations with a stable delivery ID. Voice calls are attempted once per eligible case. An ambiguous call response goes to the desk for review to avoid duplicate calls. STOP suppresses further automated contact for the tenant contact.

## Trade-offs

- Polling tolerates dropped webhooks. The first 2,000-event import and timeline synchronization are paced to fit the TMS limit.
- A single Python process and SQLite keep the pilot simple. Multiple replicas require shared persistence and coordinated rate limits.
- The web chat is the primary channel. An optional Twilio WhatsApp template or messaging bridge can deliver links to opted-in customers. Replies take place in the web chat.
- The Free Render deployment uses ephemeral storage and can spin down. The database and pending intents can be lost on restart. Use persistent storage for a durable pilot.
- Scheduled actions are rescue candidates. Delivered rescues and RTO rates use observed TMS statuses. Missing terminal outcomes remain unknown.
- Audit events omit free text. The separate transcript and pending payloads contain operational data and need a retention policy.
- Voice, WhatsApp and model integrations are optional. Provider protocol simulations run in tests. Live provider requests are paused after OpenAI credit exhaustion and Twilio authentication failure.
