import pytest
from fastapi.testclient import TestClient

from app.main import create_app


RESPONSE_FIELDS = {"intent", "arguments", "confidence", "needs_clarification", "reply", "raw"}


class FakeNeedle:
    response = {}

    def __init__(self, tools):
        self.tools = tools

    def complete(self, text):
        return self.response


def assert_clarification_payload(response):
    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == RESPONSE_FIELDS
    assert payload["intent"] is None
    assert payload["arguments"] == {}
    assert payload["needs_clarification"] is True
    assert payload["reply"]


def test_health():
    response = TestClient(create_app()).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_default_catalog_credit_request_uses_lazy_service(monkeypatch):
    FakeNeedle.response = {"type": "refuse", "confidence": 0.67, "function_calls": []}
    monkeypatch.setattr("app.needle_service.needle.Needle", FakeNeedle)

    response = TestClient(create_app()).post("/v1/complete", json={"text": "同步好医生学分"})

    assert response.status_code == 200
    assert response.json() == {
        "intent": "sync_credits",
        "arguments": {"doctor": "好医生"},
        "confidence": 0.67,
        "needs_clarification": False,
        "reply": None,
        "raw": {
            "type": "call",
            "fallback": True,
            "confidence": 0.67,
            "function_calls": [{"name": "sync_credits", "arguments": {"doctor": "好医生"}}],
        },
    }


def test_default_catalog_security_group_request_uses_lazy_service(monkeypatch):
    FakeNeedle.response = {"type": "refuse", "confidence": 0.67, "function_calls": []}
    monkeypatch.setattr("app.needle_service.needle.Needle", FakeNeedle)

    response = TestClient(create_app()).post(
        "/v1/complete", json={"text": "新增安全组，端口 1433/1434，IP 192.0.2.1"}
    )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == RESPONSE_FIELDS
    assert payload["intent"] == "modify_security_group"
    assert payload["arguments"] == {"action": "新增", "port": "1433/1434", "ip": "192.0.2.1"}
    assert payload["needs_clarification"] is False


def test_default_catalog_incomplete_security_group_request_clarifies(monkeypatch):
    FakeNeedle.response = {"type": "refuse", "confidence": 0.67, "function_calls": []}
    monkeypatch.setattr("app.needle_service.needle.Needle", FakeNeedle)

    response = TestClient(create_app()).post("/v1/complete", json={"text": "新增安全组，端口 1433/1434"})

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == RESPONSE_FIELDS
    assert payload["intent"] == "modify_security_group"
    assert payload["arguments"] == {"action": "新增", "port": "1433/1434"}
    assert payload["needs_clarification"] is True
    assert "IP 地址" in payload["reply"]


@pytest.mark.parametrize(
    ("text", "model_call"),
    (
        ("音量调低", {"name": "set_volume", "arguments": {"level": 30}}),
        ("同步学分到某平台", {"name": "sync_credits", "arguments": {"doctor": "某平台"}}),
        ("同步学费到好医生", {"name": "sync_credits", "arguments": {"doctor": "好医生"}}),
    ),
)
def test_default_catalog_rejects_invalid_model_suggestions(text, model_call, monkeypatch):
    FakeNeedle.response = {"type": "call", "confidence": 0.9, "function_calls": [model_call]}
    monkeypatch.setattr("app.needle_service.needle.Needle", FakeNeedle)

    response = TestClient(create_app()).post("/v1/complete", json={"text": text})

    assert_clarification_payload(response)


def test_default_catalog_rejects_mixed_legacy_request(monkeypatch):
    FakeNeedle.response = {
        "type": "call",
        "confidence": 0.9,
        "function_calls": [{"name": "sync_credits", "arguments": {"doctor": "好医生"}}],
    }
    monkeypatch.setattr("app.needle_service.needle.Needle", FakeNeedle)

    response = TestClient(create_app()).post(
        "/v1/complete", json={"text": "同步好医生学分，音量调低"}
    )

    assert_clarification_payload(response)
    assert "同步好医生学分" in response.json()["reply"]
    assert "安全组" in response.json()["reply"]


def test_complete_rejects_invalid_request():
    client = TestClient(create_app())

    assert client.post("/v1/complete", json={"text": ""}).status_code == 422
    assert client.post("/v1/complete", json={"unknown": "field"}).status_code == 422
