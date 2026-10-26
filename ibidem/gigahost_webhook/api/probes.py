from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

router = APIRouter()


@router.get("/healthz", response_class=PlainTextResponse)
def healthz():
    return "ok"


@router.get("/readyz", response_class=PlainTextResponse)
def readyz():
    return "ok"


@router.get("/livez", response_class=PlainTextResponse)
def livez():
    return "ok"
