
import os

# Must be set before importing the application/database modules.
os.environ["DATABASE_URL"] = "sqlite:///./anvaya_test.db"

import pytest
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
