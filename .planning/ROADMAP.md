# Roadmap: Needle Intent Server

## Overview

以三个纵向 MVP 阶段交付受限的中文意图契约：先让默认的学分同步与安全组修改请求完整可用，再安全地接纳仅本次请求有效的扩展工具，最后锁定 Java 调用方可依赖的响应契约与回归行为。服务始终只返回建议，不执行任何业务操作。

## Phases

**Phase Numbering:**

- Integer phases are planned milestone work.
- Decimal phases are urgent insertions between planned phases.

- [ ] **Phase 1: 默认业务意图** - 交付仅含学分同步和安全组修改的受限默认目录及其澄清体验。
- [ ] **Phase 2: 请求级工具扩展** - 调用方可安全地在单次请求中将自定义工具与默认目录合并匹配。
- [ ] **Phase 3: 契约稳定性与回归** - 将合并后的端到端结果固定为 Java 可验证的六字段契约。

## Phase Details

### Phase 1: 默认业务意图

**Goal**: 调用方无需提供工具目录，即可将受限的中文学分同步和安全组请求映射为安全的意图建议。
**Mode:** mvp
**Depends on**: Nothing (first phase)
**Requirements**: CAT-01, CAT-02, CRED-01, CRED-02, SEC-01, SEC-02
**Success Criteria** (what must be TRUE):

  1. 未传入 `tools` 的调用可只针对 `sync_credits` 与 `modify_security_group` 两个默认意图完成匹配，且不能匹配遗留音量或播放控制意图。
  2. 用户指定好医生、华医网、医博士或医博云时，可得到 `sync_credits` 及对应的 `arguments.doctor`；未指定平台时会收到列出全部四个平台的中文澄清。
  3. 用户提供允许的新增或删除、固定“起始端口/结束端口”数字格式（起始不大于结束）和单个合法 IPv4 地址时，可得到 `modify_security_group` 的受限参数建议；端口值原样传给下游 API。
  4. 缺少安全组必需参数、端口格式无效、端口顺序无效或 IP 不是合法 IPv4 时，服务要求澄清，不猜测参数，也不会执行任何业务操作。

**Plans**: TBD

- [x] 01-01-PLAN.md
- [x] 01-02-PLAN.md

### Phase 2: 请求级工具扩展

**Goal**: 调用方可为单次请求扩展可识别意图，同时持续使用不受污染的默认目录。
**Mode:** mvp
**Depends on**: Phase 1
**Requirements**: MERGE-01, MERGE-02, MERGE-03
**Success Criteria** (what must be TRUE):

  1. 调用方传入有效 `tools` 后，该次调用可从默认工具和请求工具的合并集合中识别意图。
  2. 合并集合保持默认工具在前、请求工具在后的稳定顺序；一次请求的工具不会改变后续未传工具或传入其他工具的请求结果。
  3. 请求目录内部重名，或其工具名与默认目录重名时，调用方始终收到确定性的 HTTP 422，而非覆盖既有工具或得到服务器错误。

**Plans**: TBD

### Phase 3: 契约稳定性与回归

**Goal**: Java 调用方可在默认和扩展目录场景下稳定验证所有意图结果与澄清结果。
**Mode:** mvp
**Depends on**: Phase 2
**Requirements**: API-01, TEST-01
**Success Criteria** (what must be TRUE):

  1. 默认工具、请求级合并工具、拒绝、回退和澄清结果始终包含 `intent`、`arguments`、`confidence`、`needs_clarification`、`reply` 与 `raw` 六个字段。
  2. 自动化测试可验证默认目录内容、四个平台、完整与不完整安全组请求、请求工具合并、跨请求隔离和同名工具的 422 拒绝。
  3. 所有结果均保持“只返回意图建议”的边界，未引入学分同步或安全组变更的实际执行行为。

**Plans**: TBD

## Progress

**Execution Order:** Phase 1 → Phase 2 → Phase 3

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. 默认业务意图 | 2/2 | In Progress|  |
| 2. 请求级工具扩展 | 0/TBD | Not started | - |
| 3. 契约稳定性与回归 | 0/TBD | Not started | - |
