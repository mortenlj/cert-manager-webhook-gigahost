import logging
import logging.config
import signal
import sys

import uvicorn
from fastapi import FastAPI, Request, exception_handlers
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from ibidem.gigahost_webhook import api
from ibidem.gigahost_webhook.config import settings
from ibidem.gigahost_webhook.logger import get_log_config

TITLE = "Gigahost Webhook"

log = logging.getLogger(__name__)


class ExitOnSignal(Exception):
    pass


app = FastAPI(title=TITLE, openapi_url=None, docs_url=None, redoc_url=None)
app.include_router(api.router)


@app.exception_handler(HTTPException)
async def http_exception_logging_handler(request: Request, exc: HTTPException):
    log.warning(
        "Request rejected",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status": exc.status_code,
            "detail": exc.detail,
        },
    )
    return await exception_handlers.http_exception_handler(request, exc)


@app.exception_handler(RequestValidationError)
async def request_validation_logging_handler(request: Request, exc: RequestValidationError):
    errors = [{"loc": error["loc"], "msg": error["msg"]} for error in exc.errors()]
    log.warning(
        "Request failed validation",
        extra={"method": request.method, "path": request.url.path, "errors": errors},
    )
    return await exception_handlers.request_validation_exception_handler(request, exc)


def main():
    log_level = logging.DEBUG if settings.debug else logging.INFO
    log_format = "plain" if settings.debug else "json"
    logging.config.dictConfig(get_log_config(log_format, log_level))
    exit_code = 0
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, signal_handler)
    try:
        log.info("Starting %s with configuration %s", TITLE, settings)
        uvicorn_kwargs = {
            "app": "ibidem.gigahost_webhook.main:app",
            "host": settings.bind_address,
            "port": settings.port,
            "proxy_headers": True,
            "log_config": get_log_config(log_format, log_level),
            "log_level": log_level,
            "reload": settings.debug,
            "access_log": settings.debug,
        }
        if settings.tls_cert_file and settings.tls_private_key_file:
            uvicorn_kwargs["ssl_certfile"] = settings.tls_cert_file
            uvicorn_kwargs["ssl_keyfile"] = settings.tls_private_key_file
        uvicorn.run(**uvicorn_kwargs)
    except ExitOnSignal:
        pass
    except Exception:
        log.exception("Unwanted exception")
        exit_code = 113
    log.info("Shutting down")
    return exit_code


def signal_handler(signum, frame):
    raise ExitOnSignal()


if __name__ == "__main__":
    sys.exit(main())
