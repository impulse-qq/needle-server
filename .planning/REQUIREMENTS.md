# Requirements: Needle Intent Server

**Defined:** 2026-08-31
**Core Value:** 在不执行任何业务操作的前提下，稳定、准确地把中文请求映射为下游可验证的受限工具调用。

## v1 Requirements

### Default Catalog

- [x] **CAT-01**: 调用方在未传入 `tools` 时，可使用仅含 `sync_credits` 与 `modify_security_group` 的默认目录进行匹配。
- [x] **CAT-02**: 默认目录不再提供遗留的音量和播放控制工具。

### Credit Synchronization

- [x] **CRED-01**: 用户可将同步学分意图匹配为 `sync_credits`，并在 `arguments.doctor` 中返回好医生、华医网、医博士或医博云之一。
- [x] **CRED-02**: 用户未指定学分来源时，服务返回澄清结果并在中文回复中列出全部四个允许的平台。

### Security Group

- [x] **SEC-01**: 用户可将明确的安全组变更请求匹配为 `modify_security_group`，并只返回允许的 `action`（新增/删除）、固定“起始/结束”数字格式的 `port`（起始不大于结束，原样传给下游 API）和单个合法 IPv4 的 `ip` 参数。
- [x] **SEC-02**: 安全组请求缺少任一所需参数、`port` 格式无效、起始端口大于结束端口，或 `ip` 不是合法 IPv4 时，服务请求澄清且不猜测参数或执行业务操作。

### Request Tool Merge

- [ ] **MERGE-01**: 调用方传入有效的请求级 `tools` 时，该请求使用默认目录与请求目录合并后的工具集参与匹配。
- [ ] **MERGE-02**: 合并目录按默认工具在前、请求工具在后的稳定顺序构造；请求目录不会改变默认目录、默认缓存服务或后续请求行为。
- [ ] **MERGE-03**: 请求目录内部的同名工具，或其与默认目录同名的工具，均在请求验证阶段以确定性的 HTTP 422 被拒绝。

### Contract and Regression Coverage

- [ ] **API-01**: 成功、拒绝、回退和澄清响应始终保留 `intent`、`arguments`、`confidence`、`needs_clarification`、`reply` 和 `raw` 字段。
- [ ] **TEST-01**: 自动化测试覆盖默认目录内容、四个学分来源、完整及不完整安全组请求、请求工具合并、跨请求隔离与重名拒绝。

## v2 Requirements

### Catalog Management

- **CAT-03**: 调用方可通过管理界面或持久化目录维护业务工具。
- **MERGE-04**: 服务可缓存或复用动态工具目录，同时保持租户隔离。

### Intent Resolution

- **RES-01**: 对多个工具别名同时命中的输入提供显式歧义策略或多意图工作流。
- **API-02**: 通过显式版本化迁移将 `arguments.doctor` 重命名为更具语义的字段。

## Out of Scope

| Feature | Reason |
|---------|--------|
| 执行学分同步或安全组修改 | 本服务仅生成建议；授权、审计和执行属于下游 Java 调用方。 |
| 持久化请求级工具 | 本次范围要求目录仅在单次请求内生效。 |
| 旧音量与播放控制默认工具 | 产品已将默认能力限定为两类业务工具。 |
| 双写 `doctor` 与 `source` 参数 | 会模糊 Java 契约；v1 保留既有 `doctor` 字段。 |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| CAT-01 | Phase 1 | Complete |
| CAT-02 | Phase 1 | Complete |
| CRED-01 | Phase 1 | Complete |
| CRED-02 | Phase 1 | Complete |
| SEC-01 | Phase 1 | Complete |
| SEC-02 | Phase 1 | Complete |
| MERGE-01 | Phase 2 | Pending |
| MERGE-02 | Phase 2 | Pending |
| MERGE-03 | Phase 2 | Pending |
| API-01 | Phase 3 | Pending |
| TEST-01 | Phase 3 | Pending |

**Coverage:**

- v1 requirements: 11 total
- Mapped to phases: 11
- Unmapped: 0 ✓

---
*Requirements defined: 2026-08-31*
*Last updated: 2026-08-31 after roadmap creation*
