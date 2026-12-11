import pandas as pd
from tests.conftest import TestingSessionLocal, register_and_login
from app.models import Dataset


def _upload_for_user(client, headers, filename="owner.csv"):
    csv_data = (
        "Date,Customer_ID,Revenue,Profit,Units_Sold\n"
        "2025-01-01,C1,1000,200,2\n"
        "2025-01-02,C2,1200,300,3\n"
    )
    response = client.post(
        "/api/upload",
        headers=headers,
        files={"file": (filename, csv_data.encode(), "text/csv")},
    )
    assert response.status_code == 200, response.text
    return response.json()["dataset_id"]


def test_signup_login_me_and_validation(client):
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Alice Analyst",
            "email": "Alice@Example.com",
            "password": "password123",
        },
    )
    assert signup.status_code == 200
    body = signup.json()
    assert "access_token" in body
    assert body["user"]["email"] == "alice@example.com"
    assert "password_hash" not in body["user"]

    duplicate = client.post(
        "/api/auth/signup",
        json={
            "name": "Alice Two",
            "email": "alice@example.com",
            "password": "password123",
        },
    )
    assert duplicate.status_code == 409

    short_pw = client.post(
        "/api/auth/signup",
        json={
            "name": "Bob",
            "email": "bob@example.com",
            "password": "short",
        },
    )
    assert short_pw.status_code == 422

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert "password_hash" not in login.json()["user"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"
    assert "password_hash" not in me.json()

    invalid_me = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer not-a-valid-token"},
    )
    assert invalid_me.status_code == 401


def test_unauthenticated_protected_endpoints_return_401(client):
    csv_file = {"file": ("test.csv", b"Region,Revenue\nNorth,100\n", "text/csv")}

    assert client.post("/api/upload", files=csv_file).status_code == 401
    assert client.post("/api/clean", files=csv_file).status_code == 401
    assert client.get("/api/datasets").status_code == 401
    assert client.delete("/api/datasets/1").status_code == 401
    assert client.get("/api/analytics/datasets/1/forecast").status_code == 401
    assert client.get("/api/analytics/datasets/1/segments").status_code == 401
    assert client.get("/api/analytics/datasets/1/anomalies").status_code == 401
    assert client.get("/api/analytics/datasets/1/history").status_code == 401
    assert client.post("/api/ai/datasets/1/insights").status_code == 401
    assert client.get("/api/ai/datasets/1/history").status_code == 401
    assert client.post("/api/reports/datasets/1").status_code == 401
    assert client.get("/api/reports/datasets/1").status_code == 401
    assert client.get("/api/reports/1").status_code == 401
    assert client.get("/api/reports/1/download").status_code == 401


