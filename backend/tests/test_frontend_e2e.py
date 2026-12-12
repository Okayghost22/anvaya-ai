import json
import os
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
SCREENSHOT_DIR = Path(__file__).resolve().parents[2] / "test-results" / "screenshots"
FRONTEND_URL = "http://127.0.0.1:5173"


def _is_port_in_use(port):
    for family, host in [
        (socket.AF_INET, "127.0.0.1"),
        (socket.AF_INET6, "::1"),
    ]:
        try:
            with socket.socket(family, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.3)
                if sock.connect_ex((host, port)) == 0:
                    return True
        except OSError:
            continue
    return False


def _pick_frontend_port(preferred=5173):
    if not _is_port_in_use(preferred):
        return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]

TEST_USER = {
    "id": 1,
    "name": "Aarav Analyst",
    "email": "aarav@example.com",
}
TEST_TOKEN = "mock-jwt-token-anvaya"

DATASET = {
    "id": 1,
    "filename": "sales.csv",
    "rows": 100,
    "columns": 5,
    "status": "ready",
}

UPLOAD_RESULT = {
    "dataset_id": 1,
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

REPORT_CONTENT = "# ANVAYA — Business Intelligence Report\n\n**Dataset:** sales.csv\n"


@pytest.fixture(scope="session")
def frontend_server():
    global FRONTEND_URL
    port = _pick_frontend_port(5173)
    FRONTEND_URL = f"http://127.0.0.1:{port}"
    command = (
        f"npm.cmd run dev -- --host 127.0.0.1 --port {port} --strictPort --bypass-lock"
        if os.name == "nt"
        else f"npm run dev -- --host 127.0.0.1 --port {port} --strictPort --bypass-lock"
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


@pytest.fixture
def page(playwright_browser, frontend_server, request):
    browser_page = playwright_browser.new_page(viewport={"width": 1440, "height": 1000})
    browser_page.set_default_timeout(15000)

    yield browser_page

    rep_call = getattr(request.node, "rep_call", None)
    if rep_call and rep_call.failed:
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        browser_page.screenshot(
            path=str(SCREENSHOT_DIR / f"{request.node.name}.png"),
            full_page=True,
        )

    browser_page.close()


def mock_backend(page, overrides=None):
    overrides = overrides or {}

    def handle_request(route):
        request = route.request
        url = request.url
        if ":8000" not in url:
            route.continue_()
            return

        path = url.split(":8000")[-1].split("?")[0]
        method = request.method
        auth_header = request.headers.get("authorization", "")

        override_key = f"{method} {path}"
        if override_key in overrides:
            spec = overrides[override_key]
            if "raw_body" in spec:
                route.fulfill(
                    status=spec.get("status", 200),
                    headers=spec.get("headers", {}),
                    body=spec["raw_body"],
                )
            else:
                route.fulfill(
                    status=spec.get("status", 200),
                    content_type="application/json",
                    body=json.dumps(spec.get("body", {})),
                )
            return

        body = None
        status = 200

        if path == "/api/health" and method == "GET":
            body = {"status": "healthy", "application": "ANVAYA"}

        elif path == "/api/auth/login" and method == "POST":
            body = {
                "message": "Login successful.",
                "access_token": TEST_TOKEN,
                "token_type": "bearer",
                "user": TEST_USER,
            }

        elif path == "/api/auth/signup" and method == "POST":
            body = {
                "message": "Account created successfully.",
                "access_token": TEST_TOKEN,
                "token_type": "bearer",
                "user": TEST_USER,
            }

        elif path == "/api/auth/me" and method == "GET":
            if auth_header == f"Bearer {TEST_TOKEN}":
                body = TEST_USER
            else:
                status = 401
                body = {"detail": "Invalid or expired authentication token."}

        elif auth_header != f"Bearer {TEST_TOKEN}" and path != "/api/clean":
            status = 401
            body = {"detail": "Not authenticated"}

        elif path == "/api/upload" and method == "POST":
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

        elif path == "/api/datasets/1" and method == "DELETE":
            body = {"message": "Dataset deleted successfully.", "dataset_id": 1}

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

        elif path == "/api/reports/datasets/1" and method == "POST":
            body = {
                "status": "success",
                "report_id": 7,
                "dataset_id": 1,
                "title": "Business Intelligence Report - sales.csv",
                "content": REPORT_CONTENT,
                "created_at": "2026-12-11T10:00:00",
            }

        elif path == "/api/reports/datasets/1" and method == "GET":
            body = {
                "dataset_id": 1,
                "total": 1,
                "reports": [
                    {
                        "id": 7,
                        "title": "Business Intelligence Report - sales.csv",
                        "created_at": "2026-12-11T10:00:00",
                    }
                ],
            }

        elif path == "/api/reports/7" and method == "GET":
            body = {
                "id": 7,
                "dataset_id": 1,
                "title": "Business Intelligence Report - sales.csv",
                "content": REPORT_CONTENT,
                "created_at": "2026-12-11T10:00:00",
            }

        elif path == "/api/reports/7/download" and method == "GET":
            route.fulfill(
                status=200,
                headers={
                    "Content-Type": "text/markdown; charset=utf-8",
                    "Content-Disposition": 'attachment; filename="anvaya_report_7.md"',
                    "Access-Control-Expose-Headers": "Content-Disposition",
                },
                body=REPORT_CONTENT,
            )
            return

        else:
            status = 404
            body = {"detail": f"Unmocked API request: {path}"}

        route.fulfill(
            status=status,
            content_type="application/json",
            body=json.dumps(body),
        )

    page.route("**/*", handle_request)


def authenticate_session(page):
    page.goto(FRONTEND_URL + "/login")
    page.evaluate(
        f'sessionStorage.setItem("anvaya_access_token", "{TEST_TOKEN}");'
    )


def test_unauthenticated_redirects_and_auth_pages(page):
    mock_backend(page)
    page_errors = []
    console_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error"
        else None,
    )

    for protected_path in ["/workspace", "/analytics", "/ai-insights", "/reports"]:
        page.goto(FRONTEND_URL + protected_path)
        page.wait_for_url("**/login")
        expect(page.get_by_role("heading", name="Sign in.")).to_be_visible()

    page.get_by_role("link", name="Create an account").click()
    page.wait_for_url("**/signup")
    expect(page.get_by_role("heading", name="Create account.")).to_be_visible()

    page.get_by_label("Full name").fill("Aarav Analyst")
    page.get_by_label("Email").fill("aarav@example.com")
    page.get_by_label("Password").fill("password123")
    page.get_by_role("button", name="Create account").click()

    page.wait_for_url("**/workspace")
    expect(page.get_by_role("heading", name="Data workspace.")).to_be_visible()
    expect(page.get_by_text("Aarav Analyst")).to_be_visible()

    page.get_by_role("button", name="Logout").click()
    page.wait_for_url("**/login")
    expect(page.get_by_role("heading", name="Sign in.")).to_be_visible()

    assert not page_errors, page_errors
    assert not console_errors, console_errors


def test_workspace_upload_and_clean(page):
    mock_backend(page)
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))

    authenticate_session(page)
    page.goto(FRONTEND_URL + "/workspace")

    expect(page.get_by_role("heading", name="Data workspace.")).to_be_visible()
    expect(page.get_by_role("heading", name="Start with your data.")).to_be_visible()

    page.locator('input[type="file"]').first.set_input_files({
        "name": "sales.csv",
        "mimeType": "text/csv",
        "buffer": b"Date,Revenue\n2025-01-01,1000\n",
    })

    expect(page.get_by_text("sales.csv").first).to_be_visible()
    expect(page.get_by_text("Total records")).to_be_visible()
    expect(page.get_by_text("100", exact=True).first).to_be_visible()
    expect(page.get_by_role("heading", name="Dataset preview")).to_be_visible()

    page.get_by_role("button", name="Run data cleaning").click()

    expect(page.get_by_role("heading", name="Cleaning report")).to_be_visible()
    expect(page.get_by_text("Cleaning completed.")).to_be_visible()

    assert not page_errors, page_errors


