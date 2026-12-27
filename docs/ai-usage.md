# AI usage log

This project was developed with assistance from OpenAI Codex. The assistant helped interpret the brief, implement the Python agent and web interfaces, write tests and documentation, run sandbox checks, and publish commits to GitHub.

The application includes an optional OpenAI model fallback for unfamiliar delivery intent. It sends a minimized word sequence and receives a structured intent. The deterministic flow remains available when the fallback is disabled or unavailable.

The supplied conversation pack was used during development and evaluation. The reported 300/300 score is a development-set result. Provider protocol handling was tested with local simulations. Live account checks returned OpenAI `credit_balance_exhausted` and Twilio HTTP 401. Provider calls are paused in the Render blueprint. Actual voice and WhatsApp delivery remain unverified.

The submitter should review the code and be ready to explain the implementation, test results and trade-offs in the interview.
