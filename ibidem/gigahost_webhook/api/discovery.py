from fastapi import APIRouter

from ibidem.gigahost_webhook.config import settings

router = APIRouter()

group = settings.group_name


@router.get("/apis")
def apis():
    return {
        "kind": "APIGroupList",
        "apiVersion": "v1",
        "groups": [
            {
                "name": group,
                "versions": [{"groupVersion": f"{group}/v1alpha1", "version": "v1alpha1"}],
                "preferredVersion": {"groupVersion": f"{group}/v1alpha1", "version": "v1alpha1"},
            }
        ],
    }


@router.get(f"/apis/{group}")
def api_group():
    return {
        "kind": "APIGroup",
        "apiVersion": "v1",
        "name": group,
        "versions": [{"groupVersion": f"{group}/v1alpha1", "version": "v1alpha1"}],
        "preferredVersion": {"groupVersion": f"{group}/v1alpha1", "version": "v1alpha1"},
    }


@router.get(f"/apis/{group}/v1alpha1")
def api_resource_list():
    return {
        "kind": "APIResourceList",
        "apiVersion": "v1",
        "groupVersion": f"{group}/v1alpha1",
        "resources": [
            {
                "name": "gigahost",
                "singularName": "ChallengePayload",
                "namespaced": False,
                "kind": "ChallengePayload",
                "verbs": ["create"],
            }
        ],
    }


@router.get("/version")
def version():
    return {"major": "1", "minor": "1"}
