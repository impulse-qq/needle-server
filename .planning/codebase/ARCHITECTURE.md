<!-- refreshed: 2026-08-31 -->
# Architecture

**Analysis Date:** 2026-08-31

## System Overview

```text
┌─────────────────────────────────────────────────────────────┐
│                       HTTP API layer                          │
│                     `app/main.py`                             │
├──────────────────┬──────────────────┬───────────────────────┤
│ `/health`        │ `/v1/complete`  │ Pydantic contracts     │
│ `app/main.py`    │ `app/main.py`   │ `app/schemas.py`       │
└────────┬─────────┴────────┬─────────┴──────────┬────────────┘
         │                  │                     │
         │                  ▼                     │
         │      ┌───────────────────────────┐     │
         │      │ Intent orchestration       │     │
         │      │ `app/needle_service.py`    │◄────┘
         │      └─────────────┬─────────────┘
         │                    │
         ▼                    ▼
┌──────────────────────┐  ┌───────────────────────────────────┐
│ Tool catalog loader  │  │ Needle inference engine            │
│ `app/config.py`      │  │ external `needle` package          │
│ `config/tools.json`  │  └───────────────────────────────────┘
└──────────────────────┘
```

## Component Responsibilities

| Component | Responsibility | File |
|-----------|----------------|------|
| FastAPI application factory | Configures process-local state, routes, lazy default-service creation, serialization, and HTTP 500 translation. | `app/main.py` |
| Request and response contracts | Rejects unknown request fields, bounds input sizes, validates optional per-request catalogs, and fixes the public response shape. | `app/schemas.py` |
| Tool catalog loader | Reads JSON catalogs and validates the minimum schema required by the service. | `app/config.py` |
| Intent service | Calls Needle, normalizes the first function call, performs alias fallback and clarification decisions, and never executes business operations. | `app/needle_service.py` |
| Default catalog | Supplies the built-in allowed intent schemas and Chinese alias metadata. | `config/tools.json` |
| Contract and behavior tests | Test HTTP validation and service outcomes with fake Needle implementations. | `tests/test_api.py`, `tests/test_service.py` |

## Pattern Overview

**Overall:** Small layered FastAPI adapter around a stateful external inference engine.

**Key Characteristics:**
- Keep route handlers in `app/main.py` thin; business-adjacent interpretation belongs in `NeedleIntentService` in `app/needle_service.py`.
- Treat tool definitions as declarative JSON data in `config/tools.json`, loaded and minimally validated through `app/config.py`.
- Return an execution-free intent contract. The downstream Java caller owns authorization, strict argument validation, and actual business effects, as documented in `README.md`.
- Use an application-level `threading.Lock` because the external Needle engine has a globally active tool catalog.

## Layers

**HTTP and lifecycle layer:**
- Purpose: Expose health and completion endpoints and manage application-scoped dependencies.
- Location: `app/main.py`.
- Contains: `create_app`, the module-level `app`, endpoint functions, configured tool path, cached default service, and synchronization lock.
- Depends on: FastAPI, Pydantic contracts, catalog loader, and intent service.
- Used by: Uvicorn (`python -m app.main`), containers, and `TestClient` tests.

**Contract-validation layer:**
- Purpose: Define the inbound and outbound API shapes before inference starts or a response is sent.
- Location: `app/schemas.py`.
- Contains: `CompleteRequest` and `CompleteResponse` Pydantic models.
- Depends on: Pydantic and `validate_tools` from `app/config.py`.
- Used by: The `/v1/complete` route in `app/main.py`.

**Catalog layer:**
- Purpose: Supply intent schemas and validate only the structural invariants needed by the service.
- Location: `app/config.py` and `config/tools.json`.
- Contains: JSON loading, error conversion to `ValueError`, and required `name` / `parameters.properties` checks.
- Depends on: The filesystem and standard-library JSON parsing.
- Used by: Default service construction in `app/main.py`, request-catalog validation in `app/schemas.py`, and tests.

**Intent interpretation layer:**
- Purpose: Translate raw Needle output to the stable response contract, using configured aliases only when inference has no valid call.
- Location: `app/needle_service.py`.
- Contains: `NeedleIntentService`, confidence policy, fallback matching, tool lookup, missing-argument policy, and Chinese clarification/refusal messages.
- Depends on: External `needle` plus the supplied catalog.
- Used by: `app/main.py` and direct service tests.

## Data Flow

### Primary Request Path

1. FastAPI parses `POST /v1/complete` into `CompleteRequest`; Pydantic rejects extra fields, empty or overlong text, invalid request catalogs, and catalogs over 64 entries (`app/schemas.py:10`, `app/main.py:37`).
2. The endpoint acquires `app.state.needle_lock`; request-specific tools create a new `NeedleIntentService`, while default tools lazily load `config/tools.json` and cache one service instance (`app/main.py:43`).
3. `NeedleIntentService.complete` invokes `needle.Needle.complete`, selects its first function call, or checks catalog aliases if the model produced no valid call (`app/needle_service.py:24`).
4. The service checks missing parameters and the 0.75 confidence threshold, then emits `intent`, `arguments`, `confidence`, `needs_clarification`, `reply`, and `raw` (`app/needle_service.py:64`).
5. `CompleteResponse` serializes the returned mapping; unexpected service failures become generic HTTP 500 responses with server-side exception logging (`app/main.py:52`).

### Default Catalog Initialization

1. A request without `tools` finds no cached `app.state.intent_service` (`app/main.py:47`).
2. `load_tools` reads the path in `TOOLS_PATH` or the repository default and calls `validate_tools` (`app/main.py:49`, `app/config.py:8`).
3. `NeedleIntentService` stores the catalog and creates `needle.Needle(tools=tools)` once for later default-catalog requests (`app/main.py:50`, `app/needle_service.py:15`).

