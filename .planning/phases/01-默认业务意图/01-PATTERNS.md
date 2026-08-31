# Phase 01: 默认业务意图 - Pattern Map

**Mapped:** 2026-08-31  
**Files analyzed:** 2  
**Analogs found:** 2 / 2

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `app/needle_service.py` | service | request-response | `app/needle_service.py` | exact (extend the existing intent-validation dispatch) |
| `tests/test_service.py` | test | request-response | `tests/test_service.py` | exact (extend the FakeNeedle service regression suite) |

## Pattern Assignments

### `app/needle_service.py` (service, request-response)

**Analog:** `app/needle_service.py`

The two gaps belong in the existing `NeedleIntentService.complete()` validation pipeline: model output is collected, fallback calls are normalized, an invalid/unavailable call is converted to the six-field clarification contract, and only then a recognized intent is serialized. Keep route and schema code unchanged.

**Imports and constants pattern** (`app/needle_service.py:1-19`):

```python
from __future__ import annotations

import ipaddress
import re
from typing import Any

import needle


SECURITY_ACTIONS = ("新增", "删除")
SECURITY_ARGUMENTS = ("action", "port", "ip")
SUPPORTED_SCOPE_REPLY = (
    "当前只支持同步学分和修改安全组。例如：同步好医生学分；"
    "新增安全组规则，端口 1433/1434，IP 192.0.2.1。"
)
```

**Dispatch and clarification-boundary pattern** (`app/needle_service.py:34-62`):

```python
raw = self.agent.complete(text)
confidence = raw.get("confidence")
if self._contains_legacy_command(text):
    return self._clarification(raw, confidence, SUPPORTED_SCOPE_REPLY)
calls = raw.get("function_calls") or []
call = calls[0] if calls else self._fallback_call(text)
is_fallback = bool(call and call.get("_fallback"))

if not isinstance(call, dict) or not isinstance(call.get("name"), str):
    reply = CREDIT_CLARIFICATION_REPLY if self._credit_related(text) else REFUSAL_REPLY
    return self._clarification(raw, confidence, reply)

validation_reply = self._validation_reply(text, call, is_fallback)
if validation_reply:
    return self._clarification(raw, confidence, validation_reply)
```

Plan the whitelist check before the `modify_security_group` specialization so all named model calls pass the current `self.tools` catalog boundary. Extend the same validation helper (or a tightly adjacent helper) with the explicit security-group text predicate, then call `_security_group_response()` only after that validation permits it.

**Catalog membership pattern** (`app/needle_service.py:204-220` and `238-246`):

```python
def _validation_reply(self, text: str, call: dict[str, Any], is_fallback: bool) -> str | None:
    name = call["name"]
    if self._tool(name) is None:
        return SUPPORTED_SCOPE_REPLY
    if name != "sync_credits":
        return None
    # intent-specific validation follows

def _tool(self, name: str) -> dict[str, Any] | None:
    return next((tool for tool in self.tools if tool.get("name") == name), None)
```

**Explicit text-to-action predicate pattern** (`app/needle_service.py:104-130` and `222-236`):

```python
def _fallback_call(self, text: str) -> dict[str, Any] | None:
    if self._is_credit_action(text):
        ...
    if "安全组" in text:
        return {
            "name": "modify_security_group",
            "arguments": self._security_group_arguments_from_text(text),
            "_fallback": True,
        }
    return None

def _security_group_arguments_from_text(self, text: str) -> dict[str, str]:
    arguments: dict[str, str] = {}
    action = next((value for value in SECURITY_ACTIONS if value in text), None)
    if action:
        arguments["action"] = action
    return arguments
```

Use exact substring checks consistent with the existing limited Chinese-command grammar: require `"安全组" in text` and require the model call's validated/declared `action` exact value (`"新增"` or `"删除"`) to be present in the input. A missing, unrelated, or opposite action must return the existing clarification contract rather than a complete security-group suggestion.

**Security-group normalization and safe partial reply pattern** (`app/needle_service.py:136-180`):

