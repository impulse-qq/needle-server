# Codebase Concerns

**Analysis Date:** 2026-08-31

## Tech Debt

**Special-case intent completion:**
- Issue: Missing-argument behavior for `sync_credits` is hard-coded instead of being derived from the tool schema; every other tool relies only on `parameters.required`.
- Files: `app/needle_service.py:101`, `app/needle_service.py:109`, `config/tools.json:2`
- Impact: Adding another intent that needs a friendly prompt requires editing service code, and a renamed or removed `sync_credits` tool leaves stale behavior in the generic service.
- Fix approach: Express required-at-execution fields and clarification copy in catalog metadata, then resolve missing fields and prompts generically in `NeedleIntentService`.

**Weak tool-schema validation:**
- Issue: `validate_tools` verifies only that a tool has a nonblank name, a `parameters` object, and object `properties`; it does not validate uniqueness, JSON Schema `type`, `required` shape, property schemas, aliases, or schema limits.
- Files: `app/config.py:21`, `app/schemas.py:17`, `config/tools.json:2`
- Impact: A malformed deployment catalog or request-scoped catalog can reach `needle.Needle`, fail during inference, or produce ambiguous intent lookup when names are duplicated.
- Fix approach: Define strict Pydantic models for the supported schema subset, reject duplicate names and invalid required-property relationships, and test the accepted/rejected catalog contract.

**Unpinned runtime resolution:**
- Issue: Direct dependencies use open-ended lower bounds and the repository has no lockfile.
- Files: `pyproject.toml:5`, `requirements.txt:1`, `Dockerfile:12`
- Impact: Rebuilds can install different Needle, FastAPI, Uvicorn, or Pydantic releases, changing API or model-adapter behavior without a repository change.
- Fix approach: Maintain a generated, reviewed lockfile or fully pinned deployment requirements file; use it for Docker builds and CI.

## Known Bugs

**Unrecognized model intent can be returned as executable:**
- Symptoms: A model result with any string `name` is accepted; when `_tool` cannot find that name, `_missing_arguments` returns no missing fields and the response can have `needs_clarification: false`.
- Files: `app/needle_service.py:58`, `app/needle_service.py:98`, `app/needle_service.py:101`
- Trigger: Make Needle return a call whose `name` is absent from the active catalog with a non-low or non-numeric confidence.
- Workaround: Downstream Java callers must enforce their allowlist as documented in `README.md:137`; service-side code should instead refuse unknown intents before responding.

**Model arguments bypass catalog constraints:**
- Symptoms: Returned `arguments` are passed through without checking that they are an object or satisfy configured types, enum values, numeric bounds, or unknown-property rules.
- Files: `app/needle_service.py:59`, `app/needle_service.py:64`, `config/tools.json:21`
- Trigger: Make Needle return `set_volume` with a string, an out-of-range level, or additional arguments.
- Workaround: The documented Java validation in `README.md:137` limits downstream execution risk; validate the selected tool's arguments server-side and return a clarification or refusal on invalid output.

## Security Considerations

**Unauthenticated network-facing inference endpoint:**
- Risk: The default process listens on all interfaces and exposes `/v1/complete` without application authentication, authorization, rate limiting, or request identity enforcement.
- Files: `app/main.py:37`, `app/main.py:70`, `README.md:152`
- Current mitigation: The service does not execute business actions and documents that the Java caller must enforce intent, parameter, and permission checks in `README.md:137`.
- Recommendations: Bind privately by default or put the service behind an authenticated gateway, enforce rate/size/concurrency limits, and forward authenticated caller context only when required.

**Caller-controlled tool catalogs consume model resources:**
- Risk: Any client can submit up to 64 arbitrary tool dictionaries, which cause a new `NeedleIntentService` and model adapter construction while holding the global lock.
- Files: `app/schemas.py:15`, `app/main.py:43`, `app/main.py:44`, `app/needle_service.py:15`
- Current mitigation: Request text and tool-count bounds exist, and `validate_tools` rejects empty/basic-malformed catalogs in `app/schemas.py:17`.
- Recommendations: Restrict request-level catalogs to trusted callers or server-side catalog IDs, validate schema complexity and total payload size, and meter or rate-limit expensive requests.

**Raw model output is exposed to clients:**
- Risk: The response returns the full untyped `raw` adapter result, potentially leaking provider/model internals and increasing response size outside a stable public contract.
- Files: `app/needle_service.py:40`, `app/needle_service.py:78`, `app/schemas.py:31`
- Current mitigation: Fallback results replace raw output with a small synthesized structure in `app/needle_service.py:43`.
- Recommendations: Make raw output opt-in for trusted diagnostics, redact/size-limit it, and keep the public response to the documented stable fields.

## Performance Bottlenecks

**Single-process serialized inference:**
- Problem: Construction and every Needle inference execute under one process-wide `threading.Lock`.
- Files: `app/main.py:31`, `app/main.py:43`, `README.md:85`
- Cause: Needle holds its active tool catalog globally, so concurrent requests may otherwise switch catalogs during inference.
- Improvement path: Measure model latency and queue depth, then isolate catalogs per worker/process or use a model API that supports per-request catalogs; retain bounded concurrency and overload responses.

