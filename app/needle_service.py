from __future__ import annotations

from typing import Any

import needle


DEFAULT_CONFIDENCE_THRESHOLD = 0.75
PLATFORMS = ("好医生", "华医网", "医博士", "医博云")
SUPPORTED_SCOPE_REPLY = (
    "当前只支持同步学分和修改安全组。例如：同步好医生学分；"
    "新增安全组规则，端口 1433/1434，IP 192.0.2.1。"
)
CREDIT_CLARIFICATION_REPLY = "请指定要同步学分的平台：好医生、华医网、医博士、医博云。"
REFUSAL_REPLY = SUPPORTED_SCOPE_REPLY


class NeedleIntentService:
    """Translate user text into a safe, execution-free intent contract."""

    def __init__(
        self,
        tools: list[dict[str, Any]],
        confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
    ) -> None:
        self.tools = tools
        self.confidence_threshold = confidence_threshold
        self.agent = needle.Needle(tools=tools)

    def complete(self, text: str) -> dict[str, Any]:
        raw = self.agent.complete(text)
        confidence = raw.get("confidence")
        if self._contains_legacy_command(text):
            return self._clarification(raw, confidence, SUPPORTED_SCOPE_REPLY)
        calls = raw.get("function_calls") or []
        call = calls[0] if calls else self._fallback_call(text)
        is_fallback = bool(call and call.get("_fallback"))

        if is_fallback:
            public_call = {key: value for key, value in call.items() if key != "_fallback"}
            raw = {
                "type": "call",
                "fallback": True,
                "confidence": confidence,
                "function_calls": [public_call],
            }
            call = public_call

        if not isinstance(call, dict) or not isinstance(call.get("name"), str):
            reply = CREDIT_CLARIFICATION_REPLY if self._credit_related(text) else REFUSAL_REPLY
            return self._clarification(raw, confidence, reply)

        validation_reply = self._validation_reply(text, call, is_fallback)
        if validation_reply:
            return self._clarification(raw, confidence, validation_reply)

        intent = call["name"]
        arguments = call.get("arguments") or {}
        missing = self._missing_arguments(intent, arguments)
        if missing:
            return {
                "intent": intent,
                "arguments": arguments,
                "confidence": confidence,
                "needs_clarification": True,
                "reply": self._missing_reply(intent, missing),
                "raw": raw,
            }
        if not is_fallback and isinstance(confidence, (int, float)) and confidence < self.confidence_threshold:
            return {
                "intent": intent,
                "arguments": arguments,
                "confidence": confidence,
                "needs_clarification": True,
                "reply": "我不太确定你的意思，可以换一种说法吗？",
                "raw": raw,
            }
        return {
            "intent": intent,
            "arguments": arguments,
            "confidence": confidence,
            "needs_clarification": False,
            "reply": None,
            "raw": raw,
        }

    def _clarification(self, raw: dict[str, Any], confidence: Any, reply: str) -> dict[str, Any]:
        return {
            "intent": None,
            "arguments": {},
            "confidence": confidence,
            "needs_clarification": True,
            "reply": reply,
            "raw": raw,
        }

    def _fallback_call(self, text: str) -> dict[str, Any] | None:
        """Recover only explicit credit requests and formal platform names."""
        if not self._is_credit_action(text):
            return None
        platforms = self._platforms_in(text)
        if len(platforms) == 1:
            return {"name": "sync_credits", "arguments": {"doctor": platforms[0]}, "_fallback": True}
        return {"name": "sync_credits", "arguments": {}, "_fallback": True}

    def _validation_reply(self, text: str, call: dict[str, Any], is_fallback: bool) -> str | None:
        name = call["name"]
        if self._tool(name) is None:
            return SUPPORTED_SCOPE_REPLY
        if name != "sync_credits":
            return None
        arguments = call.get("arguments")
        doctor = arguments.get("doctor") if isinstance(arguments, dict) else None
        if not self._is_credit_action(text):
            return CREDIT_CLARIFICATION_REPLY
        if doctor is None and is_fallback:
            return None
        if doctor not in PLATFORMS:
            return CREDIT_CLARIFICATION_REPLY
        if len(self._platforms_in(text)) != 1:
            return CREDIT_CLARIFICATION_REPLY
        return None

    def _is_credit_action(self, text: str) -> bool:
        return (
            "同步学分" in text
            or "同步学分记录" in text
            or ("同步" in text and "学分" in text and "学费" not in text)
        )

    def _credit_related(self, text: str) -> bool:
        return "同步" in text and ("学分" in text or "学费" in text)

    def _contains_legacy_command(self, text: str) -> bool:
        return "音量" in text or "播放" in text

    def _platforms_in(self, text: str) -> list[str]:
        return [platform for platform in PLATFORMS if platform in text]

    def _tool(self, name: str) -> dict[str, Any] | None:
        return next((tool for tool in self.tools if tool.get("name") == name), None)

    def _missing_arguments(self, intent: str, arguments: dict[str, Any]) -> list[str]:
        tool = self._tool(intent)
        if not tool:
            return []
        required = tool.get("parameters", {}).get("required", [])
        return [name for name in required if name not in arguments]

    def _missing_reply(self, intent: str, missing: list[str]) -> str:
        if intent == "sync_credits" and "doctor" in missing:
            return CREDIT_CLARIFICATION_REPLY
        return f"请补充以下信息：{', '.join(missing)}。"