```python
arguments = call.get("arguments")
source = arguments if isinstance(arguments, dict) else {}
valid_arguments: dict[str, str] = {}
problems: list[str] = []

action = source.get("action")
if action in SECURITY_ACTIONS:
    valid_arguments["action"] = action
else:
    problems.append("操作")

if problems:
    return {
        "intent": "modify_security_group",
        "arguments": valid_arguments,
        "confidence": confidence,
        "needs_clarification": True,
        "reply": self._security_group_clarification(problems),
        "raw": raw,
    }
```

Do not alter this argument-format behavior for valid explicit calls: it deliberately retains valid fields while asking for correction and preserves the six response fields.

### `tests/test_service.py` (test, request-response)

**Analog:** `tests/test_service.py`

Add regressions beside the current model-suggestion tests, using the existing `FakeNeedle` and `monkeypatch` isolation rather than invoking Needle assets or the HTTP layer.

**Fake model fixture pattern** (`tests/test_service.py:48-61`):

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

For the catalog-bypass regression, retain this fake and instantiate `NeedleIntentService` directly with a deliberately non-security-group catalog; the test must prove that a complete model `modify_security_group` call is not exposed.

**Six-field clarification assertion pattern** (`tests/test_service.py:14-19`):

```python
def assert_clarification(result):
    assert set(result) == RESPONSE_FIELDS
    assert result["intent"] is None
    assert result["arguments"] == {}
    assert result["needs_clarification"] is True
    assert result["reply"]
```

Use this helper for every rejected model-suggestion branch and add an assertion that the supported-scope response gives both supported examples where relevant.

**Parameterized negative-model regression pattern** (`tests/test_service.py:107-134`):

```python
@pytest.mark.parametrize("name", ("set_volume", "stop_playback", "unknown_intent"))
def test_model_call_outside_catalog_is_not_serialized(name, monkeypatch):
    service = service_with(
        {"type": "call", "confidence": 0.92, "function_calls": [{"name": name, "arguments": {}}]},
        monkeypatch,
    )

    result = service.complete("处理请求")

    assert_clarification(result)
    assert "同步好医生学分" in result["reply"]
```

Mirror this shape for: (1) a complete security-group model call absent from a custom catalog, and (2) explicit-invalid-input model calls, including unrelated text and the action opposite to the model call. Each must assert `intent is None`, empty arguments, and `needs_clarification is True` so no suggestion is accidentally serializable.

**Existing positive control pattern** (`tests/test_service.py:176-195`):

```python
result = service.complete("删除安全组，端口 1433/1434，IP 192.0.2.1")

assert result["intent"] == "modify_security_group"
assert result["arguments"] == {"action": "删除", "port": "1433/1434", "ip": "192.0.2.1"}
assert result["needs_clarification"] is False
```

Keep this test passing to establish that the gate permits a model response only when the input explicitly contains `安全组` and the same action.

## Shared Patterns

### Current-catalog allowlist

**Source:** `app/needle_service.py:204-207,238-239`  
**Apply to:** Every named model or fallback call before intent-specific serialization.

```python
name = call["name"]
if self._tool(name) is None:
    return SUPPORTED_SCOPE_REPLY

def _tool(self, name: str) -> dict[str, Any] | None:
    return next((tool for tool in self.tools if tool.get("name") == name), None)
```

### Safe refusal response contract

**Source:** `app/needle_service.py:94-102`  
**Apply to:** Any catalog or text-policy rejection.

```python
return {
    "intent": None,
    "arguments": {},
    "confidence": confidence,
    "needs_clarification": True,
    "reply": reply,
    "raw": raw,
}
```

### Isolated inference tests

**Source:** `tests/test_service.py:48-61`  
**Apply to:** Both gap regressions.

Tests patch `app.needle_service.needle.Needle` with `FakeNeedle`; they assert observable output and never download or invoke model assets.

## No Analog Found

None. Both required changes extend established service and pytest patterns; no new module, route, schema, configuration format, or external dependency is needed.

## Metadata

**Analog search scope:** `app/`, `tests/`, `config/`  
**Files scanned:** 5  
**Pattern extraction date:** 2026-08-31
