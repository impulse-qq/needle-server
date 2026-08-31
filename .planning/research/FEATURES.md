# Feature Landscape: Needle Intent Server Catalog Expansion

**Domain:** Request-scoped Chinese intent recognition for a Java caller  
**Researched:** 2026-08-31  
**Confidence:** HIGH for current behavior and regression scope (based on repository inspection); MEDIUM for the final catalog-field names, which should be fixed by the implementation plan.

## V1 Must-Have Behaviors

| Behavior | Observable contract | Acceptance criteria |
|---|---|---|
| Default credit-sync intent | The loaded `config/tools.json` exposes exactly `sync_credits` with Chinese descriptions/aliases and a platform/source enum: `好医生`、`华医网`、`医博士`、`医博云`. | A request without `tools` can resolve an explicit credit-sync command to `intent: "sync_credits"` and returns the selected source in `arguments`. |
| Credit-source clarification | A generic “同步学分” request is recognized but does not invent a source. | It returns `sync_credits`, empty or partial arguments, `needs_clarification: true`, and a reply listing all four allowed sources. |
| Default security-group intent | The default catalog exposes `modify_security_group` with `action` enum `新增`/`删除`, `port` enum `1433`/`1434`, and `ip` enum `114.224.37.236`. | An explicit command produces that intent and exactly the detected constrained arguments; it never performs the change. |
| Security-group clarification | Partial requests are treated as incomplete rather than guessed. | “新增安全组规则” asks for each missing required field; an action-only, port-only, or IP-only command does the same. |
| Request tools augment defaults | A request with `tools` matches against default tools plus that request's valid tools. | A dynamic `lookup_order` tool remains callable in the same request, while “同步学分到华医网” and a security-group command remain resolvable with the same request catalog. |
| Request isolation | Dynamic tools are ephemeral. | A subsequent request without `tools` cannot resolve a tool supplied only by the prior request; its default catalog behavior is unchanged. |
| Stable API response | Success, refusal, fallback, and clarification retain `intent`, `arguments`, `confidence`, `needs_clarification`, `reply`, and `raw`. | Existing Java callers can deserialize every branch without a response-shape change. |

## Recommended Catalog Contract

Use a stable snake_case name for each operation: `sync_credits` and `modify_security_group`. Define every listed security-group field as required. The credit-platform field should be a required semantic field (recommended name: `source`); if the existing externally consumed `doctor` key must be retained, keep it deliberately and update the user-facing description to call it a platform/source. Do not silently support two names for the same argument.

The source enum and security-group enum values are allowlists for matching, not authorization. The returned intent remains a suggestion; the Java caller must validate user permissions and arguments before executing any action.

## Validation and Merge Rules

| Rule | Expected result |
|---|---|
| Omitted `tools` | Load/use only the default catalog. |
| Valid non-empty request `tools` | Create a per-request merged list: defaults first, then request tools; do not mutate the cached default service/catalog. |
| Empty, non-list, malformed request catalog | Reject at the request boundary with FastAPI validation semantics (`422`), before model construction. |
| Duplicate tool names within request tools or between request and defaults | Reject with a deterministic `422` validation error. Rejecting is safer than silently overriding a security-sensitive default or making matching order-dependent. |
| Missing tool name/parameters or non-object `parameters.properties` | Reject with `422`. |
| Model returns no usable call | Use configured alias fallback only for the merged catalog; otherwise return a clarification/refusal response, never a made-up intent. |

## Ambiguity Cases

| Input / condition | Required behavior |
|---|---|
| `同步学分` | Clarify source and list all four values. |
| `同步好医生学分` / alias wording | Resolve `sync_credits` with source `好医生`; aliases must not exclude the newly allowed platforms. |
| Source absent from enum, e.g. another platform | Do not emit it as a valid argument; clarify rather than hallucinate or execute. |
| `修改安全组` | Clarify `action`, `port`, and `ip`. |
| `删除 1433 端口的安全组规则` | Clarify missing IP only. |
| Security command containing an unsupported port/IP/action | Do not treat the unsupported value as a valid constrained argument; request clarification. |
| One utterance mentions two tools | Preserve the service's one-intent contract: select at most one call or ask for clarification; do not fabricate a multi-action response. |
| Dynamic tool has the same name as a default | Reject the request, rather than selecting based on array order. |
| Dynamic tool aliases overlap a default alias | Allow only if tool names are distinct, but document/cover deterministic catalog order because the fallback currently chooses the first matching alias. Prefer rejecting ambiguous alias collisions if fallback determinism cannot be demonstrated. |

## Anti-Features

| Do not build | Why | Instead |
|---|---|---|
| Execute credit synchronization or cloud/security-group mutations | This service only derives an intent and has no authorization context. | Return the constrained proposal; validate and execute in the downstream Java service. |
| Persist request-provided tools | It leaks one caller's capabilities into another request. | Build the merged list while holding the existing Needle lock and discard it after completion. |
| Let request tools override defaults | It can shadow a trusted baseline tool and creates order-dependent behavior. | Reject duplicate names explicitly. |
| Expand the default catalog with legacy volume/playback tools | The agreed default scope is the two defined business tools. | Leave extensions to request-level tools. |
| Infer missing security fields from defaults | A guessed port/IP/action is unsafe. | Return `needs_clarification: true` with missing field names. |

## Regression Test Matrix

| Test | Layer | Assertion |
|---|---|---|
| Default catalog contents | `tests/test_service.py` | Exactly two default tool names; all four sources and all specified security enums are present. |
| Explicit credit source | service | Fake Needle and alias fallback preserve `sync_credits` plus each source, including `华医网` and `医博士`. |
| Missing credit source | service/API | Clarification is true and reply lists all four sources. |
| Explicit security change | service | Emits `modify_security_group` with action, port, IP and no clarification. |
| Partial security change | service | Each omitted required argument is named in the clarification; no value is guessed. |
| No request tools | API | Lazy default service is used and retains the default catalog. |
| Merge request tools | API | Captured construction receives defaults plus dynamic tool; both default and dynamic matching are possible during that request. |
| Request isolation | API | A following no-tools request uses only defaults; dynamic tool is absent. |
| Duplicate-name request tool | API/config | Fails deterministically with `422`; model/service constructor is not invoked. |
| Malformed/empty request tools | API | Continues to return `422`. |
| Response-shape branches | API | Clarification/refusal/success all include the six public response fields. |
| Alias conflict ordering (if allowed) | service | Proves intended winner; otherwise validates that collision is rejected. |

## Feature Dependencies

```text
Default catalog schema and validation
  -> merged-catalog construction and duplicate detection
    -> Needle construction under request lock
      -> deterministic fallback and missing-argument clarification
        -> API/service regression tests
```

## Sources

- Repository evidence: `app/config.py`, `app/schemas.py`, `app/main.py`, `app/needle_service.py`, `config/tools.json`, and `tests/` (HIGH confidence, inspected 2026-08-31).
- [FastAPI request body and validation documentation](https://fastapi.tiangolo.com/tutorial/body/) (LOW provider confidence; confirms Pydantic request-model validation is the appropriate API boundary).