def test_analytics_dashboard(page):
    mock_backend(page)
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))

    authenticate_session(page)
    page.goto(FRONTEND_URL + "/analytics")

    page.get_by_label("SELECT DATASET").select_option("1")

    expect(page.get_by_role("heading", name="Business Analytics")).to_be_visible()
    expect(page.get_by_text("Sales Forecast")).to_be_visible()
    expect(page.get_by_text("Customer Segmentation")).to_be_visible()
    expect(page.get_by_text("Anomaly Detection")).to_be_visible()

    assert page.get_by_text("Cached result").count() == 0
    assert page.get_by_text("Freshly generated").count() >= 1

    assert not page_errors, page_errors


def test_ai_insights_generation_and_history(page):
    mock_backend(page)
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))

    authenticate_session(page)
    page.goto(FRONTEND_URL + "/ai-insights")

    page.get_by_role(
        "button", name="Generate AI Insights"
    ).click()

    expect(
        page.get_by_role("heading", name="Generated Business Intelligence")
    ).to_be_visible()

    expect(page.get_by_text("Revenue is growing.")).to_be_visible()
    page.get_by_role("button", name="Insight #10").click()
    expect(page.get_by_text("Previous business insight.")).to_be_visible()

    assert not page_errors, page_errors


def test_reports_preview_and_authenticated_download(page):
    mock_backend(page)
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))

    authenticate_session(page)
    page.goto(FRONTEND_URL + "/reports")

    expect(page.get_by_role("heading", name="Business Reports.")).to_be_visible()
    expect(
        page.get_by_role(
            "heading", name="ANVAYA — Business Intelligence Report"
        )
    ).to_be_visible()

    with page.expect_download() as download_info:
        page.get_by_role("button", name="Download").click()
    download = download_info.value
    assert download.suggested_filename == "anvaya_report_7.md"

    assert not page_errors, page_errors


