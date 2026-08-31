# Phase 1: 默认业务意图 - Context

**Gathered:** 2026-08-31
**Status:** Ready for planning

<domain>
## Phase Boundary

在不执行任何业务操作的前提下，提供仅包含 `sync_credits` 和
`modify_security_group` 的默认目录，将受限的中文请求转为下游可验证的意图建议。
本阶段移除音量和播放控制能力；请求级目录合并属于 Phase 2。

</domain>

<decisions>
## Implementation Decisions

### 学分同步表达

- **D-01:** 平台仅接受正式名称：好医生、华医网、医博士、医博云；不做别称归一化。
- **D-02:** 动作别名仅为“同步学分”和“同步学分记录”；“同步学费”不匹配该意图。
- **D-03:** 同一句出现多个合法平台时要求澄清，用户一次只能指定一个平台。
- **D-04:** 未指定或指定不支持的平台时，要求澄清并列出全部四个允许平台。

### 安全组输入与澄清

- **D-05:** `action` 仅接受“新增”和“删除”，不做同义词归一化。
- **D-06:** `port` 为无空格的 `数字/数字` 固定格式；仅校验左侧不大于右侧，随后原样传给下游 API。— **Reversibility:** one-way — 这是下游可依赖的端口参数契约，变更会破坏调用方验证与传参逻辑。
- **D-07:** `ip` 仅接受单个合法 IPv4 地址，不接受 IPv6 或 CIDR 网段。— **Reversibility:** one-way — 这是面向下游调用方的已发布参数边界。
- **D-08:** 参数不完整或无效时，保留已验证的有效参数，仍返回 `modify_security_group` 并设置 `needs_clarification=true`；绝不执行操作。

### 澄清文案

- **D-09:** 文案按意图给出可执行的中文提示及合法值/格式：学分同步列出四个平台；安全组说明问题字段和正确格式。
- **D-10:** 不回显无效输入；一次列出所有当前可确定的缺失或无效字段。
- **D-11:** 安全组提示使用中文业务名称与示例，例如操作“新增/删除”、端口 `1433/1434`、IP `192.0.2.1`，而不是只使用 API 字段名。

### 遗留命令拒绝

- **D-12:** 调音量、停止播放等遗留命令返回 `intent=null`、`arguments={}` 和 `needs_clarification=true`，并说明当前只支持同步学分和修改安全组。
- **D-13:** 混合受支持请求与遗留命令时，要求澄清且不返回可执行意图，避免静默忽略任一部分。
- **D-14:** 拒绝/混合请求的引导简短说明支持范围，并给出学分同步和安全组修改各一个示例。

### the agent's Discretion

- 在不改变上述固定语义和六字段响应契约的前提下，可决定工具描述的措辞、内部校验拆分方式及测试夹具结构。

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

No external specs — requirements are captured in the planning records below.

### Phase scope and contract

- `.planning/ROADMAP.md` — Phase 1 目标、成功条件和阶段边界。
- `.planning/REQUIREMENTS.md` — CAT-01、CAT-02、CRED-01、CRED-02、SEC-01、SEC-02 的可验收需求。
- `.planning/PROJECT.md` — Java 调用方契约与“仅返回建议、不执行业务操作”的安全边界。

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets

- `config/tools.json` — 声明式默认工具目录；本阶段的两项业务意图及别名应在这里定义。
- `app/needle_service.py` — 已有 Needle 结果归一化、别名回退、缺失参数澄清和统一响应组装。
- `app/config.py` — 默认目录加载及最小结构校验。
- `tests/test_service.py` 与 `tests/test_api.py` — 使用伪 Needle 与 FastAPI `TestClient` 的既有回归测试模式。

### Established Patterns

- 路由保持精简；意图、回退和澄清规则归 `NeedleIntentService`。
- 默认目录保持 JSON 数据；仅目录无法表达的策略才进入 `app/`。
- 模型输出只作为建议；服务和下游都不得把它当作授权或执行指令。
- 每个修改后的澄清、回退或目录分支都需要 pytest 回归覆盖，且测试不下载 Needle 资源。

### Integration Points

- `app/main.py` 在无请求级 `tools` 时懒加载并缓存默认服务；Phase 1 必须保持该路径使用新的两项默认工具。
- `CompleteResponse` 的六字段契约由 `app/schemas.py` 固定，所有成功与澄清分支均须保留。

</code_context>

<specifics>
## Specific Ideas

- 端口格式示例：`1433/1434`；它是范围字符串而非受限枚举。
- IPv4 示例：`192.0.2.1`。
- 遗留命令引导应给出“同步好医生学分”和安全组修改示例。

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within Phase 1 after its security-group requirements were revised.

</deferred>

---

*Phase: 1-默认业务意图*
*Context gathered: 2026-08-31*
