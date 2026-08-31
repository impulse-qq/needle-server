---
phase: 01-默认业务意图
plan: "01"
subsystem: api
tags: [fastapi, pydantic, needle, intent-policy, pytest]
requires: []
provides:
  - "默认 sync_credits 目录及正式平台约束"
  - "目录感知的 Needle 调用校验与安全澄清响应"
affects: [01-02, default-catalog, intent-contract]
actuals:
  tokens: 4036
  tasks: 2
  commits: 4
tech-stack:
  added: []
  patterns:
    - "在序列化前校验模型建议是否属于加载目录和输入策略"
    - "所有拒绝和澄清分支保持六字段响应契约"
key-files:
  created: []
  modified:
    - config/tools.json
    - app/needle_service.py
    - tests/test_service.py
    - tests/test_api.py
key-decisions:
  - "仅接受四个正式平台名，不做别称归一化。"
  - "遗留媒体或混合请求在服务边界返回无可执行 intent 的指导。"
patterns-established:
  - "模型函数调用须在公开响应组装前通过目录和业务策略校验。"
requirements-completed: [CAT-01, CAT-02, CRED-01, CRED-02]
coverage:
  - id: D1
    description: "无 tools 请求可回退到一个经校验的 sync_credits 建议"
    requirement: CRED-01
    verification:
      - kind: integration
        ref: "tests/test_api.py#test_default_catalog_credit_request_uses_lazy_service"
        status: pass
    human_judgment: false
  - id: D2
    description: "未知、遗留和无效学分模型调用无法序列化为可执行建议"
    requirement: CAT-01
    verification:
      - kind: unit
        ref: "tests/test_service.py#test_model_call_outside_catalog_is_not_serialized"
        status: pass
      - kind: integration
        ref: "tests/test_api.py#test_default_catalog_rejects_invalid_model_suggestions"
        status: pass
    human_judgment: false
  - id: D3
    description: "多平台、遗留媒体和混合请求返回安全澄清"
    requirement: CRED-02
    verification:
      - kind: unit
        ref: "tests/test_service.py#test_legacy_or_mixed_request_is_not_an_executable_suggestion"
        status: pass
    human_judgment: false
duration: 10min
completed: 2026-08-31
status: complete
---

# Phase 01 Plan 01: 默认学分同步意图 Summary

**无工具请求现在可安全地产生仅含正式平台参数的学分同步建议，同时拒绝退休媒体、未知和不合规的模型调用。**

## Performance

- **Duration:** 10min
- **Started:** 2026-08-31T04:09:00Z
- **Completed:** 2026-08-31T04:19:27Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- 默认目录收敛为 `sync_credits`，并限定四个正式学分平台与两个动作别名。
- 在公开响应前校验模型名称、学分动作和平台参数，拒绝旧媒体与未知建议。
- 覆盖无工具 FastAPI 路径、多平台歧义和遗留/混合请求的六字段契约。

## Task Commits

1. **Task 1: 默认学分同步端到端路径** - `7b01520`（test）、`986712e`（feat）
2. **Task 2: 歧义与遗留媒体边界** - `f72da91`（test）、`6c08f87`（feat）

## Files Created/Modified

- `config/tools.json` - 定义正式平台受限的默认学分同步目录。
- `app/needle_service.py` - 执行目录、动作、平台和遗留命令的安全校验。
- `tests/test_service.py` - 服务级回退、校验和澄清覆盖。
- `tests/test_api.py` - 无工具默认目录 HTTP 契约覆盖。

## Decisions Made

- 只有显式单个平台才能作为 `arguments.doctor` 建议；缺失或多平台请求要求澄清。
- 遗留音量/播放语句及其与受支持语句混合时不暴露可执行 intent，并提供受支持范围示例。

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

01-02 可以在该目录校验边界上增加安全组意图，而无需改变路由层。

## Self-Check: PASSED

- 已确认四个实现和测试文件存在。
- 已确认 `7b01520`、`986712e`、`f72da91`、`6c08f87` 提交存在。
