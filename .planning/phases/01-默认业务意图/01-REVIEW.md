---
phase: 01-默认业务意图
reviewed: 2026-08-31T05:36:02Z
depth: standard
files_reviewed: 4
files_reviewed_list:
  - app/needle_service.py
  - config/tools.json
  - tests/test_service.py
  - tests/test_api.py
findings:
  critical: 2
  warning: 0
  info: 0
  total: 2
status: issues_found
---

# Phase 01: Code Review Report

**Reviewed:** 2026-08-31T05:36:02Z
**Depth:** standard
**Files Reviewed:** 4
**Status:** issues_found

## Summary

审查了 Phase 01 的默认目录、意图归一化逻辑及服务/API 回归测试，并结合 Phase 01 提交和计划中的“模型调用必须先经过目录与输入边界校验”要求追踪了调用路径。测试套件虽全部通过（38 passed），但安全组模型调用存在两条可复现的高风险绕过：它既不验证调用名是否属于当前加载目录，也不验证用户文本确实提出了安全组变更。两者都会向下游 Java 调用方发布可执行形态的安全组建议。

## Narrative Findings (AI reviewer)

## Critical Issues

### CR-01: 安全组模型调用绕过当前工具目录白名单

**File:** `app/needle_service.py:57-58`
**Issue:** `modify_security_group` 在 `_validation_reply()` 的 `_tool(name)` 白名单检查之前直接进入 `_security_group_response()`。因此，只要 Needle 输出这个名字，服务就会接受它，即使构造该服务的 `tools` 根本不包含该工具。已复现：以只包含 `only_other_tool` 的目录构造服务，再返回完整的 `modify_security_group` 模型调用，结果仍为 `needs_clarification=false` 的安全组建议。这违反了 Phase 01 对“模型返回的名称必须在已加载目录中”的边界，允许模型幻觉或被污染的模型输出跨目录发布敏感建议。

**Fix:** 在按 intent 分发前先统一验证目录成员资格；例如先执行 `_validation_reply()`，确认 `self._tool(call["name"])` 存在后才调用 `_security_group_response()`。为此添加回归测试：目录不含 `modify_security_group` 时，完整的同名模型调用必须返回 `intent=null`、`arguments={}` 和澄清回复。

```python
validation_reply = self._validation_reply(text, call, is_fallback)
if validation_reply:
    return self._clarification(raw, confidence, validation_reply)
if call["name"] == "modify_security_group":
    return self._security_group_response(raw, confidence, call)
```

### CR-02: 模型可在无安全组请求的文本上发布完整安全组建议

**File:** `app/needle_service.py:57-58, 136-180`
**Issue:** 安全组分支只校验模型提供的 `action`、`port` 和 `ip`，完全不将其与原始用户文本关联。已复现：默认目录下，对“今天上海天气如何？”返回一个完整的 `modify_security_group` 函数调用，服务会发布 `新增 1433/1434 192.0.2.1`，且 `needs_clarification=false`。这不满足 SEC-01 中“用户可将明确的安全组变更请求匹配为”该意图的条件，也与本阶段对不可信 Needle 输出只作为建议、需在公开序列化前受约束的安全边界相冲突。下游若将非澄清建议送入后续工作流，就可能把一次无关请求误变为网络规则变更建议。

**Fix:** 为模型调用和回退调用共用“明确安全组请求”验证：至少要求文本包含 `安全组`，并要求文本中存在与最终 `action` 一致的精确“新增”或“删除”；缺失时返回非可执行澄清。添加参数化回归测试，覆盖无关文本和动作相反的文本，即使 FakeNeedle 给出完整合法参数也不得得到 `needs_clarification=false`。

---

_Reviewed: 2026-08-31T05:36:02Z_
_Reviewer: the agent (gsd-code-reviewer)_
_Depth: standard_
