import sys
import warnings
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated",
    category=UserWarning,
)

import main
import models
import s3
from database import Base, get_db

TEST_ADMIN_API_KEY = "test-admin-key"

test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)


def _init_test_db() -> None:
    models.Base.metadata.create_all(bind=test_engine)


main.init_db = _init_test_db


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def test_settings(monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", TEST_ADMIN_API_KEY)
    monkeypatch.setenv("S3_BUCKET_NAME", "")
    monkeypatch.setattr(main, "ADMIN_API_KEY", TEST_ADMIN_API_KEY)
    monkeypatch.setattr(s3, "S3_BUCKET_NAME", "")
    monkeypatch.setattr(s3, "bucket_configured", lambda: False)
    monkeypatch.setattr(main, "bucket_configured", lambda: False)

    def reject_aws(*args, **kwargs):
        raise AssertionError("Testes não devem chamar a AWS")

    monkeypatch.setattr(s3, "_s3_client", reject_aws)
    monkeypatch.setattr(s3, "store_image", reject_aws)
    monkeypatch.setattr(main, "store_image", reject_aws)


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield


@pytest.fixture
def admin_headers():
    return {"X-API-Key": TEST_ADMIN_API_KEY}


@pytest.fixture
def client():
    main.app.dependency_overrides[get_db] = override_get_db
    with TestClient(main.app) as test_client:
        yield test_client
    main.app.dependency_overrides.clear()
