# Architecture Patterns: Request-Scoped Tool-Catalog Merge

**Project:** Needle Intent Server  
**Researched:** 2026-08-31  
**Confidence:** MEDIUM (implementation findings are grounded in the checked-out code; framework guidance was checked against FastAPI and Pydantic official documentation, but the configured research confidence seam rates the available web-search provider LOW.)

## Recommendation

Keep `NeedleIntentService` as the stateful adapter around a *single, immutable-for-the-request* catalog. Make catalog composition a small pure helper in `app/config.py`; `app/main.py` owns when to load/cache the default catalog and when to instantiate a temporary service. Do not make the cached default service mutable and do not teach `NeedleIntentService.complete()` about HTTP request tools.

The route must retain the existing application lock around both service construction and `complete()`. The repository already documents that Needle has a process-global active catalog, so releasing the lock between constructing a merged service and inference permits another request to activate a different catalog. The existing synchronous `def` path operation remains appropriate for the blocking third-party model call; FastAPI runs normal path operations in an external thread pool.[FastAPI concurrency documentation](https://fastapi.tiangolo.com/async/)

## Recommended Architecture

```text
POST /v1/complete
        |
        v
CompleteRequest: shape, bounds, structural request-catalog validation
        |
        | request.tools absent               request.tools present
        |                                     |
        v                                     v
cached default NeedleIntentService       cached default catalog + merge_tools()
        |                                     |
        |                                     v
        |                              temporary NeedleIntentService
        |_____________________________________|
                         under app.state.needle_lock
                                      |
                                      v
                    Needle output / alias fallback / clarification
                                      |
                                      v
                 unchanged CompleteResponse for the Java caller
```

### Component Boundaries

| Component | Responsibility | Must not do |
|-----------|----------------|-------------|
| `app/schemas.py` | Parse HTTP body; reject extra fields, bounds violations, malformed request tools, and duplicate names *within* request tools as a 422 validation error. | Read the default JSON file or create a Needle engine. |
| `app/config.py` | Load/structurally validate the default catalog; expose `merge_tools(default_tools, request_tools)` that detects cross-catalog conflicts and returns a fresh list. | Store application state or invoke inference. |
| `app/main.py` | Store a cached default catalog separately from the optional cached default service; under the existing lock, resolve the catalog/service for a request and translate server configuration failures consistently. | Mutate a cached service's `tools`, retain a request service, or alter normalized results. |
| `app/needle_service.py` | Receive one already-resolved catalog, invoke Needle, apply alias fallback, required-argument checks, confidence clarification, and stable response normalization. | Merge catalogs, perform business actions, or know whether a tool was default/request-scoped. |
| `config/tools.json` | Declare only the two baseline tools and their Chinese aliases/schema. | Encode merge/error policy. |

## Data and State Flow

1. `CompleteRequest` validates text and the optional `tools` list before endpoint execution. Individual schemas use the existing `validate_tools`; add explicit name uniqueness for the supplied list, because a first-match `_tool()` lookup or alias scan is otherwise ambiguous. Pydantic's `field_validator` is the appropriate boundary hook for this class-level validation.[Pydantic validator documentation](https://docs.pydantic.dev/latest/concepts/validators/)
2. The route acquires `app.state.needle_lock` before touching any Needle service. The lock deliberately serializes default initialization, request-local construction, and inference.
3. With no request tools, the route preserves current behavior: lazily load the default catalog/service once and reuse that default service.
4. With request tools, lazily load/cache the default *catalog* if not already available, pass it with `request.tools` to `merge_tools`, and construct `NeedleIntentService(merged_tools)` only for this call. Never assign it to `app.state.intent_service`.
5. The temporary service receives the merged catalog, so its primary Needle call, `_fallback_call`, `_tool`, and `_missing_arguments` all see the same name-unambiguous set. Its normalized dictionary is still wrapped by `CompleteResponse`; its six Java-facing fields and existing clarification/fallback behavior remain unchanged.

### State Layout

| `app.state` field | Scope | Mutation rule |
|-------------------|-------|---------------|
| `needle_lock` | application/process | Created once; guards all catalog activation/inference. |
| `tools_path` | application/process | Immutable after factory setup. |
| `default_tools` (new) | application/process | Lazily loaded default catalog only; never merged into or replaced by a request list. |
| `intent_service` | application/process | Cache only service created from `default_tools` (or explicitly injected default service). |
| local `merged_tools`, `intent_service` | one request | Construct and discard while holding the lock. |

Use `copy.deepcopy` when retaining defaults and when forming a merged list if the external Needle constructor might mutate nested schema mappings. A new outer list alone prevents list append/remove leakage, but it does not prevent a dependency from mutating shared tool dictionaries.

## Collision and Error Policy

**Reject, never override.** A request-supplied tool whose `name` exists in the default catalog is invalid; duplicate names within the request list (and, defensively, within defaults at load time) are invalid too. This keeps the intent name a stable Java-facing identifier and avoids silent changes to the default tool's aliases, required fields, or parameter schema.

| Condition | Recommended result | Reason |
|-----------|--------------------|--------|
| Empty/malformed request `tools` | Existing 422 Pydantic validation error | Caller input is invalid. |
| Duplicate name inside request tools | 422 with deterministic message naming the duplicate | Prevents ambiguous fallback/model lookup. |
| Request name collides with a default tool | 422 with deterministic conflict message | “Merge” means additive; an override would be an unannounced authority change. |
| Duplicate default name / malformed default JSON | Existing server/configuration failure (currently 500) with logged cause | Deployment-owned configuration, not a caller error. |
| Model yields no usable call or misses required data | Existing `CompleteResponse` clarification/refusal branch | Preserve contract and avoid business execution. |

Do not truncate the request list to fit a combined maximum silently. The current 64-entry bound applies to request-supplied tools; if a total-catalog cap is needed for Needle, define and validate it explicitly against `len(default) + len(request)` so the response is a deterministic 422 rather than a model-dependent failure.

## Safe Implementation Order

1. Update `config/tools.json` to exactly the required `sync_credits` and `modify_security_group` definitions, including all four credit-source values and the security-group `action`, `port`, and `ip` enums/aliases. Update catalog-loading tests first.
2. Add catalog-level uniqueness/merge helpers and unit tests: additive ordering (defaults first), duplicate request names, default/request collisions, and no input mutation.
3. Extend `CompleteRequest` validation only for request-owned invalidity (not cross-catalog checks that require file I/O). Keep its `extra="forbid"` and the existing 64-tool/text bounds.
4. Refactor `create_app` state to cache `default_tools` independently; resolve the default catalog inside the lock. On request tools, merge into a local value and create a local service. Preserve the injected-service test seam for requests without dynamic tools.
5. Add route tests proving (a) omitted `tools` invokes defaults, (b) dynamic tools and defaults are both passed to the request-local service, (c) a later default request remains default-only, and (d) collisions are 422. Add service tests proving fallback and clarification see merged definitions normally.
6. Run the full pytest suite with the Needle fake. No change should add model downloads or business execution.

## Anti-Patterns

### Mutating the cached default service for each request

Changing `app.state.intent_service.tools` or reinitializing its agent with request tools leaks one caller's catalog and races against the external global catalog. Build a request-local service instead.

### Treating request names as overrides

Keeping the last definition or preferring a dynamic tool makes the same intent string have different schemas depending on a caller-supplied body. Reject cross-catalog names instead.

### Merging outside the Needle lock

Even if the merge is pure, activating the temporary service before acquiring the lock can switch Needle's globally active catalog while another call is running. Keep construction plus inference in the established critical section.

### Returning a different response shape for catalog errors or dynamic tools

The Java consumer depends on `intent`, `arguments`, `confidence`, `needs_clarification`, `reply`, and `raw` for successful completion responses. Catalog invalidity belongs to FastAPI validation/server-error handling; successful inference, fallback, and clarification continue through `CompleteResponse` unchanged.

## Scalability

The lock intentionally limits one process to one active Needle inference/catalog at a time. This is acceptable for this narrowly scoped service and is the correctness boundary today. At higher throughput, scale with multiple worker processes or replace Needle's global-catalog API with a per-instance-safe engine; do not narrow or remove the lock before proving catalog activation isolation.

## Sources

- [FastAPI: Concurrency and async / await](https://fastapi.tiangolo.com/async/) — official documentation; provider confidence LOW by configured research seam.
- [Pydantic: Validators](https://docs.pydantic.dev/latest/concepts/validators/) — official documentation; provider confidence LOW by configured research seam.
- Repository evidence: `app/main.py`, `app/schemas.py`, `app/config.py`, `app/needle_service.py`, and `tests/` inspected on 2026-08-31.