### Alias Fallback Flow

1. If Needle gives no valid named call, `_fallback_call` scans each configured tool's `aliases` against the original input (`app/needle_service.py:29`, `app/needle_service.py:81`).
2. For the first matching alias, enum values found in text are copied into arguments and the service marks the raw response as a fallback call (`app/needle_service.py:88`, `app/needle_service.py:43`).
3. Missing-argument logic can still request clarification, notably for `sync_credits` without `doctor` (`app/needle_service.py:101`).

**State Management:**
- `FastAPI.state` holds the optional injected/cached service, configured catalog path, and process-local lock in `app/main.py`.
- `NeedleIntentService` owns a catalog, confidence threshold, and external Needle instance in `app/needle_service.py`.
- Requests do not persist sessions; `session_id` is accepted by `CompleteRequest` but is not consumed by the current service (`app/schemas.py:14`).

## Key Abstractions

**Application factory:**
- Purpose: Creates independently testable FastAPI applications with injectable service and tool-path dependencies.
- Examples: `create_app` in `app/main.py`; test applications in `tests/test_api.py`.
- Pattern: Factory plus dependency injection through optional function arguments.

**Tool catalog:**
- Purpose: A list of JSON-schema-like mappings that constrains intent names, parameters, aliases, and enum values.
- Examples: `config/tools.json`, `load_tools` and `validate_tools` in `app/config.py`.
- Pattern: Data-driven behavior; catalog changes should remain out of service code unless a new policy is required.

**Intent contract:**
- Purpose: The stable boundary sent to the Java caller after inference.
- Examples: `CompleteResponse` in `app/schemas.py` and dict assembly in `app/needle_service.py`.
- Pattern: Pydantic boundary model over a normalized dictionary from the service.

**Needle intent service:**
- Purpose: Isolates dependency-specific output handling and policy decisions from HTTP concerns.
- Examples: `NeedleIntentService` in `app/needle_service.py`.
- Pattern: Stateful adapter/facade around `needle.Needle` with defensive normalization.

## Entry Points

**ASGI application:**
- Location: module-level `app` in `app/main.py`.
- Triggers: `uvicorn app.main:app` or ASGI hosting.
- Responsibilities: Exposes the application constructed with default configuration.

**Local executable module:**
- Location: `if __name__ == "__main__"` in `app/main.py`.
- Triggers: `python -m app.main`, used by `Dockerfile`.
- Responsibilities: Starts Uvicorn using `HOST`, `PORT`, and `LOG_LEVEL` environment configuration.

**Container entry point:**
- Location: `Dockerfile`.
- Triggers: Container startup.
- Responsibilities: Runs `python -m app.main` with production-oriented defaults and a container-local `TOOLS_PATH`.

## Architectural Constraints

- **Threading:** FastAPI endpoint code is synchronous. A `threading.Lock` in `app/main.py` serializes service construction and inference because Needle's tool catalog is globally active.
- **Global state:** `app` is a module-level default application in `app/main.py`; per-application mutable state lives under `app.state`. `DEFAULT_CONFIDENCE_THRESHOLD` and `REFUSAL_REPLY` in `app/needle_service.py` are module constants.
- **Catalog scope:** Request-supplied `tools` affect only that request because a fresh service is constructed under the lock; the default catalog service is cached in `app.state.intent_service` (`app/main.py:44`).
- **No business execution:** `app/needle_service.py` only returns suggestions. Any caller must enforce intent allowlists, argument types, and permissions before executing an action.
- **Circular imports:** Not detected. Dependencies flow `app/main.py` → `app/schemas.py` / `app/config.py` / `app/needle_service.py`, while `app/schemas.py` only imports `app/config.py`.

## Anti-Patterns

### Business execution in this service

**What happens:** An endpoint or `NeedleIntentService` method would execute a resolved intent directly.
**Why it's wrong:** Model output is explicitly advisory and cannot authorize actions; this would bypass the Java caller's validation and permission checks.
**Do this instead:** Return the existing `CompleteResponse` contract from `app/needle_service.py` and keep execution downstream, as specified in `README.md`.

### Reusing a request-specific catalog service

**What happens:** A service initialized with `request.tools` is stored in `app.state.intent_service` for future requests.
**Why it's wrong:** It would leak one caller's temporary catalog into other requests and is unsafe with Needle's global catalog behavior.
**Do this instead:** Retain the request-local construction branch in `app/main.py:44`; cache only the default catalog branch in `app/main.py:47`.

## Error Handling

**Strategy:** Validate input at the Pydantic boundary, normalize incomplete model results into safe clarification responses, and translate catalog or unexpected server failures to HTTP 500 without exposing internal details for unknown exceptions.

**Patterns:**
- `app/config.py` converts missing files and malformed JSON to descriptive `ValueError` instances.
- `app/main.py` maps `ValueError` to a 500 with its message and logs all other exceptions before returning a generic 500.
- `app/needle_service.py` returns a refusal/clarification contract instead of raising when Needle produces no usable function call.

## Cross-Cutting Concerns

**Logging:** `app/main.py` uses the standard `logging` module's `exception` call for unexpected inference failures.

**Validation:** `CompleteRequest` enforces request shape and bounds in `app/schemas.py`; `validate_tools` enforces minimum catalog shape in `app/config.py`; argument completeness and confidence policy are applied in `app/needle_service.py`.

**Authentication:** Not implemented in this service. The intended Java caller is responsible for user permissions before carrying out any returned intent (`README.md`).

---

*Architecture analysis: 2026-08-31*
