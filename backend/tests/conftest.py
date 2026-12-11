
import os
import pytest

# Must be set before importing the application/database modules.
os.environ["DATABASE_URL"] = "sqlite:///./anvaya_test.db"
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-pytest-only-32chars")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import Dataset, AnalysisResult, Report, User

TEST_ENGINE = create_engine(
    "sqlite:///./anvaya_test.db",
    connect_args={"check_same_thread": False}
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=TEST_ENGINE
)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    # Isolated test database: reset before every test.
    Base.metadata.drop_all(bind=TEST_ENGINE)
    Base.metadata.create_all(bind=TEST_ENGINE)

    # Keep test uploads outside the real uploads folder.
    test_upload_dir = tmp_path / "test_uploads"
    test_upload_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(
        "app.main.UPLOAD_DIR",
        test_upload_dir
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=TEST_ENGINE)


def register_and_login(
    client,
    email="tester@example.com",
    name="Test User",
    password="password123"
):
    response = client.post(
        "/api/auth/signup",
        json={
            "name": name,
            "email": email,
            "password": password
        }
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def auth_headers(client):
    return register_and_login(client)


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, "rep_" + rep.when, rep)


@pytest.fixture(scope="session")
def playwright_browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(headless=True)
        yield instance
        instance.close()
