
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
FRONTEND_URL = "http://127.0.0.1:5173"

DATASET = {
    "id": 1,
    "filename": "sales.csv",
    "row_count": 100,
    "column_count": 5,
    "status": "ready",
}

UPLOAD_RESULT = {
    "filename": "sales.csv",
    "rows": 100,
    "columns_count": 5,
    "missing_values": 0,
    "duplicate_rows": 0,
    "revenue_by_region": [
        {"name": "North", "revenue": 5000},
        {"name": "South", "revenue": 7000},
    ],
    "revenue_by_category": [
        {"name": "Electronics", "revenue": 8000},
        {"name": "Furniture", "revenue": 4000},
    ],
    "column_names": [
        "Date", "Customer_ID", "Revenue", "Profit", "Units_Sold"
    ],
    "preview": [
        {
            "Date": "2025-01-01",
            "Customer_ID": "C1",
            "Revenue": 1000,
            "Profit": 200,
            "Units_Sold": 2,
        }
    ],
    "numeric_summary": {
        "Revenue": {
            "count": 100,
            "mean": 1500,
            "std": 200,
            "min": 100,
            "25%": 1200,
            "50%": 1500,
            "75%": 1800,
            "max": 2500,
        }
    },
}

FORECAST_RESULT = {
    "available": True,
    "forecast_days": 7,
    "forecast": [
        {"date": "2026-01-01", "predicted_revenue": 1500},
        {"date": "2026-01-02", "predicted_revenue": 1600},
    ],
    "cached": False,
}

SEGMENT_RESULT = {
    "available": True,
    "total_customers": 20,
    "number_of_segments": 2,
    "segments": [
        {
            "segment": 0,
            "customer_count": 12,
            "average_revenue": 5000,
            "average_profit": 1000,
        },
        {
            "segment": 1,
            "customer_count": 8,
            "average_revenue": 9000,
            "average_profit": 2000,
        },
    ],
    "cached": False,
}

ANOMALY_RESULT = {
    "available": True,
    "total_transactions": 100,
    "anomalies_detected": 5,
    "normal_transactions": 95,
    "anomalies": [
        {"Revenue": 50000, "Profit": 20000, "Units_Sold": 100}
    ],
    "cached": False,
}


