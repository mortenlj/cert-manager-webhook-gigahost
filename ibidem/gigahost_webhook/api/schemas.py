from pydantic import BaseModel, ConfigDict, Field


class ChallengeRequest(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    uid: str = ""
    action: str = ""
    type: str = ""
    dns_name: str = Field(default="", alias="dnsName")
    key: str = ""
    resource_namespace: str = Field(default="", alias="resourceNamespace")
    resolved_fqdn: str | None = Field(default=None, alias="resolvedFQDN")
    resolved_zone: str | None = Field(default=None, alias="resolvedZone")
    allow_ambient_credentials: bool = Field(default=False, alias="allowAmbientCredentials")
    config: dict | None = None


class ChallengeResponse(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    uid: str
    success: bool
    status: dict | None = None


class ChallengePayload(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    api_version: str | None = Field(default=None, alias="apiVersion")
    kind: str | None = None
    request: ChallengeRequest | None = None
    response: ChallengeResponse | None = None
