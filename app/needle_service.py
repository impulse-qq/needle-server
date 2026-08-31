from __future__ import annotations

import ipaddress
import re
from typing import Any

import needle


DEFAULT_CONFIDENCE_THRESHOLD = 0.75
PLATFORMS = ("好医生", "华医网", "医博士", "医博云")
SECURITY_ACTIONS = ("新增", "删除")
SECURITY_ARGUMENTS = ("action", "port", "ip")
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

        if call["name"] == "modify_security_group":
            return self._security_group_response(raw, confidence, call)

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
        """Recover only explicit credit or security-group requests."""
        if self._is_credit_action(text):
            platforms = self._platforms_in(text)
            if len(platforms) == 1:
                return {"name": "sync_credits", "arguments": {"doctor": platforms[0]}, "_fallback": True}
            return {"name": "sync_credits", "arguments": {}, "_fallback": True}
        if "安全组" in text:
            return {
                "name": "modify_security_group",
                "arguments": self._security_group_arguments_from_text(text),
                "_fallback": True,
            }
        return None

    def _security_group_arguments_from_text(self, text: str) -> dict[str, str]:
        arguments: dict[str, str] = {}
        action = next((value for value in SECURITY_ACTIONS if value in text), None)
        if action:
            arguments["action"] = action
        port = self._labeled_value(text, "端口")
        if port:
            arguments["port"] = port
        ip = self._labeled_value(text, "IP")
        if ip:
            arguments["ip"] = ip
        return arguments

    def _labeled_value(self, text: str, label: str) -> str | None:
        match = re.search(rf"{label}\s*[:：]?\s*([^\s，,；;。]+)", text, flags=re.IGNORECASE)
        return match.group(1) if match else None

    def _security_group_response(
        self, raw: dict[str, Any], confidence: Any, call: dict[str, Any]
    ) -> dict[str, Any]:
        arguments = call.get("arguments")
        source = arguments if isinstance(arguments, dict) else {}
        valid_arguments: dict[str, str] = {}
        problems: list[str] = []
        if any(name not in SECURITY_ARGUMENTS for name in source):
            problems.append("参数")

        action = source.get("action")
        if action in SECURITY_ACTIONS:
            valid_arguments["action"] = action
        else:
            problems.append("操作")

        port = source.get("port")
        if self._valid_port(port):
            valid_arguments["port"] = port
        else:
            problems.append("端口")

        ip = source.get("ip")
        if self._valid_ipv4(ip):
            valid_arguments["ip"] = ip
        else:
            problems.append("IP 地址")

        if problems:
            return {
                "intent": "modify_security_group",
                "arguments": valid_arguments,
                "confidence": confidence,
                "needs_clarification": True,
                "reply": self._security_group_clarification(problems),
                "raw": raw,
            }
        return {
            "intent": "modify_security_group",
            "arguments": valid_arguments,
            "confidence": confidence,
            "needs_clarification": False,
            "reply": None,
            "raw": raw,
        }

    def _valid_port(self, value: Any) -> bool:
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]+/[0-9]+", value):
            return False
        left, right = value.split("/")
        return int(left) <= int(right)

    def _valid_ipv4(self, value: Any) -> bool:
        if not isinstance(value, str):
            return False
        try:
            return ipaddress.ip_address(value).version == 4
        except ValueError:
            return False

    def _security_group_clarification(self, problems: list[str]) -> str:
        fields = "、".join(dict.fromkeys(problems))
        return (
            f"请补充或修正以下安全组信息：{fields}。"
            "操作仅可为新增或删除；端口请使用无空格格式 1433/1434；"
            "IP 地址请使用单个 IPv4，例如 192.0.2.1。"
        )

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
