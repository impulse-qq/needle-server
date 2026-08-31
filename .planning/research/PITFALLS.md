# Domain Pitfalls

**Domain:** Brownfield FastAPI Chinese intent-contract service with default and request-scoped tool catalogs  
**Researched:** 2026-08-31  
**Confidence:** HIGH for current-code findings; MEDIUM for Needle runtime behavior inferred from the existing integration comment.

## Critical Pitfalls

### Pitfall 1: Dynamic tools silently replace the baseline catalog

**What goes wrong:** A request containing `tools` is sent to a service constructed from that array alone. Baseline intents such as `sync_credits` are then unavailable for that request, despite the product contract requiring combined matching.

**Why it happens:** The endpoint currently chooses either `NeedleIntentService(request.tools)` or the cached default service. “Request tools” was initially implemented as an override, not an additive extension.

**Consequences:** A Java caller that adds one temporary tool accidentally loses all default capability; model behavior varies with an incidental request field; tests can pass for the dynamic tool while missing the regression.

**Prevention:** Load and validate the default catalog, then create a fresh, request-local merged list only when request tools are supplied. Preserve default-only behavior when the field is absent. Make the merge helper explicit and unit-test the exact catalog supplied to Needle.

**Detection:** A request containing a dynamic order-lookup tool cannot still classify a default credit-sync command; constructor-capture tests show only the dynamic list; production requests with `tools` see a sudden decline in default-intent matches.

### Pitfall 2: Duplicate tool names create ambiguous or unsafe authority

**What goes wrong:** A request-supplied tool has the same `name` as a default tool. First-match lookup, model interpretation, aliases, and argument schema can then refer to different definitions.

**Why it happens:** Current validation establishes that each tool has a non-empty name but does not enforce uniqueness inside a catalog or across the merge boundary. `_tool()` returns the first matching name, while the model receives the entire list.

**Consequences:** A caller can shadow a security-sensitive default intent, receive validation/clarification based on the wrong schema, or cause non-deterministic inference. “Last one wins” is also unsafe unless explicitly documented and carefully implemented.

**Prevention:** Reject duplicate names both within the submitted array and between submitted and default catalogs with a stable client error (422). Treat names as exact, case-sensitive contract identifiers unless a separately specified normalization policy is introduced; do not silently deduplicate or override.

**Detection:** Tests for duplicates within request tools and against `sync_credits`/`modify_security_group` return 422 with predictable details; no duplicate reaches `NeedleIntentService`; telemetry records rejected catalog conflicts without logging tool secrets.

### Pitfall 3: Request-local merge mutates or contaminates the cached default catalog

**What goes wrong:** Implementation uses `default_tools.extend(request.tools)`, modifies a default tool dict in place, or caches a service built from a merged catalog. One request’s tools leak into later requests.

**Why it happens:** Python lists and nested dictionaries are mutable, and application state intentionally caches the default `NeedleIntentService` after lazy initialization.

**Consequences:** Cross-tenant intent exposure, order-dependent test failures, growing inference catalogs, and unexpected matching of a tool that a later caller never supplied.

**Prevention:** Keep an immutable-by-convention baseline owned by the cached service. For request tools, build a new outer list (`[*default_tools, *request_tools]`) and do not alter nested tool objects. Construct a non-cached service for that request only. If any normalization changes nested objects, copy only the changed structures and test isolation across sequential requests.

**Detection:** Two sequential requests—first with a unique dynamic tool, second without `tools`—show that the second construction/match catalog contains defaults only. Add a test asserting the originally loaded catalog is byte-for-byte/equality unchanged after a dynamic request.

### Pitfall 4: Needle global catalog state is switched during another request

**What goes wrong:** A default request and a dynamic-catalog request overlap; constructing Needle with one catalog switches native/global state while another completion is running.

**Why it happens:** The endpoint documents that Needle’s native engine keeps an active tool catalog globally. Locking only construction, or moving inference outside the lock to improve throughput, breaks the necessary atomic region.

**Consequences:** A response can be classified against the wrong catalog, leak request-only tool names, or become flaky and unreproducible under concurrent load.

**Prevention:** Retain one app-scoped lock around both `NeedleIntentService(...)` construction and `complete(...)` for every inference path, including lazy default initialization. Do not introduce a shared cache keyed by request tools unless Needle proves catalog isolation. Document the serialization as a correctness constraint and measure its latency impact separately.

