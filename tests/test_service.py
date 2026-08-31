import json

import pytest

from app.config import load_tools
from app.needle_service import NeedleIntentService


TOOLS_PATH = "config/tools.json"
RESPONSE_FIELDS = {"intent", "arguments", "confidence", "needs_clarification", "reply", "raw"}
PLATFORMS = ("好医生", "华医网", "医博士", "医博云")


def assert_clarification(result):
    assert set(result) == RESPONSE_FIELDS
    assert result["intent"] is None
    assert result["arguments"] == {}
    assert result["needs_clarification"] is True
    assert result["reply"]


def test_load_tools_returns_final_business_catalog():
    tools = load_tools(TOOLS_PATH)

    assert [tool["name"] for tool in tools] == ["sync_credits", "modify_security_group"]
    assert tools[0]["aliases"] == ["同步学分", "同步学分记录"]
    assert tools[0]["parameters"]["properties"]["doctor"]["enum"] == list(PLATFORMS)
    assert tools[1]["parameters"]["properties"]["action"]["enum"] == ["新增", "删除"]
    assert tools[1]["parameters"]["required"] == ["action", "port", "ip"]


def test_load_tools_rejects_empty_catalog(tmp_path):
    path = tmp_path / "tools.json"
    path.write_text("[]", encoding="utf-8")

    with pytest.raises(ValueError, match="at least one tool"):
        load_tools(str(path))


def test_load_tools_rejects_malformed_tool(tmp_path):
    path = tmp_path / "tools.json"
    path.write_text(json.dumps([{"name": "broken"}]), encoding="utf-8")

    with pytest.raises(ValueError, match="parameters"):
        load_tools(str(path))


class FakeNeedle:
    response = {}

    def __init__(self, tools):
        self.tools = tools

    def complete(self, text):
        return self.response


def service_with(response, monkeypatch):
    FakeNeedle.response = response
    monkeypatch.setattr("app.needle_service.needle.Needle", FakeNeedle)
    return NeedleIntentService(load_tools(TOOLS_PATH))


@pytest.mark.parametrize("platform", PLATFORMS)
def test_credit_alias_fallback_uses_each_formal_platform(platform, monkeypatch):
    service = service_with({"type": "refuse", "confidence": 0.31, "function_calls": []}, monkeypatch)

    result = service.complete(f"同步{platform}学分")

    assert result["intent"] == "sync_credits"
    assert result["arguments"] == {"doctor": platform}
    assert result["confidence"] == 0.31
    assert result["needs_clarification"] is False
    assert result["raw"]["fallback"] is True


@pytest.mark.parametrize(
    ("text", "intent"),
    (("同步学费到好医生", None), ("同步学分到某平台", "sync_credits")),
)
def test_invalid_credit_fallback_returns_all_platform_clarification(text, intent, monkeypatch):
    service = service_with({"type": "respond", "confidence": 0.2, "function_calls": []}, monkeypatch)

    result = service.complete(text)

    assert set(result) == RESPONSE_FIELDS
    assert result["intent"] == intent
    assert result["arguments"] == {}
    assert result["needs_clarification"] is True
    for platform in PLATFORMS:
        assert platform in result["reply"]


def test_missing_credit_platform_returns_all_platform_clarification(monkeypatch):
    service = service_with({"type": "respond", "confidence": 0.2, "function_calls": []}, monkeypatch)

    result = service.complete("同步学分")

    assert set(result) == RESPONSE_FIELDS
    assert result["intent"] == "sync_credits"
    assert result["arguments"] == {}
    assert result["needs_clarification"] is True
    for platform in PLATFORMS:
        assert platform in result["reply"]


@pytest.mark.parametrize("name", ("set_volume", "stop_playback", "unknown_intent"))
def test_model_call_outside_catalog_is_not_serialized(name, monkeypatch):
    service = service_with(
        {"type": "call", "confidence": 0.92, "function_calls": [{"name": name, "arguments": {}}]},
        monkeypatch,
    )

    result = service.complete("处理请求")

    assert_clarification(result)
    assert "同步好医生学分" in result["reply"]


@pytest.mark.parametrize(
    ("text", "arguments"),
    (("同步学分到某平台", {"doctor": "某平台"}), ("同步学费到好医生", {"doctor": "好医生"})),
)
def test_invalid_model_credit_call_is_not_serialized(text, arguments, monkeypatch):
    service = service_with(
        {"type": "call", "confidence": 0.88, "function_calls": [{"name": "sync_credits", "arguments": arguments}]},
        monkeypatch,
    )

    result = service.complete(text)

    assert_clarification(result)
    for platform in PLATFORMS:
        assert platform in result["reply"]


