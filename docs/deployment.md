# Deployment

The pilot runs as one Python process or one Docker container. Attach persistent storage for the SQLite database. Replacing the database loses pending write intents and conversation history.

## Container

Run `docker compose up --build -d` from the repository root. Set the TMS tenant key in the environment before starting. The console is at port 8080. The named volume retains the database across container restarts.

## Hosted service

Use the Dockerfile as the service image, or use `python app.py` with Python 3.12 or newer. Configure the host to route to its assigned `PORT`. Mount a persistent volume and set `DB_PATH` to a file on it. Use `/healthz` as the health check. Run one replica.

Set `ENABLE_EVAL=1` on the evaluator deployment. Set `TMS_API_KEY` to a sandbox tenant key for background polling. Evaluator requests use the key supplied in their request body. Set `PUBLIC_BASE_URL` to the service origin and `CHAT_DELIVERY_URL` to the chosen messaging bridge when using outbound invitations.

Model fallback and voice are optional. Their environment variables are listed in the README. Voice calls can incur charges and should be enabled only for a consented cohort.

The repository does not provision a hosting account or provider credentials. A hosted URL must be supplied by the chosen hosting service before external evaluation can run.

## Render blueprint

The included `render.yaml` defines a Docker web service and a persistent disk. The Starter service and disk incur hosting charges. Review the plan and current pricing in your Render account before creating the service.

1. Create a sandbox tenant as described in the README and retain its API key.
2. In Render, choose **New → Blueprint**, connect the public GitHub repository and select the main branch.
3. Review the service, disk and estimated charges. Enter the sandbox key for TMS_API_KEY when prompted, then apply the blueprint if you approve the cost.
4. Wait for the service to become healthy and copy its HTTPS URL. Set `PUBLIC_BASE_URL` to that origin if using a messaging bridge.
5. Run python verify_deployment.py https://YOUR-SERVICE.onrender.com locally. Add --live-tms to create a fresh sandbox tenant and verify an evaluation conversation and its TMS write-back.
6. Open the URL in an incognito window. Keep the service and disk running through the required evaluation period.

The blueprint enables the evaluator hooks and leaves optional model and voice calls disabled. It does not create a service until applied in a hosting account.

## Optional provider checks

The default test suite skips live provider calls. To verify OpenAI, set `OPENAI_API_KEY` and `RUN_LIVE_OPENAI=1` in your local environment, then run `python -m unittest discover -s tests -p test_live_providers.py -v`. This makes a billed classification request.

For Twilio, set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `TWILIO_TEST_TO` and `RUN_LIVE_VOICE=1`, then run the same command. Use only a consenting test recipient. This places a real, potentially billed call. Remove the opt-in flags after testing.
