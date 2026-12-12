from app.models import AnalysisResult, Dataset, User
from tests.conftest import TestingSessionLocal, register_and_login


def _seed_dataset_and_user(client, email="reports_tester@example.com", filename="sales_report.csv"):
    headers = register_and_login(client, email=email, name="Reports Tester")
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        dataset = Dataset(
            user_id=user.id,
            filename=filename,
            file_path="uploads/fake_sales_report.csv",
            row_count=200,
            column_count=8,
            status="cleaned",
        )
        db.add(dataset)
        db.commit()
        db.refresh(dataset)
        return headers, dataset.id
    finally:
        db.close()


def _add_analysis(dataset_id: int, analysis_type: str, results: dict):
    db = TestingSessionLocal()
    try:
        record = AnalysisResult(
            dataset_id=dataset_id,
            analysis_type=analysis_type,
            results=results,
        )
        db.add(record)
        db.commit()
    finally:
        db.close()


def test_report_formats_forecast_segmentation_anomalies_and_ai_as_tables(client):
    headers, dataset_id = _seed_dataset_and_user(client)

    forecast_points = [
        {"date": f"2026-01-0{i + 1}", "predicted_revenue": 1000.0 + i * 250.0}
        for i in range(7)
    ]
    # Sum = 1000 + 1250 + 1500 + 1750 + 2000 + 2250 + 2500 = 12250.00
    _add_analysis(
        dataset_id,
        "forecast_7d",
        {
            "available": True,
            "model": "gradient_boosting",
            "forecast_days": 7,
            "history_days": 90,
            "forecast": forecast_points,
            "total_projected_revenue": 12250.0,
        },
    )

    customers = [
        {"Customer_ID": f"CUST_{i:04d}", "Segment": i % 3}
        for i in range(1, 151)
    ]
    _add_analysis(
        dataset_id,
        "segmentation",
        {
            "available": True,
            "total_customers": 150,
            "number_of_segments": 3,
            "silhouette_score": 0.42,
            "segments": [
                {
                    "segment": 0,
                    "customer_count": 50,
                    "average_revenue": 125000.5,
                    "average_orders": 6.2,
                    "average_profit": 25000.25,
                },
                {
                    "segment": 1,
                    "customer_count": 50,
                    "average_revenue": 42000.0,
                    "average_orders": 3.1,
                    "average_profit": None,
                },
                {
                    "segment": 2,
                    "customer_count": 50,
                    "average_revenue": 12000.0,
                    "average_orders": 1.4,
                    "average_profit": 1800.0,
                },
            ],
            "customers": customers,
        },
    )

    _add_analysis(
        dataset_id,
        "anomaly_detection_0.05",
        {
            "available": True,
            "total_transactions": 200,
            "anomalies_detected": 2,
            "normal_transactions": 198,
            "anomalies": [
                {
                    "Transaction_ID": "TX_9001",
                    "Date": "2026-01-03",
                    "Customer_ID": "CUST_0001_VERY_LONG_ENTERPRISE_ACCOUNT_ID",
                    "Product": "Enterprise | Pro\nBundle",
                    "Category": "Electronics",
                    "Region": "West",
                    "Revenue": 245000.75,
                    "Anomaly": 1,
                    "Anomaly_Score": 0.91234,
                    "internal_z_vector": [9.2, 4.1],
                },
                {
                    "Transaction_ID": "TX_9002",
                    "Date": None,
                    "Customer_ID": "CUST_0042",
                    "Product": "Starter Kit",
                    "Category": "",
                    "Revenue": 98000.0,
                    "Anomaly": 1,
                    "Anomaly_Score": 0.785,
                },
            ],
        },
    )

    _add_analysis(
        dataset_id,
        "ai_insights",
        {
            "insights": (
                "# Executive Summary\n\n"
                "Revenue momentum remains concentrated in high-value accounts.\n\n"
                "# Key Business Findings\n\n"
                "| Finding | Supporting Metric | Business Meaning |\n"
                "| --- | --- | --- |\n"
                "| Top segment dominance | ₹1,25,000.50 avg revenue | Retention priority |\n\n"
                "# Risk Assessment\n\n"
                "- **High Priority:** Audit TX_9001 spike.\n\n"
                "# Recommended Actions\n\n"
                "1. Review Segment 0 renewal cadence.\n"
            )
        },
    )

    res = client.post(f"/api/reports/datasets/{dataset_id}", headers=headers)
    assert res.status_code == 200, res.text
    payload = res.json()
    content = payload["content"]

    assert "```json" not in content
    assert "... (truncated)" not in content
    assert "internal_z_vector" not in content

    # Forecast section checks
    assert "| Forecast Date | Predicted Revenue |" in content
    assert "| 2026-01-01 | ₹1,000.00 |" in content
    assert "| 2026-01-07 | ₹2,500.00 |" in content
    assert "**Total Predicted Revenue:** ₹12,250.00" in content

    # Segmentation checks (summary + all 150 customers, None profit handled gracefully)
    assert "### Segment Summary" in content
    assert "| Segment | Customer Count | Average Revenue | Average Profit |" in content
    assert "| Segment 0 | 50 | ₹1,25,000.50 | ₹25,000.25 |" in content
    assert "| Segment 1 | 50 | ₹42,000.00 | — |" in content
    assert "### Customer Allocation Details" in content
    assert "| Customer ID | Assigned Segment |" in content
    assert "| CUST_0001 | Segment 1 |" in content
    assert "| CUST_0150 | Segment 0 |" in content

    # Anomaly checks (summary + table + escaped pipe/newline + missing optional fields)
    assert "### Anomaly Summary" in content
    assert "| Total Transactions | 200 |" in content
    assert "| Normal Transactions | 198 |" in content
    assert "| Detected Anomalies | 2 |" in content
    assert "| Anomaly Rate | 1.00% |" in content
    assert "### Detected Transaction Details" in content
    assert "| Transaction ID | Date | Customer ID | Product | Category | Region | Revenue | Anomaly Score |" in content
    assert "| TX_9001 | 2026-01-03 | CUST_0001_VERY_LONG_ENTERPRISE_ACCOUNT_ID | Enterprise \\| Pro Bundle | Electronics | West | ₹2,45,000.75 | 0.9123 |" in content
    assert "| TX_9002 | — | CUST_0042 | Starter Kit | — | — | ₹98,000.00 | 0.7850 |" in content

    # AI insights heading normalization & preserved table
    assert "### Executive Summary" in content
    assert "| Finding | Supporting Metric | Business Meaning |" in content
    assert "- **High Priority:** Audit TX_9001 spike." in content

    # Downloaded report must match preview content cleanly with all 150 rows intact
    download_res = client.get(f"/api/reports/{payload['report_id']}/download", headers=headers)
    assert download_res.status_code == 200
    assert "text/markdown" in download_res.headers["content-type"]
    downloaded_text = download_res.content.decode("utf-8")
    assert downloaded_text == content
    assert "| CUST_0150 | Segment 0 |" in downloaded_text


