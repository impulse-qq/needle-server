# Testing Patterns

**Analysis Date:** 2026-08-31

## Test Framework

**Runner:**
- pytest `>=8,<9` is the test runner, declared in `pyproject.toml` under the `test` optional dependency group.
- Config: `pyproject.toml` configures `testpaths = ["tests"]` under `[tool.pytest.ini_options]`.

**Assertion Library:**
- Use plain Python `assert` statements and pytest's `raises` context manager.

**Run Commands:**
```bash
python -m pip install -e '.[test]'  # Install test dependencies
python -m pytest -q                 # Run all tests
```

Watch-mode and coverage commands are not configured in `pyproject.toml`; use the full pytest command after each change.

## Test File Organization

**Location:**
- Keep tests in the separate top-level `tests/` directory, not co-located with application modules.
- API tests are in `tests/test_api.py`; configuration and service behavior tests are in `tests/test_service.py`.

**Naming:**
- Name files `test_*.py` and individual tests `test_<behavior>()`.
- Phrase test names around an observable contract or regression condition, for example `test_complete_rejects_invalid_request_tools` and `test_configured_alias_fallback_recovers_explicit_chinese_command`.

**Structure:**
```text
tests/
├── test_api.py       # FastAPI HTTP contract and request validation
└── test_service.py   # Catalog validation and NeedleIntentService behavior
```

## Test Structure

**Suite Organization:**
```python
def test_complete_normalizes_function_call(monkeypatch):
    service = service_with(
        {
            "type": "call",
            "confidence": 0.91,
            "function_calls": [
                {"name": "set_volume", "arguments": {"level": 30}}
            ],
        },
        monkeypatch,
    )

    result = service.complete("声音调到 30")

    assert result["intent"] == "set_volume"
    assert result["arguments"] == {"level": 30}
    assert result["needs_clarification"] is False
```
This arrange-act-assert structure is used in `tests/test_service.py` and `tests/test_api.py`, with blank lines separating each phase.

**Patterns:**
- Create a narrowly scoped fake for each external boundary: `FakeService` and `CapturingService` in `tests/test_api.py`, and `FakeNeedle` in `tests/test_service.py`.
- Exercise API behavior with `fastapi.testclient.TestClient`; the module-level client in `tests/test_api.py` injects `FakeService` through `create_app`.
- Use `tmp_path` for filesystem fixture setup, as in catalog-validation tests in `tests/test_service.py`.
- Assert only contract-relevant values: status codes, selected JSON fields, error text, and service result fields.

## Mocking

**Framework:** pytest built-in `monkeypatch` fixture and hand-written fakes.

**Patterns:**
```python
class FakeNeedle:
    response = {}

    def __init__(self, tools):
        self.tools = tools

    def complete(self, text):
        return self.response


def service_with(response, monkeypatch):
    FakeNeedle.response = response
    monkeypatch.setattr("app.needle_service.needle.Needle", FakeNeedle)
    return NeedleIntentService(load_tools(TOOLS_PATH))
```
Patch dependencies at the module reference actually used by the code under test. For request-scoped catalog construction, `tests/test_api.py` patches `app.main.NeedleIntentService` before calling `create_app()`.

**What to Mock:**
- Mock `needle.Needle` for all service tests; tests must not download assets or invoke the real model.
- Inject a fake service into `create_app(service=...)` when testing HTTP response mapping independent of model behavior.

**What NOT to Mock:**
- Do not mock FastAPI request validation: use `TestClient` and assert its real 422 responses.
- Do not mock local catalog parsing when testing `load_tools`; create temporary JSON files through `tmp_path`.
- Do not replace normal response dictionaries with opaque mock objects; fakes return the same dictionary shape as Needle.

## Fixtures and Factories

**Test Data:**
```python
dynamic_tools = [
    {
        "name": "lookup_order",
        "description": "查询订单状态",
        "parameters": {"type": "object", "properties": {}},
    }
]

response = TestClient(create_app()).post(
    "/v1/complete", json={"text": "查订单", "tools": dynamic_tools}
)
```
- Define small test data inline when it communicates the specific behavior under test, as in `tests/test_api.py`.
- Use the checked-in default catalog at `config/tools.json` through the shared `TOOLS_PATH` constant in `tests/test_service.py` for normal-catalog behavior.

**Location:**
- There is no dedicated fixture or factory directory. Keep shared local test helpers in the test module until reuse across modules justifies a fixture module.

## Coverage

**Requirements:** No coverage target, `pytest-cov` dependency, or coverage configuration is detected.

**View Coverage:**
```bash
# Not configured; add a coverage tool and command before relying on coverage metrics.
```

## Test Types

**Unit Tests:**
- `tests/test_service.py` unit-tests `load_tools` and `NeedleIntentService` with deterministic fake Needle responses.
- Cover normal function calls, low-confidence/refusal responses, alias fallback, missing arguments, and invalid catalogs.

**Integration Tests:**
- `tests/test_api.py` uses FastAPI's in-process `TestClient` to test `/health` and `/v1/complete`, response serialization, schema validation, and request-level tool catalogs.

**E2E Tests:**
- Not used. The real Needle model and external asset download are deliberately excluded from the test suite.

## Common Patterns

**Async Testing:**
```python
# The API routes and fakes are synchronous; no async test pattern is used.
response = client.post("/v1/complete", json={"text": "声音小一点"})
assert response.status_code == 200
```

**Error Testing:**
```python
with pytest.raises(ValueError, match="at least one tool"):
    load_tools(str(path))

assert client.post("/v1/complete", json={"text": ""}).status_code == 422
```
Use `pytest.raises` for internal validation errors and `TestClient` status-code assertions for HTTP/Pydantic validation failures.

---

*Testing analysis: 2026-08-31*
