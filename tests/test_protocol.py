import logging

from fastapi.testclient import TestClient

from ibidem.gigahost_webhook import solver
from ibidem.gigahost_webhook.config import settings


def test_present(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    payload = {
        "apiVersion": f"{settings.group_name}/v1alpha1",
        "kind": "ChallengePayload",
        "request": {
            "uid": "123",
            "action": "Present",
            "type": "dns-01",
            "dnsName": "_acme-challenge.example.com",
            "resolvedFQDN": "_acme-challenge.example.com",
            "key": "key",
            "resourceNamespace": "default",
        },
    }
    resp = client.post(f"/apis/{settings.group_name}/v1alpha1/gigahost", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["response"]["uid"] == "123"
    assert data["response"]["success"] is True

    assert any(
        r.levelno == logging.INFO
        and r.getMessage() == "Handling challenge"
        and r.uid == "123"
        and r.action == "Present"
        and r.dnsName == "_acme-challenge.example.com"
        for r in caplog.records
    )
    assert any(
        r.levelno == logging.INFO and r.getMessage() == "Challenge handled" and r.uid == "123" and r.action == "Present"
        for r in caplog.records
    )


def test_cleanup(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    payload = {
        "apiVersion": f"{settings.group_name}/v1alpha1",
        "kind": "ChallengePayload",
        "request": {
            "uid": "456",
            "action": "CleanUp",
            "type": "dns-01",
            "dnsName": "_acme-challenge.example.com",
            "resolvedFQDN": "_acme-challenge.example.com",
            "key": "key",
            "resourceNamespace": "default",
        },
    }
    resp = client.post(f"/apis/{settings.group_name}/v1alpha1/gigahost", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["response"]["uid"] == "456"
    assert data["response"]["success"] is True

    assert any(
        r.levelno == logging.INFO
        and r.getMessage() == "Handling challenge"
        and r.uid == "456"
        and r.action == "CleanUp"
        and r.dnsName == "_acme-challenge.example.com"
        for r in caplog.records
    )
    assert any(
        r.levelno == logging.INFO and r.getMessage() == "Challenge handled" and r.uid == "456" and r.action == "CleanUp"
        for r in caplog.records
    )


def test_request_none(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    payload = {"apiVersion": f"{settings.group_name}/v1alpha1", "kind": "ChallengePayload", "request": None}
    resp = client.post(f"/apis/{settings.group_name}/v1alpha1/gigahost", json=payload)
    assert resp.status_code == 400
    data = resp.json()
    assert data["kind"] == "Status"
    assert data["apiVersion"] == "v1"
    assert data["status"] == "Failure"
    assert data["message"] == "payload request field cannot be empty"
    assert any(
        r.levelno == logging.WARNING and "payload request field cannot be empty" in r.getMessage()
        for r in caplog.records
    )


def test_unknown_action(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    payload = {
        "apiVersion": f"{settings.group_name}/v1alpha1",
        "kind": "ChallengePayload",
        "request": {"uid": "1", "action": "Foo", "dnsName": "example.com"},
    }
    resp = client.post(f"/apis/{settings.group_name}/v1alpha1/gigahost", json=payload)
    assert resp.status_code == 400
    assert any(
        r.levelno == logging.WARNING and "unknown action" in r.getMessage() and r.uid == "1" and r.action == "Foo"
        for r in caplog.records
    )


def test_unsupported_challenge_type(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    payload = {
        "apiVersion": f"{settings.group_name}/v1alpha1",
        "kind": "ChallengePayload",
        "request": {"uid": "1", "action": "Present", "type": "http-01", "dnsName": "example.com"},
    }
    resp = client.post(f"/apis/{settings.group_name}/v1alpha1/gigahost", json=payload)
    assert resp.status_code == 400
    data = resp.json()
    assert data["status"] == "Failure"
    assert data["message"] == "unknown challenge type"
    assert any(
        r.levelno == logging.WARNING and "unknown challenge type" in r.getMessage() and r.uid == "1"
        for r in caplog.records
    )


def test_solver_exception(client: TestClient, monkeypatch, caplog):
    caplog.set_level(logging.INFO)

    def raise_exc(req):
        raise RuntimeError("boom")

    monkeypatch.setattr(solver, "present", raise_exc)
    payload = {
        "apiVersion": f"{settings.group_name}/v1alpha1",
        "kind": "ChallengePayload",
        "request": {"uid": "789", "action": "Present", "type": "dns-01", "dnsName": "example.com"},
    }
    resp = client.post(f"/apis/{settings.group_name}/v1alpha1/gigahost", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["response"]["uid"] == "789"
    assert data["response"]["success"] is False
    assert data["response"]["status"]["message"] == "boom"
    assert data["response"]["status"]["status"] == "Failed"
    assert any(
        r.levelno == logging.ERROR and r.getMessage() == "solver failed" and r.uid == "789" and r.action == "Present"
        for r in caplog.records
    )


def test_get_on_challenge_path(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    resp = client.get(f"/apis/{settings.group_name}/v1alpha1/gigahost")
    assert resp.status_code == 405
    assert any(
        r.levelno == logging.WARNING
        and r.getMessage() == "Request rejected"
        and r.method == "GET"
        and r.path == f"/apis/{settings.group_name}/v1alpha1/gigahost"
        and r.status == 405
        and r.detail == "Method Not Allowed"
        for r in caplog.records
    )


def test_wrong_solver_404(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    payload = {
        "apiVersion": f"{settings.group_name}/v1alpha1",
        "kind": "ChallengePayload",
        "request": {"uid": "1", "action": "Present"},
    }
    resp = client.post(f"/apis/{settings.group_name}/v1alpha1/othersolver", json=payload)
    assert resp.status_code == 404
    assert any(
        r.levelno == logging.WARNING
        and r.getMessage() == "Request rejected"
        and r.method == "POST"
        and r.path == f"/apis/{settings.group_name}/v1alpha1/othersolver"
        and r.status == 404
        and r.detail == "Not Found"
        for r in caplog.records
    )


def test_discovery_apis(client: TestClient):
    resp = client.get("/apis")
    assert resp.status_code == 200
    data = resp.json()
    assert data["kind"] == "APIGroupList"
    groups = [g for g in data["groups"] if g["name"] == settings.group_name]
    assert groups


def test_discovery_api_group(client: TestClient):
    resp = client.get(f"/apis/{settings.group_name}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["kind"] == "APIGroup"
    assert data["name"] == settings.group_name


def test_discovery_api_resource_list(client: TestClient):
    resp = client.get(f"/apis/{settings.group_name}/v1alpha1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["kind"] == "APIResourceList"
    assert data["groupVersion"] == f"{settings.group_name}/v1alpha1"
    assert any(r["name"] == "gigahost" for r in data["resources"])


def test_challenge_wrong_typed_request_field(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    payload = {"apiVersion": f"{settings.group_name}/v1alpha1", "kind": "ChallengePayload", "request": "oops"}
    resp = client.post(f"/apis/{settings.group_name}/v1alpha1/gigahost", json=payload)
    assert resp.status_code == 422
    assert any(
        r.levelno == logging.WARNING
        and r.getMessage() == "Request failed validation"
        and r.method == "POST"
        and r.path == f"/apis/{settings.group_name}/v1alpha1/gigahost"
        and any(e["loc"] == ("body", "request") and "msg" in e for e in r.errors)
        for r in caplog.records
    )


def test_challenge_invalid_json(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    resp = client.post(
        f"/apis/{settings.group_name}/v1alpha1/gigahost",
        content="not json",
        headers={"content-type": "application/json"},
    )
    assert resp.status_code == 422
    assert any(
        r.levelno == logging.WARNING
        and r.getMessage() == "Request failed validation"
        and r.method == "POST"
        and r.path == f"/apis/{settings.group_name}/v1alpha1/gigahost"
        and any("body" in e["loc"] and "msg" in e for e in r.errors)
        for r in caplog.records
    )


def test_discovery_unknown_group_404(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    resp = client.get("/apis/not-a-real-group")
    assert resp.status_code == 404
    assert any(
        r.levelno == logging.WARNING
        and r.getMessage() == "Request rejected"
        and r.method == "GET"
        and r.path == "/apis/not-a-real-group"
        and r.status == 404
        and r.detail == "Not Found"
        for r in caplog.records
    )


def test_discovery_logs(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    for path in ["/apis", f"/apis/{settings.group_name}", f"/apis/{settings.group_name}/v1alpha1", "/version"]:
        assert client.get(path).status_code == 200

    messages = [r.getMessage() for r in caplog.records if r.levelno == logging.INFO]
    assert "Serving API group list" in messages
    assert "Serving API group" in messages
    assert "Serving API resource list" in messages
    assert "Serving version" in messages


def test_probes(client: TestClient, caplog):
    caplog.set_level(logging.INFO)
    for path in ["/healthz", "/readyz", "/livez"]:
        resp = client.get(path)
        assert resp.status_code == 200
    assert [r for r in caplog.records if r.name.startswith("ibidem.gigahost_webhook")] == []


def test_settings_requires_group_name():
    import os

    from pydantic import ValidationError

    from ibidem.gigahost_webhook import config

    old = os.environ.pop("GROUP_NAME", None)
    try:
        config.Settings()
    except ValidationError as e:
        msg = str(e)
        assert "group_name" in msg or "GROUP_NAME" in msg
    else:
        assert False, "Expected ValidationError"
    finally:
        if old is not None:
            os.environ["GROUP_NAME"] = old
        else:
            os.environ["GROUP_NAME"] = "acme-gigahost.ibidem.no"
        config.settings = config.Settings()
