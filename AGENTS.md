# Repository Guidelines

## Project Structure & Module Organization

This Python 3.11+ FastAPI service turns Chinese chat input into an intent
contract for a Java caller. In `app/`, `main.py` defines routes, `schemas.py`
defines Pydantic models, `config.py` loads tool definitions, and
`needle_service.py` wraps inference and fallback logic. The default intent
catalog is `config/tools.json`; tests live in `tests/`. Keep service behavior
in `app/` and catalog-only changes in `config/tools.json`.

## Build, Test, and Development Commands

Install runtime dependencies with `python -m pip install -r requirements.txt`.
Run locally with `python -m app.main`, then check
`curl http://127.0.0.1:9000/health`. For development tests, install extras and
run `python -m pip install -e '.[test]'` followed by `python -m pytest -q`.
Tests mock the model, so they do not download Needle assets. Build a container
with `docker build -t needle-server .`, or start the complete local stack with
`docker compose up --build`.

## Coding Style & Naming Conventions

Follow the existing code: four-space indentation, type annotations, and concise
docstrings for non-obvious helpers. Use `snake_case` for modules, functions,
variables, and JSON fields; use `PascalCase` for classes. Keep route handlers
thin and put intent rules in `NeedleIntentService`. Preserve the response
fields `intent`, `arguments`, `confidence`, `needs_clarification`, `reply`, and
`raw`. No formatter or linter is configured; match nearby formatting.

## Testing Guidelines

Use pytest and name test files `test_*.py` and tests `test_<behavior>()`.
Exercise API validation through FastAPI's `TestClient`; use fakes or
`monkeypatch` for Needle instead of invoking the real model. Add a regression
test for each changed response branch, tool-catalog rule, or clarification
case. Run the full suite with `python -m pytest -q` before submitting changes.

## Commit & Pull Request Guidelines

Git history is not included in this checkout, so its conventions cannot be
verified. Use concise imperative Conventional Commit-style subjects, for
example `feat: support tool catalogs` or `fix: reject empty tools`. Keep
commits focused. Pull requests should explain API or catalog impact, link an
issue when available, include test results, and show request/response examples
for contract changes. Never include model caches, secrets, or real inputs.

## Configuration & Safety

Set deployment values through `HOST`, `PORT`, `LOG_LEVEL`, `TOOLS_PATH`, and
`NEEDLE_TELEMETRY`; do not hard-code environment-specific paths. Treat intents
as suggestions only: downstream callers must validate allowlists, argument
types, and user permissions before performing a business action.
