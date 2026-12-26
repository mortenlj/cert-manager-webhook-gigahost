import logging

from fastapi import APIRouter
from lightkube.models.meta_v1 import (
    APIGroup,
    APIGroupList,
    APIResource,
    APIResourceList,
    GroupVersionForDiscovery,
)

from ibidem.gigahost_webhook.config import settings

router = APIRouter()

log = logging.getLogger(__name__)

group = settings.group_name


@router.get("/apis")
def apis():
    log.info("Serving API group list")
    gv = GroupVersionForDiscovery(groupVersion=f"{group}/v1alpha1", version="v1alpha1")
    group_entry = APIGroup(name=group, versions=[gv], preferredVersion=gv)
    group_entry.apiVersion = None
    group_entry.kind = None
    return APIGroupList(groups=[group_entry]).to_dict()


@router.get(f"/apis/{group}")
def api_group():
    log.info("Serving API group")
    gv = GroupVersionForDiscovery(groupVersion=f"{group}/v1alpha1", version="v1alpha1")
    return APIGroup(name=group, versions=[gv], preferredVersion=gv).to_dict()


@router.get(f"/apis/{group}/v1alpha1")
def api_resource_list():
    log.info("Serving API resource list")
    return APIResourceList(
        groupVersion=f"{group}/v1alpha1",
        resources=[
            APIResource(
                name="gigahost",
                singularName="ChallengePayload",
                namespaced=False,
                kind="ChallengePayload",
                verbs=["create"],
            )
        ],
    ).to_dict()


@router.get("/version")
def version():
    log.info("Serving version")
    return {"major": "1", "minor": "1"}