def test_cross_user_ownership_and_report_download(client, monkeypatch):
    import app.routes.analytics as analytics

    alice_headers = register_and_login(
        client, email="alice@example.com", name="Alice"
    )
    bob_headers = register_and_login(
        client, email="bob@example.com", name="Bob"
    )

    dataset_id = _upload_for_user(client, alice_headers, "alice_sales.csv")

    monkeypatch.setattr(
        analytics, "load_dataset", lambda db, ds_id: pd.DataFrame()
    )
    monkeypatch.setattr(
        analytics,
        "forecast_dataset",
        lambda df, days: {
            "available": True,
            "forecast_days": days,
            "forecast": [{"date": "2026-01-01", "predicted_revenue": 1500}],
        },
    )

    forecast_res = client.get(
        f"/api/analytics/datasets/{dataset_id}/forecast",
        headers=alice_headers,
    )
    assert forecast_res.status_code == 200

    report_res = client.post(
        f"/api/reports/datasets/{dataset_id}",
        headers=alice_headers,
    )
    assert report_res.status_code == 200
    report_id = report_res.json()["report_id"]

    # Authenticated owner can list, view, and download report
    list_reports = client.get(
        f"/api/reports/datasets/{dataset_id}",
        headers=alice_headers,
    )
    assert list_reports.status_code == 200
    assert list_reports.json()["total"] == 1

    get_report = client.get(f"/api/reports/{report_id}", headers=alice_headers)
    assert get_report.status_code == 200
    assert "ANVAYA" in get_report.json()["content"]

    download_res = client.get(
        f"/api/reports/{report_id}/download",
        headers=alice_headers,
    )
    assert download_res.status_code == 200
    assert "attachment;" in download_res.headers.get("content-disposition", "")
    assert "ANVAYA" in download_res.text

    # Bob cannot see or access Alice's dataset or report
    bob_datasets = client.get("/api/datasets", headers=bob_headers)
    assert bob_datasets.status_code == 200
    assert bob_datasets.json() == []

    assert client.delete(
        f"/api/datasets/{dataset_id}", headers=bob_headers
    ).status_code == 404
    assert client.get(
        f"/api/analytics/datasets/{dataset_id}/forecast", headers=bob_headers
    ).status_code == 404
    assert client.get(
        f"/api/analytics/datasets/{dataset_id}/history", headers=bob_headers
    ).status_code == 404
    assert client.post(
        f"/api/ai/datasets/{dataset_id}/insights", headers=bob_headers
    ).status_code == 404
    assert client.get(
        f"/api/ai/datasets/{dataset_id}/history", headers=bob_headers
    ).status_code == 404
    assert client.post(
        f"/api/reports/datasets/{dataset_id}", headers=bob_headers
    ).status_code == 404
    assert client.get(
        f"/api/reports/datasets/{dataset_id}", headers=bob_headers
    ).status_code == 404
    assert client.get(
        f"/api/reports/{report_id}", headers=bob_headers
    ).status_code == 404
    assert client.get(
        f"/api/reports/{report_id}/download", headers=bob_headers
    ).status_code == 404


def test_legacy_null_user_dataset_not_assigned_or_accessible(client):
    db = TestingSessionLocal()
    try:
        legacy = Dataset(
            user_id=None,
            filename="legacy.csv",
            row_count=10,
            column_count=2,
            status="ready",
        )
        db.add(legacy)
        db.commit()
        db.refresh(legacy)
        legacy_id = legacy.id
    finally:
        db.close()

    headers = register_and_login(client, email="newuser@example.com", name="New")

    listed = client.get("/api/datasets", headers=headers)
    assert listed.status_code == 200
    assert listed.json() == []

    assert client.delete(
        f"/api/datasets/{legacy_id}", headers=headers
    ).status_code == 404


def test_expired_jwt_and_deleted_user_rejected_with_401(client):
    from datetime import datetime, timedelta, timezone
    import jwt
    from app.services.auth_service import JWT_ALGORITHM, JWT_SECRET_KEY

    expired_token = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
            "iat": datetime.now(timezone.utc) - timedelta(minutes=65),
        },
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    res_expired = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert res_expired.status_code == 401

    ghost_token = jwt.encode(
        {
            "sub": "999999",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
            "iat": datetime.now(timezone.utc),
        },
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    res_ghost = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {ghost_token}"},
    )
    assert res_ghost.status_code == 401


def test_cross_user_segments_anomalies_and_missing_reports(client):
    alice_headers = register_and_login(
        client, email="alice2@example.com", name="Alice Two"
    )
    bob_headers = register_and_login(
        client, email="bob2@example.com", name="Bob Two"
    )

    dataset_id = _upload_for_user(client, alice_headers, "alice2.csv")

    # No analytics yet -> report generation returns 400 for owner
    no_analytics_report = client.post(
        f"/api/reports/datasets/{dataset_id}",
        headers=alice_headers,
    )
    assert no_analytics_report.status_code == 400

    # Bob gets 404 on segments & anomalies
    assert client.get(
        f"/api/analytics/datasets/{dataset_id}/segments",
        headers=bob_headers,
    ).status_code == 404
    assert client.get(
        f"/api/analytics/datasets/{dataset_id}/anomalies",
        headers=bob_headers,
    ).status_code == 404

    # Nonexistent report returns 404 on get & download
    assert client.get("/api/reports/999999", headers=alice_headers).status_code == 404
    assert (
        client.get("/api/reports/999999/download", headers=alice_headers).status_code
        == 404
    )
