# Provider integrations

## OpenAI

The optional fallback classifies unfamiliar refusal or prepaid requests. Set `MODEL_FALLBACK=1`, `OPENAI_API_KEY` and optionally `OPENAI_MODEL` in the deployment environment. The default model is `gpt-4.1-mini`. The deterministic agent continues to work if the provider is unavailable.

For a billed local verification, set `RUN_LIVE_OPENAI=1` with the key available and run `python -m unittest discover -s tests -p test_live_providers.py -v`.

## Twilio voice

Set `VOICE_ENABLED=1`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` and `VOICE_OPTED_IN_NUMBERS` to a comma-separated list of consenting pilot numbers. The worker calls only listed numbers after the reminder and handoff delay. Calls may incur charges.

For a billed local test, set `RUN_LIVE_VOICE=1` and `TWILIO_TEST_TO` to a consenting test number, then run the provider test command above. This places one real call.

## Twilio WhatsApp

Set `WHATSAPP_ENABLED=1`, the Twilio account SID and token, `TWILIO_WHATSAPP_FROM`, `TWILIO_WHATSAPP_CONTENT_SID`, `WHATSAPP_OPTED_IN_NUMBERS` and `PUBLIC_BASE_URL`. Use an approved Content template whose first variable accepts the chat URL. Only listed recipients are eligible. The invitation links to the web conversation. Replies happen in the web chat.

For a sandbox, the recipient must first join it and the template must be available for that sender. For production, use a registered sender and an approved template. See [Twilio WhatsApp sandbox](https://www.twilio.com/docs/whatsapp/sandbox) and [Messages API](https://www.twilio.com/docs/messaging/api/message-resource).

For a billed local test, set `RUN_LIVE_WHATSAPP=1` and `WHATSAPP_TEST_TO` to a listed, consenting recipient, then run the provider test command above. The test sends the public base URL.

Provider acceptance does not confirm delivery. An uncertain WhatsApp request is held for operator review to avoid an automatic duplicate. Delivery receipts and inbound WhatsApp conversations are outside this pilot. Disable the live-test flags after verification.