def test_report_handles_zero_anomalies_unavailable_sections_and_empty_ai(client):
    headers, dataset_id = _seed_dataset_and_user(
        client,
        email="edge_reports@example.com",
        filename="edge_cases.csv",
    )

    _add_analysis(
        dataset_id,
        "forecast_7d",
        {
            "available": False,
            "reason": "Insufficient daily history",
        },
    )
    _add_analysis(
        dataset_id,
        "anomaly_detection_0.05",
        {
            "available": True,
            "total_transactions": 120,
            "anomalies_detected": 0,
            "normal_transactions": 120,
            "anomalies": [],
        },
    )
    _add_analysis(
        dataset_id,
        "ai_insights",
        {"insights": "   "},
    )

    res = client.post(f"/api/reports/datasets/{dataset_id}", headers=headers)
    assert res.status_code == 200, res.text
    content = res.json()["content"]

    assert "Not available for this dataset. (Insufficient daily history)" in content
    assert "## Customer Segmentation\n\nNot available for this dataset." in content
    assert "## AI Business Insights\n\nNot available for this dataset." in content

    # Zero anomaly summary without an empty details table
    assert "| Total Transactions | 120 |" in content
    assert "| Normal Transactions | 120 |" in content
    assert "| Detected Anomalies | 0 |" in content
    assert "| Anomaly Rate | 0.00% |" in content
    assert "No anomalous transactions were detected for this dataset." in content
    assert "| Transaction ID |" not in content
