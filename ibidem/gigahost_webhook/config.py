from enum import Enum

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Mode(str, Enum):
    DEBUG = "Debug"
    RELEASE = "Release"


class Settings(BaseSettings):
    mode: Mode = Mode.DEBUG
    bind_address: str = "127.0.0.1"
    port: int = 3000
    group_name: str
    gigahost_api_key: SecretStr
    tls_cert_file: str | None = None
    tls_private_key_file: str | None = None

    model_config = SettingsConfigDict(env_nested_delimiter="__")

    @property
    def debug(self):
        return self.mode == Mode.DEBUG


settings = Settings()
