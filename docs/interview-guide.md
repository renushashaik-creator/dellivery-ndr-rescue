# Interview preparation

Read the implementation alongside this guide before making a personal statement about your understanding. The project used Codex assistance, recorded in [AI usage](ai-usage.md).

## Follow one delivery

1. `app.py` polls NDRs with `TMS.events` in `tms.py`. The client paces requests and follows pages.
2. `start` creates a session and calls `initial` in `agent.py`. `interpret` extracts an action from the customer's message.
3. `message` checks brand policy, validates pincodes and asks for confirmation. `write` stores an intent and sends the TMS action with a stable idempotency key.
4. The sync worker imports the TMS timeline. The web console displays the conversation, status and operator controls.

## Explain the trade-offs

The pilot uses SQLite and one process for simplicity. Free hosting can sleep and lose local data. A production rollout needs durable storage and a coordinated multi-instance design. The optional provider accounts are paused after the live checks failed.

## Practice the wrong-reschedule scenario

Pause automation for the case, inspect the confirmed customer message and TMS timeline, and involve the ops lead. Confirm the correct slot with the customer before arranging a correction. Record the incident and investigate the interpretation and write sequence.

## Verify locally

Run `python verify_modules.py` and `python smoke.py`. For sandbox checks, run `python verify_modules.py --live-tms`.