@pytest.fixture(scope="session")
def frontend_server():
    command = (
        "npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort"
        if os.name == "nt"
        else "npm run dev -- --host 127.0.0.1 --port 5173 --strictPort"
    )

    process = subprocess.Popen(
        command,
        cwd=str(FRONTEND_DIR),
        shell=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(FRONTEND_URL, timeout=2)
                break
            except Exception:
                if process.poll() is not None:
                    pytest.fail("Vite frontend server stopped unexpectedly.")
                time.sleep(1)
        else:
            pytest.fail("Frontend server did not start within 60 seconds.")

        yield FRONTEND_URL

    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(headless=True)
        yield instance
        instance.close()


@pytest.fixture
def page(browser, frontend_server):
    browser_page = browser.new_page(viewport={"width": 1440, "height": 1000})
    browser_page.set_default_timeout(15000)

    yield browser_page

    browser_page.close()


def mock_backend(page):
    def handle_request(route):
        request = route.request
        url = request.url
        path = url.split(":8000")[-1].split("?")[0]
        method = request.method

        body = None
        status = 200

        if path == "/api/upload" and method == "POST":
            body = UPLOAD_RESULT

        elif path == "/api/clean" and method == "POST":
            body = {
                "rows_removed": 2,
                "duplicates_removed": 2,
                "missing_values_before": 5,
                "missing_values_after": 0,
            }

        elif path == "/api/datasets" and method == "GET":
            body = [DATASET]

        elif path.endswith("/forecast") and method == "GET":
            body = FORECAST_RESULT

        elif path.endswith("/segments") and method == "GET":
            body = SEGMENT_RESULT

        elif path.endswith("/anomalies") and method == "GET":
            body = ANOMALY_RESULT

        elif path.endswith("/analytics/datasets/1/history"):
            body = {
                "dataset_id": 1,
                "total_saved_analyses": 3,
                "history": [
                    {
                        "id": 1,
                        "analysis_type": "forecast_7_days",
                        "created_at": "2026-12-11T10:00:00",
                        "results": FORECAST_RESULT,
                    }
                ],
            }

        elif path.endswith("/ai/datasets/1/history"):
            body = {
                "dataset_id": 1,
                "total": 1,
                "history": [
                    {
                        "id": 10,
                        "created_at": "2026-12-11T10:00:00",
                        "insights": "Previous business insight.",
                    }
                ],
            }

        elif path.endswith("/ai/datasets/1/insights") and method == "POST":
            body = {
                "dataset_id": 1,
                "analysis_type": "ai_insights",
                "insights": (
                    "## Business Findings\n\n"
                    "- Revenue is growing.\n"
                    "- Consider expanding inventory."
                ),
                "status": "success",
            }

        else:
            status = 404
            body = {"detail": f"Unmocked API request: {path}"}

        route.fulfill(
            status=status,
            content_type="application/json",
            body=json.dumps(body),
        )

    page.route("**/*", handle_request)


def test_workspace_upload_and_clean(page):
    mock_backend(page)
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))

    page.goto(FRONTEND_URL + "/workspace")

    assert page.get_by_role("heading", name="Data workspace.").is_visible()
    assert page.get_by_role("heading", name="Start with your data.").is_visible()

    page.locator('input[type="file"]').first.set_input_files({
        "name": "sales.csv",
        "mimeType": "text/csv",
        "buffer": b"Date,Revenue\n2025-01-01,1000\n",
    })

    assert page.get_by_text("sales.csv").first.is_visible()
    assert page.get_by_text("Total records").is_visible()
    assert page.get_by_text("100", exact=True).first.is_visible()
    assert page.get_by_role("heading", name="Dataset preview").is_visible()

    page.get_by_role("button", name="Run data cleaning").click()

    assert page.get_by_role("heading", name="Cleaning report").is_visible()
    assert page.get_by_text("Cleaning completed.").is_visible()

    assert not page_errors, page_errors


def test_analytics_dashboard(page):
    mock_backend(page)
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))

    page.goto(FRONTEND_URL + "/analytics")

    page.get_by_label("SELECT DATASET").select_option("1")

    assert page.get_by_role("heading", name="Business Analytics").is_visible()
    assert page.get_by_text("Sales Forecast").is_visible()
    assert page.get_by_text("Customer Segmentation").is_visible()
    assert page.get_by_text("Anomaly Detection").is_visible()

    assert page.get_by_text("Cached result").count() == 0
    assert page.get_by_text("Freshly generated").count() >= 1

    assert not page_errors, page_errors


def test_ai_insights_generation_and_history(page):
    mock_backend(page)
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))

    page.goto(FRONTEND_URL + "/ai-insights")

    page.get_by_role(
        "button", name="Generate AI Insights"
    ).click()

    assert page.get_by_role(
        "heading", name="Generated Business Intelligence"
    ).is_visible()

    assert page.get_by_text("Revenue is growing.").is_visible()
    assert page.get_by_text("Previous business insight.").is_visible()

    assert not page_errors, page_errors


def test_navigation_between_all_pages(page):
    mock_backend(page)
    page.goto(FRONTEND_URL + "/workspace")

    page.get_by_role("link", name="Business Analytics").click()
    assert page.get_by_role("heading", name="Business Analytics").is_visible()

    page.get_by_role("link", name="AI Insights").click()
    assert page.get_by_role("heading", name="AI Business Insights").is_visible()

    page.get_by_role("link", name="Data Workspace").click()
    assert page.get_by_role("heading", name="Data workspace.").is_visible()


def test_mobile_responsive_pages(page):
    mock_backend(page)
    page.set_viewport_size({"width": 390, "height": 844})

    for path, heading in [
        ("/workspace", "Data workspace."),
        ("/analytics", "Business Analytics"),
        ("/ai-insights", "AI Business Insights"),
    ]:
        page.goto(FRONTEND_URL + path)
        assert page.get_by_role("heading", name=heading).is_visible()
        assert page.locator("body").is_visible()
