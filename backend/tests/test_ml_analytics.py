
import pandas as pd

from app.services.dataset_analytics import (
    forecast_dataset,
    segment_dataset,
    detect_dataset_anomalies,
)


def test_forecast_rejects_missing_date_column():
    df = pd.DataFrame({
        "Revenue": [100, 200, 300]
    })

    result = forecast_dataset(df, days=7)

    assert result["available"] is False
    assert "date and revenue" in result["reason"]


def test_forecast_rejects_insufficient_history():
    df = pd.DataFrame({
        "Date": pd.date_range("2025-01-01", periods=10),
        "Revenue": range(100, 110)
    })

    result = forecast_dataset(df, days=7)

    assert result["available"] is False
    assert "30 days" in result["reason"]


def test_forecast_generates_predictions():
    dates = pd.date_range("2025-01-01", periods=90)

    df = pd.DataFrame({
        "Date": dates,
        "Revenue": [1000 + i * 10 for i in range(90)]
    })

    result = forecast_dataset(df, days=7)

    assert result["available"] is True
    assert len(result["forecast"]) == 7
    assert result["forecast_days"] == 7
    assert result["total_projected_revenue"] > 0


def test_customer_segmentation():
    rows = []

    for customer in range(1, 21):
        for order in range(3):
            rows.append({
                "Customer_ID": f"C{customer}",
                "Revenue": customer * 100 + order * 10,
                "Profit": customer * 20,
                "Units_Sold": customer + order
            })

    result = segment_dataset(pd.DataFrame(rows))

    assert result["available"] is True
    assert result["total_customers"] == 20
    assert len(result["segments"]) >= 2
    assert len(result["customers"]) == 20


def test_segmentation_rejects_missing_customer_column():
    df = pd.DataFrame({
        "Revenue": [100, 200, 300]
    })

    result = segment_dataset(df)

    assert result["available"] is False


def test_anomaly_detection():
    df = pd.DataFrame({
        "Revenue": [100 + i for i in range(99)] + [100000],
        "Units_Sold": [2 + i % 5 for i in range(99)] + [500],
        "Cost": [50 + i for i in range(99)] + [90000]
    })

    result = detect_dataset_anomalies(df, limit=10)

    assert result["available"] is True
    assert result["anomalies_detected"] >= 1
    assert result["normal_transactions"] + result["anomalies_detected"] == 100
    assert len(result["anomalies"]) <= 10


def test_anomaly_detection_rejects_small_dataset():
    df = pd.DataFrame({
        "Revenue": [100, 200, 300],
        "Cost": [50, 100, 150]
    })

    result = detect_dataset_anomalies(df)

    assert result["available"] is False
