# Technology Stack

**Project:** Needle Intent Server
**Researched:** 2026-08-31

## Recommended Stack

### Core Framework

| Technology | Version | Purpose | Why |
|---|---:|---|---|
| Python | >=3.11 | Service implementation | The existing baseline has all the needed primitives (`json`, `pathlib`, `copy`, typing); this change needs no new runtime dependency. |
| FastAPI | >=0.115,<1 | HTTP request boundary | Keep `CompleteRequest` as the POST body model. FastAPI validates a Pydantic request-body model and returns validation errors before route execution. |
| Pydantic | >=2.9,<3 | Request/response validation | Keep `ConfigDict(extra="forbid")`, `Field(max_length=64)`, and a post-parse `@field_validator("tools")`; Pydantic v2 explicitly supports field validators for custom integrity checks. |
| cactus-needle | >=2.0.8 | Intent/tool-call inference | Keep the `Needle(tools=raw_json_schema_tools)` plus `complete()` adapter. Needle documents raw JSON Schema dictionaries as a supported tool form, while `complete()` leaves business execution to this service's caller. |

### Database

| Technology | Version | Purpose | Why |
|---|---:|---|---|
| None | — | — | Default tools are versioned JSON data and request tools are explicitly one-request inputs; persistence is out of scope. |

### Infrastructure

| Technology | Version | Purpose | Why |
|---|---:|---|---|
| `config/tools.json` | JSON | Default catalog | Keep declarative tool data out of request handling. Replace the current media tools with only `sync_credits` and `modify_security_group`. |
| `threading.Lock` | stdlib | Needle catalog safety | Retain the existing lock around construction and inference because the local architecture records Needle's active catalog as global. |
| pytest + FastAPI `TestClient` | pytest >=8,<9; httpx >=0.27,<1 | Regression tests | Retain the existing synchronous `TestClient` tests. FastAPI documents it as HTTPX-backed and directly usable with ordinary pytest functions. |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---|---:|---|---|
| `json` / `pathlib` | stdlib | Load the default catalog | Continue using them in `app.config`; do not add a configuration framework. |
| `copy.deepcopy` | stdlib | Defensive default-catalog isolation | Use only if the merge helper passes default tool dictionaries into a component that might mutate them. A shallow list copy still shares nested schemas; `deepcopy` recursively separates nested mutable objects. |
| `collections.abc` | stdlib | Optional narrow input typing | Use `Mapping` only if the catalog validator is strengthened; the public request model can remain `list[dict[str, Any]]` to avoid a contract expansion. |

## Prescriptive Implementation

1. Keep a single `merge_tools(default_tools, request_tools)` helper in `app.config`. It validates each catalog, concatenates defaults before request tools, and validates the resulting names are globally unique.
2. On a request with `tools`, load the default catalog inside the existing lock, call the helper, then construct a fresh `NeedleIntentService(merged_tools)`. Never cache that service in `app.state`.
3. Use **reject-on-conflict** semantics: any duplicate `name`, whether within defaults, within request tools, or across the two, is a validation error. Do not silently choose a winner: an override could silently change the meaning and argument schema of a security-sensitive intent. Because this is a request-model validation error, expose it as the existing FastAPI/Pydantic `422`, not as a service `500`.
4. Preserve deterministic catalog order (defaults, then request tools). It keeps fallback alias selection stable and makes tests exact. With the two defaults plus at most 64 request tools, Needle's documented retrieval behavior applies once a catalog exceeds five tools; it renders a selected subset, so tool names/descriptions/aliases must be concise and distinct.
5. Keep the current response contract unchanged. `complete()` is appropriate because it returns a call for this adapter to normalize; never use Needle's `run()`, which executes Python tool functions as part of its agent loop.

## Default Catalog Shape

Use raw JSON Schema dictionaries, matching the existing format and Needle's official examples:

