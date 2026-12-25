import logging
import signal
import sys

import uvicorn
from fastapi import FastAPI

from ibidem.gigahost_webhook import api
from ibidem.gigahost_webhook.config import settings
from ibidem.gigahost_webhook.logger import get_log_config

TITLE = "Gigahost Webhook"


class ExitOnSignal(Exception):
    pass


app = FastAPI(title=TITLE, redoc_url=None)
app.include_router(api.router)


def main():
    log_level = logging.DEBUG if settings.debug else logging.INFO
    log_format = "plain" if settings.debug else "json"
    exit_code = 0
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, signal_handler)
    try:
        print(f"Starting {TITLE} with configuration {settings}")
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
    except Exception as e:  # noqa: BLE001
        print(f"unwanted exception: {e}")
        exit_code = 113
    return exit_code


def signal_handler(signum, frame):
    raise ExitOnSignal()


if __name__ == "__main__":
    sys.exit(main())
