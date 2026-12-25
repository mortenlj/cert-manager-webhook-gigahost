import logging

import httpx

from ibidem.gigahost_webhook.api.schemas import ChallengeRequest
from ibidem.gigahost_webhook.config import settings
from ibidem.gigahost_webhook.gigahost_api import GigahostApiError, GigahostClient, RecordRequest, Zone

log = logging.getLogger(__name__)

SOLVER_NAME = "gigahost"


class GigahostSolver:
    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None):
        self._client = GigahostClient(api_key=api_key, transport=transport)

    async def _resolve_zone(self, fqdn: str | None) -> tuple[Zone, str]:
        if not fqdn or not fqdn.rstrip("."):
            raise ValueError("resolvedFQDN is required")
        normalized_fqdn = fqdn.rstrip(".")
        comparison_fqdn = normalized_fqdn.lower()
        zones = await self._client.list_zones()
        candidates: list[tuple[Zone, str]] = []
        for zone in zones:
            zone_name = zone.zone_name.rstrip(".")
            if comparison_fqdn == zone_name.lower():
                candidates.append((zone, "@"))
            elif comparison_fqdn.endswith("." + zone_name.lower()):
                candidates.append((zone, normalized_fqdn[: -(len(zone_name) + 1)]))
        if not candidates:
            raise ValueError(f"no matching zone for {fqdn}")
        return max(candidates, key=lambda candidate: len(candidate[0].zone_name))

    async def present(self, request: ChallengeRequest) -> None:
        zone, record_name = await self._resolve_zone(request.resolved_fqdn)
        log.info(
            "Presenting challenge",
            extra={"uid": request.uid, "dnsName": request.dns_name, "zone": zone.zone_name, "recordName": record_name},
        )
        try:
            await self._client.create_record(zone.zone_id, RecordRequest(record_name, "TXT", request.key))
        except GigahostApiError as e:
            if e.status == 400 and "already exists" in e.message.lower():
                log.info("TXT challenge record already exists", extra={"uid": request.uid, "zone": zone.zone_name})
                return
            raise

    async def cleanup(self, request: ChallengeRequest) -> None:
        zone, record_name = await self._resolve_zone(request.resolved_fqdn)
        records = await self._client.list_records(zone.zone_id)
        comparison_fqdn = (request.resolved_fqdn or "").rstrip(".").lower()
        comparison_name = record_name.lower()
        matches = [
            record
            for record in records
            if record.record_type == "TXT"
            and record.record_value == request.key
            and record.record_name.lower() in {comparison_name, comparison_fqdn}
        ]
        log.info(
            "Cleaning up challenge",
            extra={"uid": request.uid, "dnsName": request.dns_name, "zone": zone.zone_name, "matches": len(matches)},
        )
        for record in matches:
            await self._client.delete_record(
                zone.zone_id,
                record.record_id,
                name=record.record_name,
                record_type=record.record_type,
                value=record.record_value,
            )


default_solver = GigahostSolver(settings.gigahost_api_key.get_secret_value())


async def present(request: ChallengeRequest) -> None:
    await default_solver.present(request)


async def cleanup(request: ChallengeRequest) -> None:
    await default_solver.cleanup(request)
