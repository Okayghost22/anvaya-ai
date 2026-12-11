import pandas as pd


def upload_dataset(client, auth_headers):
    csv_data = (
        "Date,Customer_ID,Revenue,Profit,Units_Sold\n"
        "2025-01-01,C1,1000,200,2\n"
        "2025-01-02,C2,1200,300,3\n"
    )

    response = client.post(
        "/api/upload",
        headers=auth_headers,
        files={"file": ("test.csv", csv_data, "text/csv")}
    )

    assert response.status_code == 200, response.text
    return response.json()["dataset_id"]


def test_dataset_forecast_and_cache(client, auth_headers, monkeypatch):
    import app.routes.analytics as analytics

    dataset_id = upload_dataset(client, auth_headers)
    calls = {"count": 0}

    monkeypatch.setattr(
        analytics,
        "load_dataset",
        lambda db, dataset_id: pd.DataFrame()
    )

    def fake_forecast(df, days):
        calls["count"] += 1
        return {
            "available": True,
            "forecast_days": days,
            "forecast": [{"date": "2026-01-01", "revenue": 1500}]
        }

    monkeypatch.setattr(analytics, "forecast_dataset", fake_forecast)

    url = f"/api/analytics/datasets/{dataset_id}/forecast"

    first = client.get(url, headers=auth_headers)
    second = client.get(url, headers=auth_headers)
    refreshed = client.get(url + "?refresh=true", headers=auth_headers)

    assert first.status_code == 200
    assert first.json()["cached"] is False
    assert second.json()["cached"] is True
    assert refreshed.json()["cached"] is False
    assert calls["count"] == 2


def test_dataset_forecast_respects_days_parameter(client, auth_headers, monkeypatch):
    import app.routes.analytics as analytics

    dataset_id = upload_dataset(client, auth_headers)

    monkeypatch.setattr(
        analytics, "load_dataset",
        lambda db, dataset_id: pd.DataFrame()
    )
    monkeypatch.setattr(
        analytics, "forecast_dataset",
        lambda df, days: {
            "available": True,
            "forecast_days": days,
            "forecast": []
        }
    )

    response = client.get(
        f"/api/analytics/datasets/{dataset_id}/forecast?days=14",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json()["forecast_days"] == 14


def test_dataset_forecast_rejects_invalid_days(client, auth_headers):
    dataset_id = upload_dataset(client, auth_headers)

    response = client.get(
        f"/api/analytics/datasets/{dataset_id}/forecast?days=50",
        headers=auth_headers
    )

    assert response.status_code == 422


def test_dataset_segments_endpoint(client, auth_headers, monkeypatch):
    import app.routes.analytics as analytics

    dataset_id = upload_dataset(client, auth_headers)

    monkeypatch.setattr(
        analytics, "load_dataset",
        lambda db, dataset_id: pd.DataFrame()
    )
    monkeypatch.setattr(
        analytics, "segment_dataset",
        lambda df: {
            "available": True,
            "total_customers": 20,
            "number_of_segments": 2,
            "segments": []
        }
    )

    response = client.get(
        f"/api/analytics/datasets/{dataset_id}/segments",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json()["total_customers"] == 20
    assert response.json()["cached"] is False


def test_dataset_anomalies_endpoint(client, auth_headers, monkeypatch):
    import app.routes.analytics as analytics

    dataset_id = upload_dataset(client, auth_headers)

    monkeypatch.setattr(
        analytics, "load_dataset",
        lambda db, dataset_id: pd.DataFrame()
    )
    monkeypatch.setattr(
        analytics, "detect_dataset_anomalies",
        lambda df, limit: {
            "available": True,
            "total_transactions": 100,
            "anomalies_detected": 5,
            "normal_transactions": 95,
            "anomalies": []
        }
    )

    response = client.get(
        f"/api/analytics/datasets/{dataset_id}/anomalies?limit=10",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json()["anomalies_detected"] == 5


def test_dataset_history_returns_saved_analyses(client, auth_headers, monkeypatch):
    import app.routes.analytics as analytics

    dataset_id = upload_dataset(client, auth_headers)

    monkeypatch.setattr(
        analytics, "load_dataset",
        lambda db, dataset_id: pd.DataFrame()
    )
    monkeypatch.setattr(
        analytics, "forecast_dataset",
        lambda df, days: {
            "available": True,
            "forecast_days": days,
            "forecast": []
        }
    )

    client.get(
        f"/api/analytics/datasets/{dataset_id}/forecast",
        headers=auth_headers
    )

    response = client.get(
        f"/api/analytics/datasets/{dataset_id}/history",
        headers=auth_headers
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_saved_analyses"] >= 1
    assert any(
        item["analysis_type"] == "forecast_7_days"
        for item in body["history"]
    )


def test_dataset_history_returns_404_for_missing_dataset(client, auth_headers):
    response = client.get(
        "/api/analytics/datasets/99999/history",
        headers=auth_headers
    )

    assert response.status_code == 404


def test_dynamic_analytics_returns_404_for_missing_dataset(client, auth_headers):
    response = client.get(
        "/api/analytics/datasets/99999/forecast",
        headers=auth_headers
    )

    assert response.status_code == 404


def test_dataset_analytics_handles_missing_columns_and_insufficient_data(
    client, auth_headers
):
    csv_data = "Alpha,Beta\n1,2\n3,4\n"
    upload = client.post(
        "/api/upload",
        headers=auth_headers,
        files={"file": ("small.csv", csv_data.encode(), "text/csv")},
    )
    assert upload.status_code == 200
    dataset_id = upload.json()["dataset_id"]

    forecast_res = client.get(
        f"/api/analytics/datasets/{dataset_id}/forecast",
        headers=auth_headers,
    )
    assert forecast_res.status_code == 200
    assert forecast_res.json()["available"] is False

    seg_res = client.get(
        f"/api/analytics/datasets/{dataset_id}/segments",
        headers=auth_headers,
    )
    assert seg_res.status_code == 200
    assert seg_res.json()["available"] is False

    anom_res = client.get(
        f"/api/analytics/datasets/{dataset_id}/anomalies",
        headers=auth_headers,
    )
    assert anom_res.status_code == 200
    assert anom_res.json()["available"] is False


def test_static_demo_analytics_endpoints_work(client):
    forecast = client.get("/api/analytics/forecast?days=7")
    assert forecast.status_code == 200
    assert len(forecast.json()["forecast"]) == 7

    segments = client.get("/api/analytics/segments")
    assert segments.status_code == 200
    assert segments.json()["total_customers"] > 0

    anomalies = client.get("/api/analytics/anomalies?limit=5")
    assert anomalies.status_code == 200
    assert len(anomalies.json()["anomalies"]) <= 5