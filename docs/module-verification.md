# Verify modules

Run commands from the repository root with Python 3.12 or newer.

| Module | Command | Checks |
| --- | --- | --- |
| Brand policies | `python verify_modules.py --module brand` | Defaults, brand overrides, allowed actions and handoff |
| TMS integration | `python verify_modules.py --module integration` | Rate pacing, retries, pagination, write-back and timeline sync |
| Conversation | `python verify_modules.py --module conversation` | Multilingual slots, addresses, refusal, prepaid, STOP and reminders |

Run `python verify_modules.py` for all three groups. Add `--list` to see the selected test names. A failing check produces a nonzero exit code.

## Live checks

`python verify_modules.py --live-tms` also creates fresh TMS sandbox tenants for the integration and conversation checks.

`python verify_modules.py --hosted-url https://dellivery-ndr-rescue-1trh.onrender.com` checks native scripts and pincode serviceability on the hosted pilot using fresh sandbox shipments.

These commands do not call OpenAI or Twilio. See [provider setup](providers.md) for separately opted-in, potentially billed provider tests.

## Brand configuration

`brands.json` supplies defaults and example overrides for Demo Retail and Demo Prepaid. Set `BRAND_CONFIG` to use a different JSON file. Brand names must match the TMS brand field. New sessions inherit defaults and then the matching override.

Supported fields are `tone` (polite or concise), `languages` (en, hi, hinglish, ta), `allowed_actions` (reattempt, address_update, prepaid, rto), `cost_per_contact_inr` and `voice_enabled`. Disallowed actions and languages are handed to operations. STOP remains available for every brand.