def test_multiple_credit_platforms_require_clarification(monkeypatch):
    service = service_with({"type": "refuse", "confidence": 0.8, "function_calls": []}, monkeypatch)

    result = service.complete("同步好医生和华医网学分")

    assert set(result) == RESPONSE_FIELDS
    assert result["intent"] == "sync_credits"
    assert result["arguments"] == {}
    assert result["needs_clarification"] is True
    for platform in PLATFORMS:
        assert platform in result["reply"]


@pytest.mark.parametrize("text", ("音量调低", "停止播放", "同步好医生学分，音量调低"))
def test_legacy_or_mixed_request_is_not_an_executable_suggestion(text, monkeypatch):
    service = service_with(
        {"type": "call", "confidence": 0.9, "function_calls": [{"name": "sync_credits", "arguments": {"doctor": "好医生"}}]},
        monkeypatch,
    )

    result = service.complete(text)

    assert_clarification(result)
    assert "同步好医生学分" in result["reply"]
    assert "安全组" in result["reply"]


def test_security_group_fallback_returns_exact_constrained_arguments(monkeypatch):
    service = service_with({"type": "refuse", "confidence": 0.31, "function_calls": []}, monkeypatch)

    result = service.complete("新增安全组，端口 1433/1434，IP 192.0.2.1")

    assert set(result) == RESPONSE_FIELDS
    assert result["intent"] == "modify_security_group"
    assert result["arguments"] == {"action": "新增", "port": "1433/1434", "ip": "192.0.2.1"}
    assert result["needs_clarification"] is False
    assert result["raw"]["fallback"] is True


def test_valid_model_security_group_call_is_normalized_before_response(monkeypatch):
    service = service_with(
        {
            "type": "call",
            "confidence": 0.92,
            "function_calls": [
                {
                    "name": "modify_security_group",
                    "arguments": {"action": "删除", "port": "1433/1434", "ip": "192.0.2.1"},
                }
            ],
        },
        monkeypatch,
    )

    result = service.complete("删除安全组，端口 1433/1434，IP 192.0.2.1")

    assert result["intent"] == "modify_security_group"
    assert result["arguments"] == {"action": "删除", "port": "1433/1434", "ip": "192.0.2.1"}
    assert result["needs_clarification"] is False


@pytest.mark.parametrize(
    ("text", "expected_arguments", "field"),
    (
        ("新增安全组，端口 1433 /1434，IP 192.0.2.1", {"action": "新增", "ip": "192.0.2.1"}, "端口"),
        ("新增安全组，端口 tcp/udp，IP 192.0.2.1", {"action": "新增", "ip": "192.0.2.1"}, "端口"),
        ("新增安全组，端口 1434/1433，IP 192.0.2.1", {"action": "新增", "ip": "192.0.2.1"}, "端口"),
        ("新增安全组，端口 1433/1434/1435，IP 192.0.2.1", {"action": "新增", "ip": "192.0.2.1"}, "端口"),
        ("新增安全组，端口 1433/1434，IP 2001:db8::1", {"action": "新增", "port": "1433/1434"}, "IP 地址"),
        ("新增安全组，端口 1433/1434，IP 192.0.2.1/24", {"action": "新增", "port": "1433/1434"}, "IP 地址"),
        ("新增安全组，端口 1433/1434，IP 192.0.2.1.5", {"action": "新增", "port": "1433/1434"}, "IP 地址"),
    ),
)
def test_invalid_security_group_fallback_clarifies_without_substituting_values(
    text, expected_arguments, field, monkeypatch
):
    service = service_with({"type": "refuse", "confidence": 0.31, "function_calls": []}, monkeypatch)

    result = service.complete(text)

    assert set(result) == RESPONSE_FIELDS
    assert result["intent"] == "modify_security_group"
    assert result["arguments"] == expected_arguments
    assert result["needs_clarification"] is True
    assert field in result["reply"]
    assert "新增或删除" in result["reply"]
    assert "1433/1434" in result["reply"]
    assert "192.0.2.1" in result["reply"]
    assert text.split("，")[1] not in result["reply"]


def test_security_group_model_call_aggregates_errors_and_preserves_valid_values(monkeypatch):
    service = service_with(
        {
            "type": "call",
            "confidence": 0.92,
            "function_calls": [
                {
                    "name": "modify_security_group",
                    "arguments": {"action": "新增", "port": "1434/1433", "ip": "192.0.2.1/24"},
                }
            ],
        },
        monkeypatch,
    )

    result = service.complete("新增安全组")

    assert result["intent"] == "modify_security_group"
    assert result["arguments"] == {"action": "新增"}
    assert result["needs_clarification"] is True
    assert "端口" in result["reply"]
    assert "IP 地址" in result["reply"]
    assert "1434/1433" not in result["reply"]
    assert "192.0.2.1/24" not in result["reply"]
