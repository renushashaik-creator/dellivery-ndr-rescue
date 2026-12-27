# NDR rescue pilot discovery

## People and workflow

The Gurugram NDR desk of 40 agents calls customers from a spreadsheet after failed COD deliveries. Couriers record the failure in the TMS. The desk tries to reach customers, clarifies availability or address, and asks the TMS team to arrange the next action. The courier sees updates on the next run. The desk reaches roughly 35% of customers, often after return processing has started. Brand operations care about freight costs and customer trust. The TMS team owns shipment state and courier scheduling.

## Pilot

Poll the paginated NDR feed because webhook delivery can drop events. Start a language-aware chat for each new NDR, collect a proposed action, obtain confirmation, then write it to the TMS with a stable idempotency key. The desk can inspect the timeline and take over. A single reminder follows an hour of silence; after two hours the desk receives the case. An optional Twilio call can direct a consented customer to the chat. STOP suppresses further contact. The web chat is the pilot channel, with an optional bridge for outbound link delivery.

In scope are re-attempt slots today through three days ahead, excluding Sundays in IST, address corrections with landmark and serviceability checks, prepaid conversion through the TMS, and explicit refusal/RTO. Abuse ends the interaction politely. Off-topic requests return to delivery. Out of scope are refunds, discounts, free delivery, payment collection by the agent, and automatic courier dispatch outside TMS.

## Measures

The brief reports 18% first-attempt failure for COD, 31% pilot RTO and ₹150–₹200 per RTO. Four-week targets are RTO below 24%, re-attempt success above 70%, and median resolution below two hours. In week one measure NDR-to-first-contact latency against 30 minutes, contact rate, confirmed outcomes, actual delivered re-attempts, opt-outs, handoffs, duplicate writes and TMS errors. Compare pilot brands against their pre-pilot baseline and track cohort sizes. A scheduled attempt is a rescue candidate; count it as a realized rescue only after delivery. Track actual channel and desk costs against realized rescues, targeting under ₹10 each.

## Risks and decisions

Rate limits and lost write responses require paced polling, retries and stable write keys. A missed or ambiguous customer message goes to the desk. Incorrect pincodes can delay delivery, so validate before writing. Avoid sending PII to AI providers and mask conversation details in logs. Review false positives in each language weekly. The pilot uses multilingual parsing with an optional model fallback on minimized word sequences. A single-process SQLite deployment suits a controlled pilot. Production needs a durable shared store, authenticated operator access and provider delivery receipts.
