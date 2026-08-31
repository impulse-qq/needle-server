# Needle Intent Server

## What This Is

一个面向 Java 调用方的 Python/FastAPI 服务：将中文聊天输入解析为仅供下游执行的意图契约。服务内置医疗学分同步和安全组修改工具，也允许调用方在 `/v1/complete` 请求中提供额外工具；这些工具会与默认目录合并后共同参与意图匹配。

## Core Value

在不执行任何业务操作的前提下，稳定、准确地把中文请求映射为下游可验证的受限工具调用。

## Requirements

### Validated

- ✓ FastAPI 服务提供健康检查和 `/v1/complete` 意图完成接口，并保持既有响应字段契约 — existing
- ✓ 服务可从 JSON 读取并校验默认工具目录，且可在请求边界校验工具定义 — existing
- ✓ 服务可将 Needle 输出和别名回退归一化为澄清、拒绝或工具调用结果 — existing

### Active

- [ ] 默认工具目录提供“同步学分”和“修改安全组”两个工具及其指定参数、枚举值与中文语义。
- [ ] 未提供请求级 `tools` 时，`/v1/complete` 使用默认工具目录完成匹配。
- [ ] 提供请求级 `tools` 时，服务将其与默认工具目录合并后共同参与本次匹配，不影响其他请求。
- [ ] 合并目录在工具名冲突或无效时以可预测方式处理，并保持 API 的稳定错误与响应契约。
- [ ] 覆盖默认工具、动态合并工具和澄清分支的自动化回归测试。

### Out of Scope

- 在此服务中执行同步学分或安全组变更 — 模型输出仅是建议，授权与执行属于下游 Java 调用方。
- 为工具目录引入持久化存储或管理后台 — 当前范围仅涵盖静态默认 JSON 与单请求传入的目录。
- 修改模型本身或下载测试所需的 Needle 模型资源 — 测试应继续使用伪造模型。

## Context

- 现有服务使用 Python 3.11+、FastAPI、Pydantic 和 `cactus-needle`；默认目录位于 `config/tools.json`。
- 当前请求级 `tools` 会创建仅包含该数组的临时服务，因而替换了默认目录；本项目要将其改为合并语义。
- 当前默认目录含有不在新默认范围内的音量与停止播放工具；新目录应以用户定义的两项工具为准。
- 公共响应字段必须保持为 `intent`、`arguments`、`confidence`、`needs_clarification`、`reply` 和 `raw`。

## Constraints

- **Compatibility**: Python 3.11+、FastAPI/Pydantic 现有模式及 Java 调用方响应契约必须保持兼容。
- **Safety**: 服务不得实际执行安全组或学分相关业务操作；下游必须继续进行权限、允许列表及参数校验。
- **Request isolation**: 请求级工具合并只对当前请求生效，不能污染缓存的默认服务或其他请求。
- **Catalog semantics**: 合并后的工具名必须唯一；冲突策略需要在实现与测试中明确。

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| 请求级工具与默认工具合并参与匹配 | 调用方可扩展当次可识别意图，同时保留服务提供的基线能力 | — Pending |
| 默认目录聚焦两类业务工具 | 默认可用能力由产品需求明确指定 | — Pending |
| 服务仅返回意图建议 | 避免将模型输出作为业务授权或执行入口 | ✓ Good |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `$gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `$gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-08-31 after initialization*