def test_navigation_between_all_pages(page):
    mock_backend(page)
    authenticate_session(page)
    page.goto(FRONTEND_URL + "/workspace")

    page.get_by_role("link", name="Business Analytics").click()
    expect(page.get_by_role("heading", name="Business Analytics")).to_be_visible()

    page.get_by_role("link", name="AI Insights").click()
    expect(page.get_by_role("heading", name="AI Business Insights")).to_be_visible()

    page.get_by_role("link", name="Reports").click()
    expect(page.get_by_role("heading", name="Business Reports.")).to_be_visible()

    page.get_by_role("link", name="Data Workspace").click()
    expect(page.get_by_role("heading", name="Data workspace.")).to_be_visible()


def test_mobile_responsive_pages(page):
    mock_backend(page)
    authenticate_session(page)

    for viewport in [
        {"width": 768, "height": 1024},
        {"width": 390, "height": 844},
    ]:
        page.set_viewport_size(viewport)
        for path, heading in [
            ("/workspace", "Data workspace."),
            ("/analytics", "Business Analytics"),
            ("/ai-insights", "AI Business Insights"),
            ("/reports", "Business Reports."),
        ]:
            page.goto(FRONTEND_URL + path)
            expect(page.get_by_role("heading", name=heading)).to_be_visible()
            expect(page.locator("body")).to_be_visible()


def test_session_reload_and_expired_token_redirect_mocked(page):
    """[Mocked API] Verify valid token survives refresh and 401 clears session."""
    mock_backend(page)
    authenticate_session(page)
    page.goto(FRONTEND_URL + "/workspace")
    expect(page.get_by_role("heading", name="Data workspace.")).to_be_visible()

    page.reload()
    expect(page.get_by_role("heading", name="Data workspace.")).to_be_visible()
    expect(page.get_by_text("Aarav Analyst")).to_be_visible()

    # Simulate an expired/rejected token on /api/auth/me and reload
    page.unroute("**/*")
    mock_backend(
        page,
        overrides={
            "GET /api/auth/me": {
                "status": 401,
                "body": {"detail": "Invalid or expired authentication token."},
            }
        },
    )
    page.reload()
    page.wait_for_url("**/login")
    expect(page.get_by_role("heading", name="Sign in.")).to_be_visible()


