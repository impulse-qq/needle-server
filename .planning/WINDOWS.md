---
schema_version: 1
open_count: 0
waived_count: 0
fixed_count: 1
total_count: 1
last_updated: 2026-08-31T05:33:19.815Z
---

# Broken Windows Ledger

> Cross-phase defect register. With `workflow.windows_enforce` enabled, `/gsd-ship` blocks while `open_count > 0`.
> Waive with `gsd-tools windows waive <id> "<reason>"` (reason required).
> Mark fixed with `gsd-tools windows fixed <id>`.

| id | phase | kind | file | line | description | status | reason | recorded_at | resolved_at |
|----|-------|------|------|------|-------------|--------|--------|-------------|-------------|
| 1 | 01 | deviation | app/needle_service.py |  | 避免从畸形端口和 IP 中截断出看似合法的子串 | fixed |  | 2026-08-31T05:33:04.426Z | 2026-08-31T05:33:19.815Z |

````json
[
  {
    "id": 1,
    "kind": "deviation",
    "phase": "01",
    "file": "app/needle_service.py",
    "line": null,
    "description": "避免从畸形端口和 IP 中截断出看似合法的子串",
    "status": "fixed",
    "reason": "",
    "recorded_at": "2026-08-31T05:33:04.426Z",
    "resolved_at": "2026-08-31T05:33:19.815Z"
  }
]
````
