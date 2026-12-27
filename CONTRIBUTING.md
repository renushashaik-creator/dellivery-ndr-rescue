# Contributing

## Branch workflow

- Use `main` for the deployed pilot. Keep changes on short-lived branches such as `feature/chat-reminder`, `fix/slot-parsing` or `docs/rollout`.
- Open a pull request into `main` with the change, test results and any effect on the pilot.
- Run the offline suite and HTTP smoke check before merging. For TMS behavior changes, run the live sandbox integration workflow as well.
- Review the diff and resolve failing checks before merging. Delete the topic branch after the merge.

These are repository collaboration conventions. They require maintainer adoption and are not automatically enforced.

## Integration checks

Run `python -m unittest discover -s tests -v` and `python smoke.py` locally. The **Live TMS integration** GitHub Actions workflow can be started from the Actions tab. It creates fresh sandbox tenants and checks multilingual hooks, write-back and retry behavior.

See [testing](docs/testing.md) for local commands and optional provider checks.
