import os
import tempfile
from pathlib import Path

os.environ["ENVIRONMENT"] = "test"
os.environ["AI_PROVIDER"] = "fake"
os.environ["SECRET_KEY"] = "test-secret-that-is-more-than-32-bytes-long"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tempfile.gettempdir()) / 'robocare_test.db'}"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["RATE_LIMIT_ENABLED"] = "false"

import pytest
from app.db.session import Base, engine
from app.main import app
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def user_headers(client: TestClient):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "user@example.com", "display_name": "测试用户", "password": "Password123!"},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
