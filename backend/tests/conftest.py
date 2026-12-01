"""pytest 公共夹具。"""

import base64
import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault(
    "APP_MASTER_KEY", base64.b64encode(b"0123456789abcdef0123456789abcdef").decode()
)
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-please-change")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("LLM_MOCK", "true")
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "ChangeMe123!")
os.environ.setdefault("LOGIN_MAX_FAILURES", "5")
os.environ.setdefault("LOGIN_LOCK_MINUTES", "10")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")


@pytest.fixture(scope="session")
def client() -> TestClient:
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
