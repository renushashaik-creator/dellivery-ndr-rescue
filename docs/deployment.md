# Deployment

The pilot runs as one Python process or one Docker container. Attach persistent storage for the SQLite database. Replacing the database loses pending write intents and conversation history.

## Container

Run `docker compose up --build -d` from the repository root. Set the TMS tenant key in the environment before starting. The console is at port 8080. The named volume retains the database across container restarts.

## Hosted service

Use the Dockerfile as the service image, or use `python app.py` with Python 3.12 or newer. Configure the host to route to its assigned `PORT`. Mount a persistent volume and set `DB_PATH` to a file on it. Use `/healthz` as the health check. Run one replica.

Set `ENABLE_EVAL=1` on the evaluator deployment. Set `TMS_API_KEY` to a sandbox tenant key for background polling. Evaluator requests use the key supplied in their request body. Set `PUBLIC_BASE_URL` to the service origin and `CHAT_DELIVERY_URL` to the chosen messaging bridge when using outbound invitations.

Model fallback and voice are optional. Their environment variables are listed in the README. Voice calls can incur charges and should be enabled only for a consented cohort.

The repository does not provision a hosting account or provider credentials. A hosted URL must be supplied by the chosen hosting service before external evaluation can run.