**Detection:** A concurrency regression test with blocking fake Needle verifies no catalog interleaving. Warning signs include sporadic impossible intent names, failures only under parallel traffic, or logs that associate a result with tools from another request.

### Pitfall 5: Shallow schema validation permits malformed or expensive untrusted catalogs

**What goes wrong:** A tool passes basic `name`/`parameters.properties` checks but has non-string aliases, invalid `required`, malformed enum entries, enormous strings, deeply nested JSON, or descriptions engineered to confuse classification.

**Why it happens:** `CompleteRequest.tools` caps only the number of tools (64); `validate_tools()` validates only a few top-level shapes. Request tool definitions are untrusted inference instructions, not trusted configuration.

**Consequences:** 500 errors in fallback code (`alias in text`, `value in text`), excessive CPU/model prompt size, API denial of service, inconsistent output contracts, and instruction-like descriptions that steer a security-sensitive intent.

**Prevention:** Define a strict request-tool schema: bounded name/description/alias lengths and counts; object-only parameters; string-only aliases; `required` as unique property names; enum values constrained to expected scalar strings for the fallback path; sensible total JSON/catalog-size limit. Reject invalid input at the FastAPI boundary as 422. Preserve richer JSON Schema only if Needle supports it and validation explicitly permits it.

**Detection:** API tests cover wrong alias/enum/required types, unknown required fields, duplicate aliases if disallowed, 65 tools, oversized descriptions, and malformed nested structures—all produce 422, never 500. Monitor validation rejects and completion latency by catalog size.

### Pitfall 6: Alias fallback and enum extraction select the wrong Chinese intent or arguments

**What goes wrong:** `_fallback_call()` chooses the first tool whose alias is a substring of the text and picks the first enum substring per property. Overlapping aliases, multi-intent Chinese text, `新增`/`删除` ambiguity, or IP/port text can yield an incomplete or wrong security-group suggestion.

**Why it happens:** The fallback is order-dependent and does no tokenization, conflict scoring, argument type parsing, or validation against the selected tool. It was designed for a small, unambiguous catalog.

**Consequences:** Intent suggestions can be sent downstream with a wrong action, omitted `port`/`ip`, or a dynamic tool taking precedence merely due to catalog ordering. For security groups, a false-positive suggestion is materially sensitive even though this service does not execute it.

**Prevention:** Keep aliases narrowly scoped and unique; detect multiple matching aliases and clarify instead of selecting by list order. Extract only exact configured enum values, then validate returned arguments against the chosen tool schema. For non-enum values such as port and IP, either require model output plus schema validation or explicitly implement conservative parsers—never infer broad ranges. Prefer clarification when action, port, or IP is absent/ambiguous.

**Detection:** Unit tests include overlapping aliases, two matching tools, both `新增` and `删除`, invalid port/IP text, and a valid request such as “新增 114.224.37.236 的 1433 端口”. Assert ambiguity returns `needs_clarification=True` and never invents values.

### Pitfall 7: Hard-coded clarification and refusal text drifts from the new catalog

**What goes wrong:** Replies still advertise removed defaults (volume/playback) or omit new credit sources (`华医网`, `医博士`) and security-group fields. A caller sees Chinese guidance inconsistent with what Needle can match.

**Why it happens:** `REFUSAL_REPLY` and the `sync_credits` special case are hard-coded; catalog changes do not automatically update user-facing text.

**Consequences:** Lower completion rate, confusing follow-up messages, failing product requirements, and incorrect expectation that the service executes sensitive actions.

**Prevention:** Update the default catalog and all catalog-dependent Chinese copy in the same phase. Prefer deriving the credit-platform list from the configured enum, preserving a deliberate ordered display if required. Add a tailored clarification for `modify_security_group` that asks only for missing `action`, `port`, or `ip`; keep refusal language explicit that results are intent suggestions, not execution.

**Detection:** Tests assert all four credit platforms appear in the missing-platform reply, no removed intent is advertised, and each missing security-group argument produces clear Chinese guidance. Snapshot only stable messages or assert essential terms to avoid brittle punctuation failures.

### Pitfall 8: Model output is mistaken for authorization to change infrastructure

**What goes wrong:** Downstream code treats `intent="modify_security_group"` and extracted arguments as an approved instruction to open/delete firewall rules.

