import os

os.environ["GROUP_NAME"] = "acme-gigahost.ibidem.no"

import pytest
from fastapi.testclient import TestClient

from ibidem.gigahost_webhook.main import app


@pytest.fixture
def client():
    return TestClient(app)
