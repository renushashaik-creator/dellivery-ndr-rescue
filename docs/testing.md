# Test coverage

Run the offline suite from the repository root.

```text
python -m unittest discover -s tests -v
python smoke.py
```

The HTTP hook tests run the application against a local TMS simulator. They cover confirmed slots, address and pincode validation, prepaid and refusal across four languages. They also cover STOP, abuse, off-topic requests, discounts, stale proposals, takeover, brand restrictions, reminders, pagination and retry after a committed write loses its response.

The client tests cover rate-window pacing and 429 retry delays. Other tests cover timeline deduplication, observed metrics, audit minimization, legacy migration, provider protocol simulations and one-call voice behavior.

## Live sandbox

The live tests create fresh TMS tenants and write only to those tenants. They are skipped in the default suite.

In Windows Command Prompt:

```cmd
set RUN_LIVE_TMS=1
python -m unittest discover -s tests -p "test_live*.py" -v
set RUN_LIVE_TMS=
```

In PowerShell:

```powershell
$env:RUN_LIVE_TMS='1'
python -m unittest discover -s tests -p "test_live*.py" -v
Remove-Item Env:RUN_LIVE_TMS
```

The live hook test sends English, Hinglish, Hindi and Tamil messages through the HTTP endpoints and checks the hosted TMS timeline. The write test covers all five write types and simulates a lost response after a successful write.

## Supplied pack

```text
python evaluate.py /path/to/sample_conversations.jsonl
```

The 300 supplied conversations are a development set. The harness compares action labels and structured slot/address fields. It does not measure unseen-case accuracy or real delivery outcomes. The public repository does not include the pilot pack.

Live Twilio calls and OpenAI requests require separate provider accounts. The default suite uses a local provider simulator and does not incur provider charges.
