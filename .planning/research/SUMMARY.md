# Project Research Summary

**Project:** Needle Intent Server  
**Domain:** 面向 Java 调用方的中文意图契约服务与请求级工具目录  
**Researched:** 2026-08-31  
**Confidence:** HIGH

## Executive Summary

Needle Intent Server 是一个只生成、绝不执行业务动作的 FastAPI 意图适配层。此次里程碑应将默认目录替换为两个受限的中文业务意图：`sync_credits` 与 `modify_security_group`；同时保留调用方传入 `tools` 时“默认目录 + 请求目录”共同匹配这一已确认的产品语义。Java 侧继续接收既有的六字段响应契约，并自行完成授权、允许列表和实际执行。

推荐将目录组合做成 `app.config` 中的纯函数，默认目录单独缓存，请求目录只构造一次性的服务实例。工具名必须精确且全局唯一：请求内重复或与默认工具同名均返回确定性的 422，绝不覆盖默认定义。因为 Needle 的活动目录可能是进程全局状态，构造服务和调用推理必须始终处于同一应用锁内；这样以吞吐换取目录隔离和可预测性。

主要风险来自不可信的请求工具、可变目录泄漏和中文别名的一阶匹配。应在 HTTP 边界严格验证目录，在模型/回退输出进入 Java 契约前验证其属于本次有效目录并满足所需参数；当来源、操作、端口或 IP 缺失、非法或歧义时，只返回中文澄清，不猜测值、更不执行操作。

## Key Findings

### Recommended Stack

此改动可完全沿用现有 Python 3.11、FastAPI、Pydantic v2、`cactus-needle`、JSON 配置和 pytest/TestClient 栈，无需数据库或新依赖。以原始 JSON Schema 继续定义工具，使用 `Needle.complete()` 而非会执行工具的 `run()`；默认目录的 JSON 数据和请求目录在服务层之外完成验证与组合。

**Core technologies:**

- Python 3.11 + 标准库：加载目录、组合目录与必要的防御性复制。
- FastAPI + Pydantic v2：请求工具的结构、边界与 422 验证；成功响应形状不变。
- `cactus-needle`：从有效目录中生成候选意图，仅用于 `complete()` 推理。
- pytest + FastAPI `TestClient`：使用 fake/capturing Needle 覆盖目录身份、隔离和中文澄清，不能下载模型资源。

### Expected Features

**Must have (table stakes):**

- 默认目录恰好为 `sync_credits` 和 `modify_security_group`，移除遗留音量/播放工具。
- `sync_credits` 支持好医生、华医网、医博士、医博云；未提供平台时明确列出四项并要求补充。
- `modify_security_group` 只允许 `action`（新增/删除）、`port`（1433/1434）和 `ip`（114.224.37.236）；缺失或不支持的值一律澄清。
- 请求 `tools` 与默认目录按“默认在前、请求在后”合并，并且不会影响后续请求。
- 成功、拒绝、回退和澄清都维持 `intent`、`arguments`、`confidence`、`needs_clarification`、`reply`、`raw`。

**Should have (reliability):**

- 检测多个别名命中或彼此矛盾的中文值，改为澄清而非依赖数组顺序。
- 将模型返回的意图及参数重新约束到本次有效目录，避免未知工具或越界参数进入 Java 调用方。

**Defer (v2+):**

- 执行学分同步或安全组变更、持久化请求工具、工具管理后台、动态目录缓存和吞吐优化。

### Architecture Approach

保持职责边界清晰：`schemas` 校验 HTTP 输入，`config` 校验/加载/合并目录，`main` 管理默认目录与锁并决定默认或临时服务，`needle_service` 只对已解析目录执行推理、回退和澄清。请求工具不会写入 `app.state`；默认服务仅由默认目录创建和缓存。

**Major components:**

1. `config/tools.json` — 声明两个默认工具的中文语义、别名和受限 schema。
2. `app/config.py` — 默认目录加载与 `merge_tools(default_tools, request_tools)`；返回新的有序目录并拒绝重复名。
3. `app/schemas.py` — 请求目录的严格结构与大小校验、请求内名称唯一性；无效输入为 422。
4. `app/main.py` — 默认目录/服务缓存与覆盖构造和推理全过程的 app-scoped lock。
5. `app/needle_service.py` — 基于本次有效目录的结果归一化、参数缺失检查和中文澄清。

### Critical Pitfalls

1. **请求工具替换默认目录** — 只在提供工具时创建“默认 + 请求”的临时目录，并验证一个动态工具请求仍能识别默认意图。
2. **同名工具覆盖或顺序决定语义** — 对请求内部及跨目录的精确名称冲突返回稳定 422，默认配置内部重复则作为部署配置错误处理。
3. **缓存默认目录被污染或并发交叉激活 Needle 目录** — 默认目录保持不可变约定，临时服务不缓存，并用同一锁包住构造和 `complete()`。
4. **不可信目录或模型结果触发 500/错误意图** — 限制名称、别名、枚举、required、深度/总量；仅接受本次目录中的调用，异常则安全澄清/拒绝。
5. **中文回退猜测敏感参数或提示词陈旧** — 使用精确枚举，歧义/缺失均澄清；在替换目录的同时更新提示内容，学分提示列出全部四个平台。

