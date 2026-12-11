from datetime import datetime, timedelta, timezone
from pathlib import Path
import time
import jwt

from app.main import sanitize_filename
from app.services.auth_service import JWT_ALGORITHM, JWT_SECRET_KEY
from app.services.prediction_service import detect_anomalies, segment_customers


def test_path_traversal_filename_sanitized_and_isolated(
    client, auth_headers, tmp_path, monkeypatch
):
    isolated_dir = tmp_path / "safe_uploads"
    isolated_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("app.main.UPLOAD_DIR", isolated_dir)

    csv_data = "Region,Revenue\nNorth,1500\n"
    res = client.post(
        "/api/upload",
        headers=auth_headers,
        files={"file": ("../../etc/passwd.csv", csv_data.encode(), "text/csv")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["filename"] == "passwd.csv"

    stored_files = list(isolated_dir.glob("*.csv"))
    assert len(stored_files) == 1
    assert stored_files[0].name == f"dataset_{body['dataset_id']}.csv"

    # Deleting dataset also removes its CSV file from disk
    del_res = client.delete(
        f"/api/datasets/{body['dataset_id']}", headers=auth_headers
    )
    assert del_res.status_code == 200
    assert list(isolated_dir.glob("*.csv")) == []


def test_windows_traversal_and_invalid_filenames_rejected():
    assert sanitize_filename("..\\..\\evil\\sales.csv") == "sales.csv"
    assert sanitize_filename("folder/nested/report\x00.csv") == "report.csv"


def test_null_byte_and_malformed_csv_hide_internal_errors(client, auth_headers):
    res_null = client.post(
        "/api/upload",
        headers=auth_headers,
        files={"file": ("bad.csv", b"A,B\n1,\x002\n", "text/csv")},
    )
    assert res_null.status_code == 400
    assert "null bytes" in res_null.json()["detail"].lower()
    assert "traceback" not in res_null.text.lower()

    res_bad = client.post(
        "/api/upload",
        headers=auth_headers,
        files={"file": ("bad2.csv", b"\x80\x81\x82", "text/csv")},
    )
    assert res_bad.status_code == 400
    assert "traceback" not in res_bad.text.lower()
    assert "d:\\" not in res_bad.text.lower()


def test_security_headers_and_cors_configuration(client):
    res = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert (
        res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    )

    blocked = client.get(
        "/api/health", headers={"Origin": "https://evil.example.com"}
    )
    assert blocked.status_code == 200
    assert "access-control-allow-origin" not in blocked.headers


def test_jwt_requires_exp_and_sub_and_rejects_blank_name(client):
    token_without_exp = jwt.encode(
        {"sub": "1"},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token_without_exp}"},
    )
    assert res.status_code == 401

    token_without_sub = jwt.encode(
        {"exp": datetime.now(timezone.utc) + timedelta(minutes=15)},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    res2 = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token_without_sub}"},
    )
    assert res2.status_code == 401

    blank_signup = client.post(
        "/api/auth/signup",
        json={
            "name": "   ",
            "email": "blank@example.com",
            "password": "password123",
        },
    )
    assert blank_signup.status_code == 422


def test_warm_cached_static_inference_performance():
    # Cold call loads CSV & models into cache
    detect_anomalies(10)
    segment_customers()

    t0 = time.perf_counter()
    anomalies = detect_anomalies(10)
    segments = segment_customers()
    elapsed = time.perf_counter() - t0

    assert anomalies["anomalies_detected"] >= 1
    assert segments["total_customers"] > 0
    assert elapsed < 0.25


def test_readiness_health_and_request_id(client):
    res = client.get("/api/health/ready")
    assert res.status_code == 200
    assert res.json() == {
        "status": "ready",
        "application": "ANVAYA",
        "database": "connected",
    }
    assert res.headers.get("x-request-id")


def test_readiness_returns_503_when_db_unavailable(client):
    from app.database import get_db
    from app.main import app

    class BrokenDB:
        def execute(self, *_args, **_kwargs):
            raise RuntimeError("db down: postgres://secret:pass@host/db")

    original = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: BrokenDB()
    try:
        res = client.get("/api/health/ready")
        assert res.status_code == 503
        assert res.json()["status"] == "not_ready"
        assert res.json()["database"] == "unavailable"
        assert "postgres://" not in res.text
        assert "secret" not in res.text
    finally:
        if original is not None:
            app.dependency_overrides[get_db] = original
