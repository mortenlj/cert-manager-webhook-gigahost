import os

os.environ["GROUP_NAME"] = "acme-gigahost.ibidem.no"
os.environ["GIGAHOST_API_KEY"] = "flux_live_test_key"

import httpx
import pytest
from fastapi.testclient import TestClient

from ibidem.gigahost_webhook import solver
from ibidem.gigahost_webhook.main import app


@pytest.fixture(autouse=True)
def mock_gigahost_transport(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path.endswith("/dns/zones"):
            return httpx.Response(
                200,
                json={"meta": {"status": 200}, "data": [{"zone_id": "z-1", "zone_name": "example.com"}]},
            )
        if request.method == "GET" and request.url.path.endswith("/records"):
            return httpx.Response(200, json={"meta": {"status": 200}, "data": []})
        if request.method == "POST" and request.url.path.endswith("/records"):
            return httpx.Response(201, json={"meta": {"status": 201}, "data": None})
        if request.method == "DELETE":
            return httpx.Response(200, json={"meta": {"status": 200}, "data": None})
        return httpx.Response(500, json={"meta": {"status": 500, "message": "Unexpected request"}})

    monkeypatch.setattr(
        solver, "default_solver", solver.GigahostSolver("test-key", transport=httpx.MockTransport(handler))
    )


@pytest.fixture
def client():
    return TestClient(app)