## Implications for Roadmap

### Phase 1: 默认目录与契约定稿

**Rationale:** 目录 schema 是合并、缺参判定和推理的依赖，应先固定。

**Delivers:** 仅包含两个默认工具的 `config/tools.json`、精确枚举、中文别名/描述，以及默认目录内容测试。

**Addresses:** 默认学分与安全组意图、四个来源、全部安全组字段、旧目录移除。

**Avoids:** 旧提示/旧工具残留、字段 schema 与澄清行为不一致。

**Decision required and recommendation:** 保留 `sync_credits.arguments.doctor`，不要改为 `source`。现有 README、测试、服务澄清逻辑和已面向 Java 的示例均使用 `doctor`；改名会改变嵌套 `arguments` 的消费者契约。将其中文描述定义为“学分来源/平台”，扩展枚举即可。不要同时接受或输出 `doctor`/`source` 两个同义字段；如未来确需 `source`，应走明确版本化/迁移计划。

### Phase 2: 请求目录验证与确定性合并

**Rationale:** 在接入路由之前把纯目录逻辑及错误策略锁定，使安全边界易测。

**Delivers:** 严格请求目录验证、默认目录加载时的唯一性检查、`merge_tools`（默认优先的稳定顺序、新列表、拒绝冲突）和单元/API 回归测试。

**Addresses:** 请求工具与默认工具合并匹配、无效输入和重复名的稳定 422。

**Avoids:** 隐式覆盖、名称标准化改变 Java 可见 intent、将客户端错误误报为 500。

### Phase 3: 路由隔离、推理归一化与澄清回归

**Rationale:** 合并完成后才可安全让请求级目录进入 Needle；推理、回退和响应稳定性需作为一条端到端路径验证。

**Delivers:** 缓存默认目录/默认服务、单请求临时服务、全程锁保护、有效目录输出校验、中文澄清文案及完整 API/服务测试矩阵。

**Addresses:** 默认+动态工具同次匹配、跨请求隔离、学分和安全组的完整/部分/非法输入、六字段响应契约。

**Avoids:** 全局 Needle 目录并发串扰、动态工具泄漏、回退首匹配误选和对敏感参数的猜测。

### Phase Ordering Rationale

- 先固定默认 schema 和 Java 可见参数名，再实现合并，避免把不稳定定义写入缓存或测试。
- 合并与输入验证是纯逻辑且可独立证明；之后才接入带全局状态约束的 Needle 服务。
- 最后一阶段专注在真实请求边界和对外行为，确保新目录没有改变成功、澄清或拒绝的响应形状。

### Research Flags

Phases likely needing deeper research during planning:

- **Phase 3:** 核实当前安装 Needle 版本是否会修改传入 schema 或保持进程级活动目录；据此确定 `deepcopy` 的必要性及并发测试实现。
- **Phase 3:** 审视动态工具与默认工具的别名重叠策略。推荐初版对多别名命中直接澄清；若保留首匹配，必须测试并明确顺序契约。

Phases with standard patterns (skip research-phase):

- **Phase 1:** JSON Schema 目录替换和 pytest 断言可由现有代码模式直接完成。
- **Phase 2:** FastAPI/Pydantic 的请求模型验证和纯函数合并是成熟模式。

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | 基于现有锁、FastAPI/Pydantic 与 Needle 官方资料；不需增加依赖。 |
| Features | HIGH | 用户确认的合并语义和仓库中的 Java-facing 契约共同限定范围。 |
| Architecture | HIGH | 基于已检出的 `app` 实现；Needle 全局目录细节须在 Phase 3 用当前版本验证。 |
| Pitfalls | HIGH | 来自当前替换路径、可变状态、回退逻辑和安全边界的直接代码审计。 |

**Overall confidence:** HIGH

### Gaps to Address

- **Needle 目录可变性/并发语义：** 在实现前或实现中以 fake 并发测试和安装版本检查确认；在确认之前保持构造与推理同锁，并采用防御性复制。
- **别名碰撞规则：** 名称冲突已决定拒绝；别名冲突尚未是产品决策。推荐检测多工具命中并澄清，而不是让默认优先顺序变成隐式语义。
- **`doctor` 语义命名：** 兼容性决定是保留字段名；应更新文档和中文描述使其表示平台/来源，后续重命名需显式版本化。
- **下游安全策略：** Java 侧的授权、allowlist、确认和审计不在本仓库内；本服务只能保持“建议而非执行”的清晰边界。

## Sources

### Primary (HIGH confidence)

- `.planning/PROJECT.md` — 已确认的范围、合并语义、响应契约和安全边界。
- `.planning/research/STACK.md` — 现有技术栈、Needle API、验证与测试建议。
- `.planning/research/FEATURES.md` — 可观察行为、中文澄清和回归矩阵。
- `.planning/research/ARCHITECTURE.md` — 组件边界、状态生命周期和锁策略。
- `.planning/research/PITFALLS.md` — 当前路径中的安全、并发、验证与回退风险。
- 当前仓库的 `config/tools.json`、`app/needle_service.py`、README 与测试 — `doctor` 已有 Java-facing 示例和行为依据。

---
*Research completed: 2026-08-31*  
*Ready for roadmap: yes*