**No inference timeout or cancellation boundary:**
- Problem: The synchronous endpoint waits indefinitely for `needle.Needle.complete` once it owns the lock.
- Files: `app/main.py:38`, `app/main.py:43`, `app/needle_service.py:24`
- Cause: Neither application code nor the Uvicorn invocation configures a request/model timeout.
- Improvement path: Set gateway and worker timeouts, bound model execution where the Needle API permits it, and return a retry-safe 5xx/503 on timeout.

## Fragile Areas

**Global Needle adapter integration:**
- Files: `app/main.py:40`, `app/main.py:43`, `app/needle_service.py:22`
- Why fragile: Correctness depends on the undocumented-in-this-repository global catalog behavior of a third-party dependency; the lock protects only one application process and does not cover multiple Uvicorn workers.
- Safe modification: Preserve construction-plus-inference atomicity until Needle's thread/process semantics are verified; add concurrency and multi-worker integration tests before changing the lifecycle.
- Test coverage: Tests mock `needle.Needle` and cover only single-request paths in `tests/test_api.py:98` and `tests/test_service.py:39`.

**Fallback alias matching:**
- Files: `app/needle_service.py:81`, `config/tools.json:5`, `tests/test_service.py:106`
- Why fragile: A first substring match wins in catalog order, aliases have no validation, and enum extraction is a raw substring check; overlapping aliases or enum values can classify a longer phrase incorrectly.
- Safe modification: Normalize text deliberately, define precedence/word-boundary rules in catalog metadata, reject overlapping aliases where inappropriate, and test collision cases.
- Test coverage: Positive recovery and missing-enum cases are covered, but collisions, empty/non-string aliases, and dynamic-catalog aliases are untested in `tests/test_service.py:106`.

## Scaling Limits

**Per-process inference capacity:**
- Current capacity: One active Needle construction/inference operation per application process because of `app.state.needle_lock`.
- Limit: Requests queue behind model initialization and inference; request-specific catalogs also construct a service each time.
- Scaling path: Operate multiple isolated service processes behind a load balancer after confirming model cache and memory requirements, and use backpressure to prevent an unbounded waiting queue.

## Dependencies at Risk

**Needle adapter dependency:**
- Risk: `cactus-needle` is the core inference integration but is specified only as `>=2.0.8`; its API, global catalog behavior, model downloads, and telemetry behavior are assumed by the application.
- Files: `pyproject.toml:7`, `requirements.txt:1`, `app/needle_service.py:5`, `Dockerfile:12`
- Impact: A dependency update can break service startup, inference normalization, concurrency safety, or image reproducibility.
- Migration plan: Pin and smoke-test a known version, wrap the library behind a narrow adapter, and provide a fake adapter fixture for compatibility tests.

## Missing Critical Features

**Operational readiness endpoint and metrics:**
- Problem: `/health` always returns OK and does not report whether the configured catalog can load or whether Needle has initialized; no request latency, errors, queue depth, or model status metrics are emitted.
- Files: `app/main.py:33`, `app/main.py:48`, `README.md:23`
- Blocks: Reliable orchestration readiness checks and diagnosis of slow or failing inference in production.

**Session handling contract:**
- Problem: `session_id` is validated but unused, and no conversation state, correlation logging, or documented no-op guarantee exists in implementation.
- Files: `app/schemas.py:14`, `app/main.py:38`, `README.md:48`
- Blocks: Callers cannot rely on the field for multi-turn clarification or traceability.

## Test Coverage Gaps

**Error and startup paths:**
- What's not tested: Missing/invalid `TOOLS_PATH`, Needle construction failures, inference exceptions, and the resulting error response/logging behavior.
- Files: `app/main.py:47`, `app/main.py:53`, `app/config.py:8`, `tests/test_api.py:39`
- Risk: Deployment configuration or adapter failures can yield unexpected status codes or masked diagnostics without regression detection.
- Priority: High

**Output-validation and trust boundaries:**
- What's not tested: Unknown model intents, malformed/non-object arguments, enum/range violations, multiple function calls, and raw-response size/redaction behavior.
- Files: `app/needle_service.py:25`, `app/needle_service.py:58`, `app/schemas.py:25`, `tests/test_service.py:55`
- Risk: Unsafe or malformed model output can reach API consumers as an apparently executable intent.
- Priority: High

**Concurrency and catalog isolation:**
- What's not tested: Concurrent default and request-scoped calls, lock contention, separate service instances, and multi-worker behavior.
- Files: `app/main.py:31`, `app/main.py:43`, `tests/test_api.py:98`
- Risk: Changes to catalog lifecycle or server deployment can reintroduce cross-request catalog contamination or unacceptable queueing.
- Priority: High

---

*Concerns audit: 2026-08-31*
