# Rollout notes

## Five days

1. Observe the desk, map failure reasons and agree on the baseline and consent rules.
2. Connect the paginated TMS feed, validate write semantics and exercise lost responses.
3. Build multilingual confirmation flows and test with the supplied conversations.
4. Deliver the desk console, takeover and the web chat. Review exceptions with operators.
5. Run a controlled sandbox walkthrough, review errors and agree on the pilot cohort.

## Incorrect reschedule role-play

**Ops head:** The courier has the wrong slot. What happened?

**FDE:** I’ll pull up the shipment timeline and compare the customer’s requested slot, the confirmation and the TMS write. I’ll pause further automated action on this case and ask the desk to contact the customer if the confirmed slot differs. We’ll coordinate any correction with the TMS team so the courier receives one current instruction. I’ll report the affected shipment, the cause and the correction status to you.

**Ops head:** How will we know it won’t happen again?

**FDE:** I’ll reproduce the interpretation and write sequence in the sandbox, check the idempotency key and add the conversation to regression tests. We’ll review similar cases before expanding the pilot.

## Week one

Start with a limited brand cohort and review a daily sample of confirmations with the desk. Measure first-contact latency, contact rate, handoff rate, incorrect actions, duplicate TMS writes and realized delivery success. Compare RTO by brand against the baseline. Track actual messaging and operator costs per delivered rescue. Pause expansion if incorrect writes or opt-out failures appear.
