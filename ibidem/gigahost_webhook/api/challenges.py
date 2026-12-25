import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ibidem.gigahost_webhook import solver
from ibidem.gigahost_webhook.api.schemas import ChallengePayload, ChallengeResponse
from ibidem.gigahost_webhook.config import settings

router = APIRouter()

log = logging.getLogger(__name__)

group = settings.group_name


@router.post(f"/apis/{group}/v1alpha1/gigahost")
async def challenge(payload: ChallengePayload):
    if payload.request is None:
        return JSONResponse(
            status_code=400,
            content={
                "kind": "Status",
                "apiVersion": "v1",
                "metadata": {},
                "status": "Failure",
                "message": "payload request field cannot be empty",
                "reason": "BadRequest",
                "code": 400,
            },
        )

    req = payload.request
    try:
        if req.action in ("Present", "CleanUp") and req.type != "dns-01":
            return JSONResponse(
                status_code=400,
                content={
                    "kind": "Status",
                    "apiVersion": "v1",
                    "metadata": {},
                    "status": "Failure",
                    "message": "unknown challenge type",
                    "reason": "BadRequest",
                    "code": 400,
                },
            )
        if req.action == "Present":
            await solver.present(req)
        elif req.action == "CleanUp":
            await solver.cleanup(req)
        else:
            return JSONResponse(
                status_code=400,
                content={
                    "kind": "Status",
                    "apiVersion": "v1",
                    "metadata": {},
                    "status": "Failure",
                    "message": "unknown action",
                    "reason": "BadRequest",
                    "code": 400,
                },
            )
    except Exception as e:
        log.exception("solver failed")
        response_model = ChallengePayload(
            api_version=f"{group}/v1alpha1",
            kind="ChallengePayload",
            response=ChallengeResponse(
                uid=req.uid,
                success=False,
                status={
                    "apiVersion": "v1",
                    "kind": "Status",
                    "metadata": {},
                    "status": "Failed",
                    "message": str(e),
                },
            ),
        )
        return JSONResponse(
            status_code=201,
            content=response_model.model_dump(by_alias=True, exclude_none=True),
        )

    response_model = ChallengePayload(
        api_version=f"{group}/v1alpha1",
        kind="ChallengePayload",
        response=ChallengeResponse(uid=req.uid, success=True),
    )
    return JSONResponse(
        status_code=201,
        content=response_model.model_dump(by_alias=True, exclude_none=True),
    )
