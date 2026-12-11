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


def create_saved_analytics(client, auth_headers, monkeypatch, dataset_id):
    import app.routes.analytics as analytics
    import pandas as pd

    monkeypatch.setattr(
        analytics, "load_dataset",
        lambda db, dataset_id: pd.DataFrame()
    )
    monkeypatch.setattr(
        analytics, "forecast_dataset",
        lambda df, days: {
            "available": True,
            "forecast_days": days,
            "forecast": [{"date": "2026-01-01", "revenue": 1500}]
        }
    )

    response = client.get(
        f"/api/analytics/datasets/{dataset_id}/forecast",
        headers=auth_headers
    )
    assert response.status_code == 200


def test_ai_insights_success_and_saved_history(client, auth_headers, monkeypatch):
    import app.routes.ai as ai

    dataset_id = upload_dataset(client, auth_headers)
    create_saved_analytics(client, auth_headers, monkeypatch, dataset_id)

    monkeypatch.setattr(
        ai,
        "generate_business_insights",
        lambda analytics: "Revenue is increasing. Consider expanding inventory."
    )

    response = client.post(
        f"/api/ai/datasets/{dataset_id}/insights",
        headers=auth_headers
    )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "success"
    assert body["analysis_type"] == "ai_insights"
    assert "Revenue is increasing" in body["insights"]

    history = client.get(
        f"/api/ai/datasets/{dataset_id}/history",
        headers=auth_headers
    )

    assert history.status_code == 200
    assert history.json()["total"] == 1
    assert "Revenue is increasing" in history.json()["history"][0]["insights"]


def test_ai_insights_rejects_missing_dataset(client, auth_headers):
    response = client.post(
        "/api/ai/datasets/99999/insights",
        headers=auth_headers
    )

    assert response.status_code == 404


def test_ai_insights_requires_analytics_first(client, auth_headers):
    dataset_id = upload_dataset(client, auth_headers)

    response = client.post(
        f"/api/ai/datasets/{dataset_id}/insights",
        headers=auth_headers
    )

    assert response.status_code == 400
    assert "Generate analytics" in response.json()["detail"]


def test_ai_insights_handles_runtime_error(client, auth_headers, monkeypatch):
    import app.routes.ai as ai

    dataset_id = upload_dataset(client, auth_headers)
    create_saved_analytics(client, auth_headers, monkeypatch, dataset_id)

    def failing_ai(analytics):
        raise RuntimeError("AI service unavailable")

    monkeypatch.setattr(ai, "generate_business_insights", failing_ai)

    response = client.post(
        f"/api/ai/datasets/{dataset_id}/insights",
        headers=auth_headers
    )

    assert response.status_code == 503
    assert "AI service unavailable" in response.json()["detail"]


def test_ai_insights_handles_rate_limit(client, auth_headers, monkeypatch):
    import app.routes.ai as ai

    dataset_id = upload_dataset(client, auth_headers)
    create_saved_analytics(client, auth_headers, monkeypatch, dataset_id)

    class RateLimitError(Exception):
        status_code = 429

    def failing_ai(analytics):
        raise RateLimitError()

    monkeypatch.setattr(ai, "generate_business_insights", failing_ai)

    response = client.post(
        f"/api/ai/datasets/{dataset_id}/insights",
        headers=auth_headers
    )

    assert response.status_code == 429
    assert "rate limit" in response.json()["detail"].lower()


def test_ai_insights_handles_unexpected_error(client, auth_headers, monkeypatch):
    import app.routes.ai as ai

    dataset_id = upload_dataset(client, auth_headers)
    create_saved_analytics(client, auth_headers, monkeypatch, dataset_id)

    def failing_ai(analytics):
        raise Exception("Unexpected internal error")

    monkeypatch.setattr(ai, "generate_business_insights", failing_ai)

    response = client.post(
        f"/api/ai/datasets/{dataset_id}/insights",
        headers=auth_headers
    )

    assert response.status_code == 502
    assert "could not generate insights" in response.json()["detail"]


def test_ai_history_returns_404_for_missing_dataset(client, auth_headers):
    response = client.get(
        "/api/ai/datasets/99999/history",
        headers=auth_headers
    )

    assert response.status_code == 404


def test_build_business_context_strips_identifiers_and_raw_records():
    from app.services.ai_service import build_business_context

    raw = {
        "forecast": {"total_projected_revenue": 50000},
        "customer_segmentation": {
            "total_customers": 20,
            "segments": [{"segment": 0, "customer_count": 12}],
            "customers": [{"Customer_ID": "C1", "Segment": 0}],
        },
        "anomaly_detection": {
            "anomalies_detected": 3,
            "anomalies": [{"Transaction_ID": "T1", "Revenue": 99999}],
        },
    }

    cleaned = build_business_context(raw)
    assert cleaned["forecast"]["total_projected_revenue"] == 50000
    assert cleaned["customer_segmentation"]["total_customers"] == 20
    assert "customers" not in cleaned["customer_segmentation"]
    assert "anomalies" not in cleaned["anomaly_detection"]