- `sync_credits`: Chinese description/aliases; `doctor` is a string enum of `好医生`, `华医网`, `医博士`, and `医博云`. Treat it as required at clarification time so a platform-free request is actionable only after follow-up.
- `modify_security_group`: Chinese description/aliases; `action` enum `新增`/`删除`, `port` enum or integer constraint restricted to `1433`/`1434`, and `ip` constrained to the supplied value `114.224.37.236`. Mark all three required in JSON Schema. The downstream Java caller must still authorize and validate every returned value before any real change.

## Test Plan

Use fake Needle/services and FastAPI `TestClient`; do not download model assets.

| Test | Assertion |
|---|---|
| Default catalog | Loader returns exactly `sync_credits` and `modify_security_group`; their enum values and required fields match the contract. |
| No request tools | One request constructs/uses a service with the default catalog. |
| Merge behavior | A request with `lookup_order` produces a freshly constructed service whose tools are `[sync_credits, modify_security_group, lookup_order]`, in that order. |
| Isolation | A subsequent no-tools request still uses the cached default service; a second dynamic request contains only defaults plus its own tool, never an earlier request's tool. |
| Collision | Dynamic `sync_credits`, duplicate dynamic names, and malformed tools return 422 and do not call Needle. |
| Clarification/fallback | Missing credit source asks for all four sources; missing security-group fields request the missing fields; aliases and enums normalize to the expected intent/arguments. |
| Public contract | All new paths retain `intent`, `arguments`, `confidence`, `needs_clarification`, `reply`, and `raw`. |

## Alternatives Considered

| Category | Recommended | Alternative | Why Not |
|---|---|---|---|
| Merge conflicts | Reject duplicate names | Request tool overrides default | Overrides make the advertised baseline unstable and can alter a security-group intent without callers noticing. |
| Model invocation | `Needle.complete()` | `Needle.run()` | `run()` executes callable Python tools; this service must return an advisory contract only. |
| Schema layer | Existing dict-based catalog | Introduce Pydantic models for every tool schema | The catalog is intentionally extensible through request JSON; a full internal schema hierarchy adds scope without increasing this boundary's safety beyond a strengthened validator. |
| State | Fresh dynamic service + cached default service | Cache dynamic merged services | Caching leaks request-scoped catalog state and conflicts with isolation requirements. |
| Dependencies | Standard library merge helper | Third-party deep-merge/config package | Tool catalogs need only ordered concatenation plus duplicate detection; a deep merge has ambiguous, unsafe semantics for JSON Schemas. |

## Sources

- [Needle API documentation](https://github.com/cactus-compute/needle/blob/main/doc/apis.md) — raw JSON-schema tool definitions, `complete()` versus `run()`, confidence and retrieval behavior. **HIGH** (official project documentation).
- [cactus-needle 2.0.8 release metadata](https://pypi.org/project/cactus-needle/2.0.8/) — Python compatibility and current release context; newer patch releases exist, so do not broaden the dependency range as part of this feature. **HIGH** (PyPI publisher metadata).
- [FastAPI request-body documentation](https://fastapi.tiangolo.com/tutorial/body/) and [testing documentation](https://fastapi.tiangolo.com/tutorial/testing/) — Pydantic request-body validation and TestClient/pytest pattern. **HIGH** (official documentation).
- [Pydantic validators](https://pydantic.dev/docs/validation/latest/concepts/validators/) and [configuration](https://pydantic.dev/docs/validation/latest/api/pydantic/config/) — field validation and `extra="forbid"` behavior. **HIGH** (official documentation).
- [Python 3.11 `copy` documentation](https://docs.python.org/3.11/library/copy.html) — shallow versus deep-copy semantics. **HIGH** (official documentation).

## Confidence

**HIGH.** The recommendation is constrained by the checked-in Python 3.11/FastAPI/Pydantic implementation and tests, and the time-sensitive Needle API behavior was verified against its official repository and PyPI metadata on 2026-08-31. The only implementation choice left for the roadmap is whether defensive deep copying is needed; use it if inspection or a regression test shows Needle mutates nested input schemas, otherwise a new merged list is sufficient because request data is ephemeral.