def test_auth_validation_and_login_error_mocked(page):
    """[Mocked API] Verify login error message and signup password validation."""
    mock_backend(
        page,
        overrides={
            "POST /api/auth/login": {
                "status": 401,
                "body": {"detail": "Incorrect email or password."},
            }
        },
    )
    page.goto(FRONTEND_URL + "/login")
    page.get_by_label("Email").fill("aarav@example.com")
    page.get_by_label("Password").fill("wrongpass")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert")).to_contain_text(
        "Incorrect email or password."
    )

    page.get_by_role("link", name="Create an account").click()
    page.get_by_label("Full name").fill("Aarav Analyst")
    page.get_by_label("Email").fill("aarav@example.com")
    page.get_by_label("Password").fill("short")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_role("alert")).to_contain_text(
        "Password must be at least 8 characters."
    )


def test_workspace_saved_datasets_select_and_delete_mocked(page):
    """[Mocked API] Verify saved dataset selection and deletion in Workspace."""
    mock_backend(page)
    authenticate_session(page)
    page.goto(FRONTEND_URL + "/workspace")

    expect(page.get_by_role("heading", name="Saved datasets")).to_be_visible()
    expect(page.get_by_text("sales.csv").first).to_be_visible()

    page.get_by_role("button", name="Use dataset").click()
    expect(page.get_by_role("button", name="Active dataset")).to_be_visible()

    page.get_by_role("button", name="Delete sales.csv").click()
    expect(page.get_by_text('Deleted "sales.csv".')).to_be_visible()


def test_empty_states_and_ai_rate_limit_error_mocked(page):
    """[Mocked API] Verify empty dataset states and AI 429 error display."""
    mock_backend(
        page,
        overrides={
            "GET /api/datasets": {"status": 200, "body": []},
        },
    )
    authenticate_session(page)
    page.goto(FRONTEND_URL + "/analytics")
    expect(page.get_by_role("heading", name="No datasets available")).to_be_visible()

    page.goto(FRONTEND_URL + "/reports")
    expect(page.get_by_role("heading", name="No datasets available")).to_be_visible()

    page.unroute("**/*")
    mock_backend(
        page,
        overrides={
            "POST /api/ai/datasets/1/insights": {
                "status": 429,
                "body": {
                    "detail": "Groq API rate limit reached. Please try again later."
                },
            }
        },
    )
    page.goto(FRONTEND_URL + "/ai-insights")
    page.get_by_role("button", name="Generate AI Insights").click()
    expect(page.get_by_role("alert")).to_contain_text("rate limit")


def test_safe_markdown_blocks_xss_and_javascript_links_mocked(page):
    """[Mocked API] Verify raw HTML/script and javascript: links in Markdown are neutralized."""
    xss_markdown = (
        "# Executive Summary\n\n"
        "<script>window.__xssExecuted = true;</script>\n"
        '<img src="x" onerror="window.__xssExecuted = true" />\n\n'
        "[Unsafe Link](javascript:alert(1)) and [Safe Link](https://example.com)"
    )
    mock_backend(
        page,
        overrides={
            "POST /api/ai/datasets/1/insights": {
                "status": 200,
                "body": {
                    "dataset_id": 1,
                    "analysis_type": "ai_insights",
                    "insights": xss_markdown,
                    "status": "success",
                },
            }
        },
    )
    authenticate_session(page)
    page.goto(FRONTEND_URL + "/ai-insights")
    page.get_by_role("button", name="Generate AI Insights").click()

    expect(
        page.get_by_role("heading", name="Executive Summary")
    ).to_be_visible()

    assert page.evaluate("Boolean(window.__xssExecuted)") is False
    assert page.locator(".ai-output-content script").count() == 0
    assert page.locator(".ai-output-content img").count() == 0
    assert page.locator('.ai-output-content a[href^="javascript:"]').count() == 0
    safe_link = page.locator('.ai-output-content a[href="https://example.com"]')
    expect(safe_link).to_be_visible()
    expect(safe_link).to_have_attribute("rel", "noopener noreferrer")


