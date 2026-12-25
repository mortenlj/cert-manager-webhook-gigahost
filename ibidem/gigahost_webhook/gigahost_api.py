from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

BASE_URL = "https://api.gigahost.no/api/v0"


class GigahostApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message
        super().__init__(f"Gigahost API error (status {status}): {message}")


@dataclass(frozen=True)
class Zone:
    zone_id: str
    zone_name: str


@dataclass(frozen=True)
class Record:
    record_id: str
    record_name: str
    record_type: str
    record_value: str
    record_ttl: int | None = None
    record_priority: int | None = None


@dataclass(frozen=True)
class RecordRequest:
    name: str
    type: str
    value: str
    ttl: int | None = None

    def to_payload(self) -> dict[str, str | int]:
        payload: dict[str, str | int] = {
            "record_name": self.name,
            "record_type": self.type,
            "record_value": self.value,
        }
        if self.ttl is not None:
            payload["record_ttl"] = self.ttl
        return payload


def _parse_optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise TypeError(f"Invalid numeric field: {value!r}")
    if isinstance(value, (int, float)):
        return int(value)
    return int(str(value).strip())


def _parse_zone(data: Any) -> Zone:
    return Zone(zone_id=str(data["zone_id"]), zone_name=str(data["zone_name"]))


def _parse_record(data: Any) -> Record:
    return Record(
        record_id=str(data["record_id"]),
        record_name=str(data["record_name"]),
        record_type=str(data["record_type"]),
        record_value=str(data["record_value"]),
        record_ttl=_parse_optional_int(data.get("record_ttl")),
        record_priority=_parse_optional_int(data.get("record_priority")),
    )


class GigahostClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = BASE_URL,
        timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._api_key = api_key
        self._base_url = base_url
        self._timeout = timeout
        self._transport = transport

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        async with httpx.AsyncClient(
            base_url=self._base_url,
            timeout=self._timeout,
            transport=self._transport,
        ) as client:
            response = await client.request(
                method,
                path,
                params=params,
                json=json_body,
                headers={"Authorization": f"Bearer {self._api_key}", "Accept": "application/json"},
            )

        try:
            envelope = response.json()
        except ValueError:
            envelope = {}
        if not isinstance(envelope, dict):
            envelope = {}

        meta = envelope.get("meta")
        if not isinstance(meta, dict):
            meta = {}

        raw_status = meta.get("status")
        try:
            parsed_status = int(raw_status) if raw_status is not None else 0
        except TypeError, ValueError:
            parsed_status = 0
        status = parsed_status or response.status_code

        if status >= 400:
            message = str(meta.get("message") or "") or response.text
            raise GigahostApiError(status=status, message=message)

        return envelope.get("data")

    async def list_zones(self) -> list[Zone]:
        data = await self._request("GET", "/dns/zones")
        return [_parse_zone(item) for item in (data or [])]

    async def list_records(self, zone_id: str) -> list[Record]:
        path = f"/dns/zones/{quote(zone_id, safe='')}/records"
        data = await self._request("GET", path)
        return [_parse_record(item) for item in (data or [])]

    async def create_record(self, zone_id: str, record: RecordRequest) -> None:
        path = f"/dns/zones/{quote(zone_id, safe='')}/records"
        await self._request("POST", path, json_body=record.to_payload())

    async def delete_record(self, zone_id: str, record_id: str, name: str, record_type: str, value: str) -> None:
        path = f"/dns/zones/{quote(zone_id, safe='')}/records/{quote(record_id, safe='')}"
        await self._request(
            "DELETE",
            path,
            params={"name": name, "type": record_type, "value": value},
        )
