import json

import httpx
import pytest

from ibidem.gigahost_webhook.gigahost_api import (
    BASE_URL,
    GigahostApiError,
    GigahostClient,
    Record,
    RecordRequest,
    Zone,
)

API_KEY = "flux_live_test_key"


@pytest.fixture
def anyio_backend():
    return "asyncio"


def mock_client(handler) -> tuple[GigahostClient, list[httpx.Request]]:
    requests: list[httpx.Request] = []

    def capture(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return handler(request)

    return GigahostClient(API_KEY, transport=httpx.MockTransport(capture)), requests


@pytest.mark.anyio
async def test_list_zones_sends_bearer_auth_and_parses_zones():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "meta": {"status": 200},
                "data": [
                    {"zone_id": "z-42", "zone_name": "example.no", "external_dns": "ns1.gigahost.no"},
                    {"zone_id": "z-43", "zone_name": "example.com", "owner": "team"},
                ],
            },
        )

    client, requests = mock_client(handler)
    zones = await client.list_zones()

    assert zones == [Zone(zone_id="z-42", zone_name="example.no"), Zone(zone_id="z-43", zone_name="example.com")]
    assert len(requests) == 1
    request = requests[0]
    assert request.method == "GET"
    assert request.url == f"{BASE_URL}/dns/zones"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert request.headers["Accept"] == "application/json"


@pytest.mark.anyio
async def test_list_records_parses_number_string_and_null_numeric_fields():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "meta": {"status": 200},
                "data": [
                    {
                        "record_id": "rec-1",
                        "record_name": "@",
                        "record_type": "A",
                        "record_value": "192.0.2.1",
                        "record_ttl": "300",
                        "record_priority": None,
                    },
                    {
                        "record_id": "rec-2",
                        "record_name": "_acme-challenge",
                        "record_type": "TXT",
                        "record_value": "token-value",
                        "record_ttl": 60,
                        "record_priority": "10",
                    },
                ],
            },
        )

    client, requests = mock_client(handler)
    records = await client.list_records("z-42")

    assert records == [
        Record("rec-1", "@", "A", "192.0.2.1", record_ttl=300, record_priority=None),
        Record("rec-2", "_acme-challenge", "TXT", "token-value", record_ttl=60, record_priority=10),
    ]
    assert requests[0].method == "GET"
    assert requests[0].url == f"{BASE_URL}/dns/zones/z-42/records"
    assert requests[0].headers["Authorization"] == f"Bearer {API_KEY}"


@pytest.mark.anyio
async def test_meta_status_and_message_are_authoritative():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"meta": {"status": 403, "message": "Access denied"}, "data": None})

    client, _ = mock_client(handler)
    with pytest.raises(GigahostApiError) as exc_info:
        await client.list_zones()

    assert exc_info.value.status == 403
    assert "Access denied" in str(exc_info.value)


@pytest.mark.anyio
@pytest.mark.parametrize("meta", [{}, {"status": 0}, {"status": "0"}, {"status": "unknown"}])
async def test_error_falls_back_to_http_status(meta):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"meta": {**meta, "message": "Record not found."}, "data": None})

    client, _ = mock_client(handler)
    with pytest.raises(GigahostApiError) as exc_info:
        await client.list_records("z-42")

    assert exc_info.value.status == 404
    assert "Record not found." in str(exc_info.value)


@pytest.mark.anyio
async def test_create_record_sends_expected_body_and_auth():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json={"meta": {"status": 201}, "data": None})

    client, requests = mock_client(handler)
    await client.create_record("z-42", RecordRequest("_acme-challenge", "TXT", "token", ttl=60))

    assert len(requests) == 1
    request = requests[0]
    assert request.method == "POST"
    assert request.url == f"{BASE_URL}/dns/zones/z-42/records"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert request.headers["Content-Type"] == "application/json"
    assert json.loads(request.content) == {
        "record_name": "_acme-challenge",
        "record_type": "TXT",
        "record_value": "token",
        "record_ttl": 60,
    }


@pytest.mark.anyio
async def test_create_record_without_ttl_omits_ttl():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json={"meta": {"status": 201}, "data": None})

    client, requests = mock_client(handler)
    await client.create_record("z-42", RecordRequest("_acme-challenge", "TXT", "token"))

    assert json.loads(requests[0].content) == {
        "record_name": "_acme-challenge",
        "record_type": "TXT",
        "record_value": "token",
    }


@pytest.mark.anyio
async def test_duplicate_create_surfaces_400_message_without_retry():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400, json={"meta": {"status": 400, "message": "This record already exists."}, "data": None}
        )

    client, requests = mock_client(handler)
    with pytest.raises(GigahostApiError) as exc_info:
        await client.create_record("z-42", RecordRequest("_acme-challenge", "TXT", "token"))

    assert exc_info.value.status == 400
    assert "This record already exists." in str(exc_info.value)
    assert len(requests) == 1


@pytest.mark.anyio
async def test_delete_record_uses_path_id_and_query_selector():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"meta": {"status": 200}, "data": None})

    client, requests = mock_client(handler)
    await client.delete_record("z-42", "hash-123", "_acme-challenge.example.no", "TXT", "token+value/=")

    assert len(requests) == 1
    request = requests[0]
    assert request.method == "DELETE"
    assert request.url.path == "/api/v0/dns/zones/z-42/records/hash-123"
    assert dict(request.url.params) == {
        "name": "_acme-challenge.example.no",
        "type": "TXT",
        "value": "token+value/=",
    }
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"


@pytest.mark.anyio
async def test_rate_limit_fails_fast_without_retry():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"meta": {"status": 429, "message": "Too Many Requests"}, "data": None})

    client, requests = mock_client(handler)
    with pytest.raises(GigahostApiError) as exc_info:
        await client.list_zones()

    assert exc_info.value.status == 429
    assert "Too Many Requests" in str(exc_info.value)
    assert len(requests) == 1


@pytest.mark.anyio
async def test_non_json_error_response_uses_http_status_and_text():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Service Unavailable")

    client, _ = mock_client(handler)
    with pytest.raises(GigahostApiError) as exc_info:
        await client.list_zones()

    assert exc_info.value.status == 503
    assert "Service Unavailable" in str(exc_info.value)