def test_reports_markdown_tables_pagination_and_download_completeness_mocked(page):
    """[Mocked API] Verify GFM tables, 150-row pagination in preview, full download, and mobile table scroll."""
    customer_rows = "\n".join(
        f"| CUST_{i:04d} | Segment {i % 3} |" for i in range(1, 151)
    )
    rich_report = (
        "# ANVAYA — Business Intelligence Report\n\n"
        "**Dataset:** sales.csv\n\n"
        "---\n\n"
        "## Executive Summary\n\n"
        "Performance summary across forecasting, customer segmentation, and anomalies.\n\n"
        "## Sales Forecast\n\n"
        "**Forecast Horizon:** 7 days\n"
        "**Total Predicted Revenue:** ₹12,250.00\n\n"
        "| Forecast Date | Predicted Revenue |\n"
        "| --- | --- |\n"
        "| 2026-01-01 | ₹1,000.00 |\n"
        "| 2026-01-02 | ₹1,250.00 |\n"
        "| 2026-01-03 | ₹1,500.00 |\n"
        "| 2026-01-04 | ₹1,750.00 |\n"
        "| 2026-01-05 | ₹2,000.00 |\n"
        "| 2026-01-06 | ₹2,250.00 |\n"
        "| 2026-01-07 | ₹2,500.00 |\n\n"
        "## Customer Segmentation\n\n"
        "### Segment Summary\n\n"
        "| Segment | Customer Count | Average Revenue | Average Profit |\n"
        "| --- | --- | --- | --- |\n"
        "| Segment 0 | 50 | ₹1,25,000.50 | ₹25,000.25 |\n"
        "| Segment 1 | 50 | ₹42,000.00 | — |\n\n"
        "### Customer Allocation Details\n\n"
        "| Customer ID | Assigned Segment |\n"
        "| --- | --- |\n"
        f"{customer_rows}\n\n"
        "## Anomaly Detection\n\n"
        "### Anomaly Summary\n\n"
        "| Metric | Value |\n"
        "| --- | --- |\n"
        "| Total Transactions | 200 |\n"
        "| Normal Transactions | 199 |\n"
        "| Detected Anomalies | 1 |\n"
        "| Anomaly Rate | 0.50% |\n\n"
        "### Detected Transaction Details\n\n"
        "| Transaction ID | Date | Customer ID | Product | Category | Region | Revenue | Anomaly Score |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| TX_9001 | 2026-01-03 | CUST_0001 | Enterprise Pro | Electronics | West | ₹2,45,000.75 | 0.9123 |\n\n"
        "## AI Business Insights\n\n"
        "### Key Business Findings\n\n"
        "| Finding | Supporting Metric | Business Meaning |\n"
        "| --- | --- | --- |\n"
        "| Segment concentration | ₹1,25,000.50 avg revenue | Retention focus |\n\n"
        "- **High Priority:** Audit TX_9001 outlier.\n"
    )

    mock_backend(
        page,
        overrides={
            "GET /api/reports/7": {
                "status": 200,
                "body": {
                    "id": 7,
                    "dataset_id": 1,
                    "title": "Business Intelligence Report - sales.csv",
                    "content": rich_report,
                    "created_at": "2026-12-11T10:00:00",
                },
            },
            "GET /api/reports/7/download": {
                "status": 200,
                "headers": {
                    "Content-Type": "text/markdown; charset=utf-8",
                    "Content-Disposition": 'attachment; filename="anvaya_report_7.md"',
                    "Access-Control-Expose-Headers": "Content-Disposition",
                },
                "raw_body": rich_report,
            },
        },
    )
    authenticate_session(page)
    page.goto(FRONTEND_URL + "/reports")

    # Actual HTML tables rendered (never raw Markdown pipe rows)
    tables = page.locator(".report-markdown table")
    expect(tables).to_have_count(6)
    expect(page.locator(".report-markdown th", has_text="Predicted Revenue")).to_be_visible()
    expect(page.locator(".report-markdown th", has_text="Average Profit")).to_be_visible()
    expect(page.locator(".report-markdown td", has_text="0.50%")).to_be_visible()
    expect(page.locator(".report-markdown td", has_text="TX_9001")).to_be_visible()
    expect(page.locator(".report-markdown th", has_text="Business Meaning")).to_be_visible()

    # Compact pagination on 150-row Customer Allocation Details
    expect(page.get_by_text("Showing 1–10 of 150 rows")).to_be_visible()
    expect(page.locator(".report-markdown td", has_text="CUST_0010")).to_be_visible()
    expect(page.locator(".report-markdown td", has_text="CUST_0015")).to_have_count(0)

    page.get_by_role("button", name="Next").click()
    expect(page.get_by_text("Showing 11–20 of 150 rows")).to_be_visible()
    expect(page.locator(".report-markdown td", has_text="CUST_0015")).to_be_visible()

    page.get_by_role("button", name="Show all (150)").click()
    expect(page.get_by_text("Showing all 150 rows")).to_be_visible()
    expect(page.locator(".report-markdown td", has_text="CUST_0150")).to_be_visible()

    # Re-collapse before downloading to prove download ALWAYS contains all 150 rows
    page.get_by_role("button", name="Paginate (10/page)").click()
    expect(page.get_by_text("Showing 1–10 of 150 rows")).to_be_visible()

    with page.expect_download() as download_info:
        page.get_by_role("button", name="Download").click()
    download = download_info.value
    downloaded_text = Path(download.path()).read_text(encoding="utf-8")
    assert "| CUST_0001 | Segment 1 |" in downloaded_text
    assert "| CUST_0150 | Segment 0 |" in downloaded_text
    assert "| TX_9001 |" in downloaded_text

    # Mobile responsive table overflow check
    page.set_viewport_size({"width": 390, "height": 844})
    has_scroll_wrappers = page.evaluate(
        "document.querySelectorAll('.report-markdown .md-table-wrap').length >= 6"
    )
    assert has_scroll_wrappers is True
    page_overflow = page.evaluate(
        "document.documentElement.scrollWidth <= window.innerWidth + 2"
    )
    assert page_overflow is True


