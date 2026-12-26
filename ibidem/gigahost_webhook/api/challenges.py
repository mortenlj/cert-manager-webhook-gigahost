import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from lightkube.models.meta_v1 import ListMeta, Status

from ibidem.gigahost_webhook import solver
from ibidem.gigahost_webhook.api.schemas import ChallengePayload, ChallengeResponse
from ibidem.gigahost_webhook.config import settings

router = APIRouter()

log = logging.getLogger(__name__)

group = settings.group_name


@router.post(f"/apis/{group}/v1alpha1/gigahost")
async def challenge(payload: ChallengePayload):
    if payload.request is None:
        log.warning("payload request field cannot be empty")
        return JSONResponse(
            status_code=400,
            content=Status(
                status="Failure",
                message="payload request field cannot be empty",
                reason="BadRequest",
                code=400,
                metadata=ListMeta(),
            ).to_dict(),
        )

    req = payload.request
    log.info("Handling challenge", extra={"uid": req.uid, "action": req.action, "dnsName": req.dns_name})
    try:
        if req.action in ("Present", "CleanUp") and req.type != "dns-01":
            log.warning("unknown challenge type", extra={"uid": req.uid, "action": req.action})
            return JSONResponse(
                status_code=400,
                content=Status(
                    status="Failure",
                    message="unknown challenge type",
                    reason="BadRequest",
                    code=400,
                    metadata=ListMeta(),
                ).to_dict(),
            )
        if req.action == "Present":
            await solver.present(req)
        elif req.action == "CleanUp":
            await solver.cleanup(req)
        else:
            log.warning("unknown action", extra={"uid": req.uid, "action": req.action})
            return JSONResponse(
                status_code=400,
                content=Status(
                    status="Failure",
                    message="unknown action",
                    reason="BadRequest",
                    code=400,
                    metadata=ListMeta(),
                ).to_dict(),
            )
    except Exception as e:
        log.exception("solver failed", extra={"uid": req.uid, "action": req.action})
        response_model = ChallengePayload(
            api_version=f"{group}/v1alpha1",
            kind="ChallengePayload",
            response=ChallengeResponse(
                uid=req.uid,
                success=False,
                status=Status(
                    status="Failed",
                    message=str(e),
                    metadata=ListMeta(),
                ).to_dict(),
            ),
        )
        return JSONResponse(
            status_code=201,
            content=response_model.model_dump(by_alias=True, exclude_none=True),
        )

    log.info("Challenge handled", extra={"uid": req.uid, "action": req.action})
    response_model = ChallengePayload(
        api_version=f"{group}/v1alpha1",
        kind="ChallengePayload",
        response=ChallengeResponse(uid=req.uid, success=True),
    )
    return JSONResponse(
        status_code=201,
        content=response_model.model_dump(by_alias=True, exclude_none=True),
    )
