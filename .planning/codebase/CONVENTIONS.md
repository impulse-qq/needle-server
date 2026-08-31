# Coding Conventions

**Analysis Date:** 2026-08-31

## Naming Patterns

**Files:**
- Use lowercase `snake_case` Python module names, such as `app/needle_service.py` and `app/config.py`.
- Keep test modules named `test_*.py` in `tests/`, such as `tests/test_api.py` and `tests/test_service.py`.
- Keep catalog data in JSON with lowercase `snake_case` keys, as in `config/tools.json`.

**Functions:**
- Use `snake_case` function and method names, including public entry points (`create_app`, `load_tools`, `validate_tools`) and private helpers prefixed with `_` (`_fallback_call`, `_missing_reply`).
- Name tests `test_<observable_behavior>`, for example `test_complete_returns_stable_contract` in `tests/test_api.py`.

**Variables:**
- Use `snake_case` for local variables, parameters, and instance attributes (`tools_path`, `intent_service`, `confidence_threshold`).
- Use uppercase `SNAKE_CASE` for module-level constants, including `PROJECT_ROOT`, `DEFAULT_TOOLS_PATH`, `DEFAULT_CONFIDENCE_THRESHOLD`, and `REFUSAL_REPLY` in `app/main.py` and `app/needle_service.py`.

**Types:**
- Use `PascalCase` for classes and Pydantic models: `NeedleIntentService`, `CompleteRequest`, and `CompleteResponse`.
- Use Pydantic field names that match the API's `snake_case` JSON contract, including `session_id` and `needs_clarification` in `app/schemas.py`.

## Code Style

**Formatting:**
- No formatter is configured in `pyproject.toml` or repository root configuration.
- Follow existing four-space indentation, one blank line between top-level declarations, and compact line wrapping. Long signatures and structured literals are split across lines as in `app/needle_service.py`.
- Include `from __future__ import annotations` at the beginning of application modules, as in every module under `app/`.
- Add concise docstrings for public or non-obvious helpers, such as `create_app` in `app/main.py` and `load_tools` in `app/config.py`.

**Linting:**
- No linter configuration is detected. Match the patterns in the closest module instead of introducing tool-specific formatting.
- Retain type annotations on production functions and methods. Tests use lightweight unannotated fakes and helpers where that improves readability.

## Import Organization

**Order:**
1. Future imports, where used (`from __future__ import annotations`).
2. Python standard-library imports (`json`, `logging`, `os`, `Path`, `Lock`, `Any`).
3. Third-party imports (`fastapi`, `pydantic`, `needle`, `pytest`).
4. Same-package relative imports in application modules (`from .config import ...`).

Separate each import group with a blank line, as in `app/main.py`, `app/schemas.py`, and `tests/test_service.py`.

**Path Aliases:**
- No import aliases or `src/` layout are configured. Application code imports siblings relatively; tests import application modules via the `app` package.

## Error Handling

**Patterns:**
- Convert expected configuration failures into `ValueError` with contextual messages in `app/config.py`; preserve the original exception with `raise ... from exc`.
- In `app/main.py`, translate `ValueError` raised while constructing or using the service into a FastAPI `HTTPException(status_code=500, detail=...)`.
- For unexpected request-processing failures, log the exception with `logging.exception` and return a stable generic 500 detail. Do not expose an exception traceback to API callers.
- Represent model uncertainty as a normal response contract (`intent=None`, `needs_clarification=True`, and a user-facing `reply`) in `app/needle_service.py`, rather than raising an exception.
- Validate untrusted tool catalog data before use through `validate_tools` in `app/config.py` and the `tools` Pydantic validator in `app/schemas.py`.

## Logging

**Framework:** Python standard-library `logging`.

**Patterns:**
- Log only unexpected request failures at the HTTP boundary with `logging.exception` in `app/main.py`.
- Preserve successful and expected model-refusal paths as structured API responses; do not log them as errors.

## Comments

**When to Comment:**
- Use comments for non-obvious invariants and externally imposed behavior. The lock explanation in `app/main.py` documents Needle's globally active tool catalog, and the comment in `app/needle_service.py` explains the special optional-enum clarification rule.
- Avoid comments that restate code; use descriptive names and concise docstrings instead.

**JSDoc/TSDoc:**
- Not applicable. Python docstrings are used sparingly for public functions, class purpose, and behavior that is not obvious from the signature.

## Function Design

**Size:**
- Keep route handlers thin. `complete` in `app/main.py` coordinates lazy construction, locking, HTTP translation, and delegates intent rules to `NeedleIntentService`.
- Keep reusable parsing and validation rules in focused helpers (`validate_tools`, `_tool`, `_missing_arguments`, `_missing_reply`) rather than embedding them in route handlers.

**Parameters:**
- Use explicit typed parameters and optional union types where a dependency can be injected, as in `create_app(service: NeedleIntentService | Any | None = None, tools_path: str | None = None)`.
- Pass model tool catalogs as `list[dict[str, Any]]` because they are JSON-schema-shaped data.

**Return Values:**
- Return concrete typed values from application functions: `FastAPI`, `list[dict[str, Any]]`, `dict[str, Any]`, or Pydantic response models.
- Preserve the complete stable response shape (`intent`, `arguments`, `confidence`, `needs_clarification`, `reply`, `raw`) from `NeedleIntentService.complete` through `CompleteResponse`.

## Module Design

**Exports:**
- Modules expose direct functions and classes; no explicit `__all__` declarations are used.
- Keep concerns separated: routing/application creation in `app/main.py`, request/response schema validation in `app/schemas.py`, catalog loading in `app/config.py`, and model/fallback interpretation in `app/needle_service.py`.

**Barrel Files:**
- Not used. `app/__init__.py` is present but does not aggregate exports.

---

*Convention analysis: 2026-08-31*