def test_ai_insights_renders_gfm_tables_safely_mocked(page):
    """[Mocked API] Verify GFM tables inside AI Insights render as HTML tables with XSS blocked."""
    ai_table_markdown = (
        "# Key Business Findings\n\n"
        "| Finding | Supporting Metric | Link |\n"
        "| --- | --- | --- |\n"
        "| Peak day | ₹25,000.00 | [Bad](javascript:alert(1)) |\n\n"
        "<script>window.__aiTableXss = true;</script>"
    )
    mock_backend(
        page,
        overrides={
            "POST /api/ai/datasets/1/insights": {
                "status": 200,
                "body": {
                    "dataset_id": 1,
                    "analysis_type": "ai_insights",
                    "insights": ai_table_markdown,
                    "status": "success",
                },
            }
        },
    )
    authenticate_session(page)
    page.goto(FRONTEND_URL + "/ai-insights")
    page.get_by_role("button", name="Generate AI Insights").click()

    expect(page.locator(".ai-output-content table")).to_have_count(1)
    expect(page.locator(".ai-output-content th", has_text="Supporting Metric")).to_be_visible()
    expect(page.locator(".ai-output-content td", has_text="₹25,000.00")).to_be_visible()
    assert page.locator('.ai-output-content a[href^="javascript:"]').count() == 0
    assert page.evaluate("Boolean(window.__aiTableXss)") is False
