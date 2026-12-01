# Contributing

The project's own license and content provenance are pending approval; public contributions should wait until those decisions are recorded.

- Keep database migrations additive and preserve learner records and stable question IDs.
- Separate learning content, storage, speech and UI changes. Keep speech disabled until the selected service, model and output rights are documented. Do not import private course material or learner records into this repository.
- Use a temporary database and cache for tests. Never submit a real study database, JSON export, recording, browser state, private path/IP, token or personal screenshot.
- Run Python tests, Node sync/metrics tests, `git diff --cached --check`, and `python tools/audit_release.py`.
- Document actual verification limits. Speech tests exercise a disabled provider and a synthetic local stub; they do not prove an online service's authorization or availability. Real devices, PWA and public hosting require separate validation.
- Before committing, select a public attribution identity such as a GitHub no-reply address. Do not change global Git identity on someone else's machine.

The prepared CI runs on Windows/Linux and Python 3.10/3.14 after the maintainer publishes the repository. This configuration has not been run on GitHub yet. It does not publish artifacts or deploy services.
