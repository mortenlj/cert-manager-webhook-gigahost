import logging

from ibidem.gigahost_webhook.api.schemas import ChallengeRequest

log = logging.getLogger(__name__)

SOLVER_NAME = "gigahost"


def present(request: ChallengeRequest):
    log.info("Presenting challenge", extra={"uid": request.uid, "action": request.action, "dnsName": request.dns_name})


def cleanup(request: ChallengeRequest):
    log.info("Cleaning up challenge", extra={"uid": request.uid, "action": request.action, "dnsName": request.dns_name})
