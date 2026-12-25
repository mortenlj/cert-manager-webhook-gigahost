import json
import os

import httpx
import pytest
from pydantic import ValidationError

from ibidem.gigahost_webhook import config
from ibidem.gigahost_webhook.api.schemas import ChallengeRequest
from ibidem.gigahost_webhook.gigahost_api import GigahostApiError
from ibidem.gigahost_webhook.solver import GigahostSolver

API_KEY = "flux_live_test_key"
BASE_URL = "https://api.gigahost.no/api/v0"


@pytest.fixture
def anyio_backend():
    return "asyncio"


def make_solver(handler) -> tuple[GigahostSolver, list[httpx.Request]]:
    requests: list[httpx.Request] = []

    def capture(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return handler(request)

    return GigahostSolver(API_KEY, transport=httpx.MockTransport(capture)), requests


def zones_response(zones) -> httpx.Response:
    return httpx.Response(200, json={"meta": {"status": 200}, "data": zones})


def challenge(resolved_fqdn: str | None, key: str = "token-value", action: str = "Present") -> ChallengeRequest:
    return ChallengeRequest(
        uid="uid-1",
        action=action,
        type="dns-01",
        dns_name=resolved_fqdn or "",
        resolved_fqdn=resolved_fqdn,
        key=key,
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("fqdn", "expected_name"),
    [
        ("_acme-challenge.www.example.no", "_acme-challenge.www"),
        ("example.no", "@"),
    ],
)
async def test_present_creates_txt_record_with_relative_name(fqdn, expected_name):
    zones = [{"zone_id": "z-1", "zone_name": "example.no"}]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return zones_response(zones)
        return httpx.Response(201, json={"meta": {"status": 201}, "data": None})

    solver, requests = make_solver(handler)
    await solver.present(challenge(fqdn))

    assert len(requests) == 2
    create_request = requests[1]
    assert create_request.method == "POST"
    assert create_request.url == f"{BASE_URL}/dns/zones/z-1/records"
    assert create_request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert json.loads(create_request.content) == {
        "record_name": expected_name,
        "record_type": "TXT",
        "record_value": "token-value",
    }


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("fqdn", "expected_zone_id", "expected_name"),
    [
        ("_acme-challenge.WWW.sub.example.no.", "z-sub", "_acme-challenge.WWW"),
        ("sub.example.no", "z-sub", "@"),
    ],
)
async def test_zone_matching_prefers_longest_suffix_case_insensitive(fqdn, expected_zone_id, expected_name):
    zones = [
        {"zone_id": "z-parent", "zone_name": "example.no"},
        {"zone_id": "z-sub", "zone_name": "sub.example.no"},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return zones_response(zones)
        return httpx.Response(201, json={"meta": {"status": 201}, "data": None})

    solver, requests = make_solver(handler)
    await solver.present(challenge(fqdn))

    assert requests[1].url == f"{BASE_URL}/dns/zones/{expected_zone_id}/records"
    assert json.loads(requests[1].content)["record_name"] == expected_name


@pytest.mark.anyio
async def test_present_duplicate_400_is_success():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return zones_response([{"zone_id": "z-1", "zone_name": "example.no"}])
        return httpx.Response(
            400, json={"meta": {"status": 400, "message": "This record already exists."}, "data": None}
        )

    solver, _ = make_solver(handler)
    await solver.present(challenge("_acme-challenge.example.no"))


@pytest.mark.anyio
async def test_present_other_400_is_failure():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return zones_response([{"zone_id": "z-1", "zone_name": "example.no"}])
        return httpx.Response(400, json={"meta": {"status": 400, "message": "Invalid record value"}, "data": None})

    solver, _ = make_solver(handler)
    with pytest.raises(GigahostApiError) as exc_info:
        await solver.present(challenge("_acme-challenge.example.no"))

    assert exc_info.value.status == 400
    assert "Invalid record value" in str(exc_info.value)


@pytest.mark.anyio
async def test_no_matching_zone_fails():
    solver, requests = make_solver(lambda request: zones_response([{"zone_id": "z-1", "zone_name": "example.no"}]))
    with pytest.raises(ValueError, match="no matching zone for _acme-challenge.other.org"):
        await solver.present(challenge("_acme-challenge.other.org"))
    assert len(requests) == 1


@pytest.mark.anyio
async def test_missing_resolved_fqdn_fails_before_api_call():
    solver, requests = make_solver(lambda request: zones_response([]))
    with pytest.raises(ValueError, match="resolvedFQDN is required"):
        await solver.present(challenge(None))
    assert requests == []


@pytest.mark.anyio
@pytest.mark.parametrize("record_name", ["_acme-challenge", "_ACME-CHALLENGE.EXAMPLE.NO"])
async def test_cleanup_deletes_matching_txt_record(record_name):
    records = [
        {
            "record_id": "rec-other-key",
            "record_name": "_acme-challenge",
            "record_type": "TXT",
            "record_value": "other-key",
            "record_ttl": "300",
        },
        {
            "record_id": "rec-other-name",
            "record_name": "unrelated",
            "record_type": "TXT",
            "record_value": "token-value",
            "record_ttl": "300",
        },
        {
            "record_id": "rec-wrong-type",
            "record_name": "_acme-challenge",
            "record_type": "A",
            "record_value": "token-value",
            "record_ttl": "300",
        },
        {
            "record_id": "rec-match",
            "record_name": record_name,
            "record_type": "TXT",
            "record_value": "token-value",
            "record_ttl": "300",
        },
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/dns/zones"):
            return zones_response([{"zone_id": "z-1", "zone_name": "example.no"}])
        if request.method == "GET":
            return httpx.Response(200, json={"meta": {"status": 200}, "data": records})
        return httpx.Response(200, json={"meta": {"status": 200}, "data": None})

    solver, requests = make_solver(handler)
    await solver.cleanup(challenge("_acme-challenge.example.no", action="CleanUp"))

    assert len(requests) == 3
    delete_request = requests[2]
    assert delete_request.method == "DELETE"
    assert delete_request.url.path == "/api/v0/dns/zones/z-1/records/rec-match"
    assert dict(delete_request.url.params) == {
        "name": record_name,
        "type": "TXT",
        "value": "token-value",
    }
    assert delete_request.headers["Authorization"] == f"Bearer {API_KEY}"


@pytest.mark.anyio
async def test_cleanup_without_matches_is_noop():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/dns/zones"):
            return zones_response([{"zone_id": "z-1", "zone_name": "example.no"}])
        return httpx.Response(
            200,
            json={
                "meta": {"status": 200},
                "data": [
                    {
                        "record_id": "rec-1",
                        "record_name": "_acme-challenge",
                        "record_type": "TXT",
                        "record_value": "different-key",
                        "record_ttl": None,
                    }
                ],
            },
        )

    solver, requests = make_solver(handler)
    await solver.cleanup(challenge("_acme-challenge.example.no", action="CleanUp"))

    assert len(requests) == 2
    assert all(request.method == "GET" for request in requests)


@pytest.mark.anyio
async def test_cleanup_deletes_all_matches():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/dns/zones"):
            return zones_response([{"zone_id": "z-1", "zone_name": "example.no"}])
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "meta": {"status": 200},
                    "data": [
                        {
                            "record_id": "rec-1",
                            "record_name": "_acme-challenge",
                            "record_type": "TXT",
                            "record_value": "token-value",
                        },
                        {
                            "record_id": "rec-2",
                            "record_name": "_acme-challenge",
                            "record_type": "TXT",
                            "record_value": "token-value",
                        },
                    ],
                },
            )
        return httpx.Response(200, json={"meta": {"status": 200}, "data": None})

    solver, requests = make_solver(handler)
    await solver.cleanup(challenge("_acme-challenge.example.no", action="CleanUp"))

    delete_requests = [request for request in requests if request.method == "DELETE"]
    assert [request.url.path.rsplit("/", 1)[-1] for request in delete_requests] == ["rec-1", "rec-2"]


def test_settings_requires_gigahost_api_key():
    old = os.environ.pop("GIGAHOST_API_KEY", None)
    try:
        config.Settings()
    except ValidationError as e:
        assert "gigahost_api_key" in str(e) or "GIGAHOST_API_KEY" in str(e)
    else:
        assert False, "Expected ValidationError"
    finally:
        if old is not None:
            os.environ["GIGAHOST_API_KEY"] = old


def test_settings_masks_api_key_in_repr():
    assert config.settings.gigahost_api_key.get_secret_value() == "flux_live_test_key"
    assert "flux_live_test_key" not in str(config.settings)
    assert "flux_live_test_key" not in repr(config.settings)
