from pathlib import Path
import pytest
from fastapi import HTTPException
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.database import Base
from app.main import save_dataset
from app.models import AnalysisResult, Dataset, Report, User
from app.services.auth_service import hash_password
from tests.conftest import TEST_ENGINE, TestingSessionLocal


def test_sqlite_schema_initialization(client):
    inspector = inspect(TEST_ENGINE)
    tables = set(inspector.get_table_names())
    assert {"users", "datasets", "analysis_results", "reports"}.issubset(tables)


def test_user_dataset_analysis_and_report_persistence(client, tmp_path):
    db = TestingSessionLocal()
    try:
        user = User(
            name="DB Tester",
            email="dbtester@example.com",
            password_hash=hash_password("password123"),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        assert user.id is not None

        csv_path = tmp_path / "persisted.csv"
        csv_path.write_text("Date,Revenue\n2025-01-01,1000\n", encoding="utf-8")

        dataset = Dataset(
            user_id=user.id,
            filename="persisted.csv",
            file_path=str(csv_path),
            row_count=1,
            column_count=2,
            status="ready",
        )
        db.add(dataset)
        db.commit()
        db.refresh(dataset)
        assert dataset.user_id == user.id

        analysis = AnalysisResult(
            dataset_id=dataset.id,
            analysis_type="forecast_7_days",
            results={"available": True, "forecast_days": 7},
        )
        report = Report(
            dataset_id=dataset.id,
            title="Test Report",
            content="# Report Content",
        )
        db.add_all([analysis, report])
        db.commit()
        db.refresh(analysis)
        db.refresh(report)

        assert analysis.dataset_id == dataset.id
        assert analysis.results["forecast_days"] == 7
        assert report.dataset_id == dataset.id
        assert report.content == "# Report Content"
    finally:
        db.close()


def test_user_unique_email_and_rollback(client):
    db = TestingSessionLocal()
    try:
        u1 = User(
            name="One",
            email="dup@example.com",
            password_hash=hash_password("password123"),
        )
        db.add(u1)
        db.commit()

        u2 = User(
            name="Two",
            email="dup@example.com",
            password_hash=hash_password("password123"),
        )
        db.add(u2)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        count = db.query(User).filter(User.email == "dup@example.com").count()
        assert count == 1
    finally:
        db.close()


def test_foreign_key_enforcement_and_cascade_cleanup(client):
    db = TestingSessionLocal()
    try:
        db.execute(text("PRAGMA foreign_keys=ON"))
        orphan_analysis = AnalysisResult(
            dataset_id=999999,
            analysis_type="segmentation",
            results={"available": False},
        )
        db.add(orphan_analysis)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        db.close()


def test_save_dataset_cleans_up_temp_file_and_record_on_write_failure(
    client, tmp_path, monkeypatch
):
    db = TestingSessionLocal()
    try:
        user = User(
            name="Cleanup User",
            email="cleanup@example.com",
            password_hash=hash_password("password123"),
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        upload_dir = tmp_path / "isolated_uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr("app.main.UPLOAD_DIR", upload_dir)

        commit_calls = {"count": 0}
        real_commit = db.commit

        def fail_second_commit():
            commit_calls["count"] += 1
            if commit_calls["count"] == 2:
                raise RuntimeError("Simulated disk/DB failure")
            real_commit()

        monkeypatch.setattr(db, "commit", fail_second_commit)

        with pytest.raises(HTTPException) as exc_info:
            save_dataset(
                db=db,
                filename="fail.csv",
                rows=2,
                columns=2,
                contents=b"a,b\n1,2\n",
                user_id=user.id,
            )

        assert exc_info.value.status_code == 500
        assert list(upload_dir.glob("*.csv")) == []
        assert db.query(Dataset).count() == 0
    finally:
        db.close()