**Why it happens:** The API returns a structured function-call-shaped object with a confidence value, which can look authoritative. A dynamic catalog lets callers introduce arbitrary action-like tools.

**Consequences:** Unauthorized network exposure, deletion of legitimate rules, SSRF-adjacent targeting if IPs are later consumed unsafely, audit gaps, and destructive operations driven by low-confidence or fallback results.

**Prevention:** Preserve the service boundary: it never executes actions. Require the Java caller to maintain its own allowlist, authenticate/authorize the user, validate `action`, `port`, and IP/CIDR syntax and ownership, apply change controls/idempotency/audit logging, and require confirmation for destructive deletion. Downstream must reject `needs_clarification=True`, missing arguments, unknown intent names, and insufficient confidence according to its own policy.

**Detection:** Contract documentation and integration tests demonstrate that a response is only a suggestion. Security review checks downstream allowlists and authorization rather than trusting intent names, aliases, confidence, or raw model output.

## Moderate Pitfalls

### Pitfall 1: Returned model calls are not checked against the merged catalog

**What goes wrong:** Needle returns an unknown name or arguments outside the selected schema, but the service forwards them because `_missing_arguments()` returns no missing fields for an unknown tool.

**Prevention:** After inference, verify the call name exists exactly once in the effective catalog and validate/coerce no arguments implicitly. Unknown calls should become a safe clarification/refusal; invalid or extra arguments should trigger clarification rather than flow to Java.

### Pitfall 2: Invalid catalog errors are converted to server errors

**What goes wrong:** `validate_tools()` raises `ValueError` inside the route and the broad handler converts it to HTTP 500, despite caller-controlled request data.

**Prevention:** Make request-level validation raise Pydantic/FastAPI validation errors (422), or distinguish request catalog errors from startup/default-catalog misconfiguration. Keep malformed on-disk default catalog as a diagnosable server configuration failure.

### Pitfall 3: Tool-name normalization changes the public contract

**What goes wrong:** Trimming or case-folding names during merge makes `" sync_credits "` collide unpredictably or changes a Java-visible intent identifier.

**Prevention:** Reject names with leading/trailing whitespace and define uniqueness on the exact accepted identifier. Do not normalize names silently; aliases and descriptions are the Chinese-language matching layer.

## Minor Pitfalls

### Pitfall 1: Catalog ordering becomes an accidental behavior contract

**What goes wrong:** Reordering defaults changes first alias match or first duplicate lookup.

**Prevention:** Make duplicate/ambiguous matches invalid or clarifying, then test exact behavior so order no longer decides correctness.

### Pitfall 2: Tests only inspect API status and miss tool catalog identity

**What goes wrong:** Tests pass with any intent-shaped response and cannot prove default-plus-dynamic semantics or request isolation.

**Prevention:** Use a fake/capturing Needle service to assert the effective tool names per request, plus service-level tests for fallbacks and Chinese clarifications.

## Phase-Specific Warnings

| Phase topic | Likely pitfall | Mitigation |
|-------------|----------------|------------|
| Default catalog replacement | Old volume/playback tools remain, new sources or group-rule schema are incomplete | Replace `config/tools.json` atomically; validate names, required fields, aliases, and enum values in tests |
| Merge helper and request model | Duplicate/cross-boundary names or malformed untrusted structures | Add strict validation and deterministic 422 conflict behavior before construction |
| Endpoint integration | Mutation of cached defaults or global Needle interleaving | Keep a request-local merged list and hold the app lock around construction plus completion |
| Inference normalization | First-match aliases or enum substrings generate wrong sensitive suggestions | Detect ambiguity, validate returned calls, and clarify missing/ambiguous action, port, and IP |
| Response copy and regression suite | Stale Chinese choices/refusal messages and weak contract coverage | Derive or update catalog-specific wording; test all four providers, security-group clarification, merge, collision, isolation, and invalid request cases |
| Java/downstream integration | Intent result treated as authorization/execution | Enforce downstream allowlist, permissions, schema validation, confirmation, and audit trail |

## Sources

- Current repository audit: `app/main.py`, `app/config.py`, `app/schemas.py`, `app/needle_service.py`, `config/tools.json`, and `tests/` (HIGH confidence).
- `.planning/PROJECT.md` stated constraints and scope (HIGH confidence).
- Existing `app/main.py` integration note that Needle retains an active global tool catalog (MEDIUM confidence until confirmed against the installed Needle implementation/version).
