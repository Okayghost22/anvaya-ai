import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import expect


BACKEND_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
SCREENSHOT_DIR = Path(__file__).resolve().parents[2] / "test-results" / "screenshots"


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_http(url, process, name):
    for _ in range(60):
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except Exception:
            if process.poll() is not None:
                pytest.fail(f"{name} stopped unexpectedly.")
            time.sleep(0.5)
    pytest.fail(f"{name} did not become ready within 30 seconds.")


def _terminate_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


@pytest.fixture()
def live_stack(tmp_path):
    """Launch isolated FastAPI (SQLite) + Vite frontend for live browser integration."""
    api_port = _free_port()
    ui_port = _free_port()

    db_file = tmp_path / "live_integration.db"
    upload_dir = tmp_path / "live_uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    backend_env = os.environ.copy()
    backend_env["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    backend_env["ANVAYA_UPLOAD_DIR"] = str(upload_dir)
    backend_env["ANVAYA_CORS_ORIGINS"] = f"http://127.0.0.1:{ui_port}"
    backend_env["GROQ_API_KEY"] = ""
    backend_env.setdefault("JWT_SECRET_KEY", "live-integration-test-secret-32chars")

    backend_cmd = [
        sys.executable,
        "-c",
        (
            "from app.database import Base, engine; "
            "from app.models import User, Dataset, AnalysisResult, Report; "
            "Base.metadata.create_all(bind=engine); "
            "import app.routes.ai as ai_routes; "
            "ai_routes.generate_business_insights = lambda data: "
            "'# Executive Summary\\n\\nDeterministic QA insight for live SQLite integration.'; "
            "import uvicorn; "
            f"uvicorn.run('app.main:app', host='127.0.0.1', port={api_port}, log_level='warning')"
        ),
    ]
    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=str(BACKEND_DIR),
        env=backend_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    frontend_env = os.environ.copy()
    frontend_env["VITE_API_BASE_URL"] = f"http://127.0.0.1:{api_port}"
    npm_cmd = (
        f"npm.cmd run dev -- --host 127.0.0.1 --port {ui_port} --strictPort --bypass-lock"
        if os.name == "nt"
        else f"npm run dev -- --host 127.0.0.1 --port {ui_port} --strictPort --bypass-lock"
    )
    frontend_proc = subprocess.Popen(
        npm_cmd,
        cwd=str(FRONTEND_DIR),
        env=frontend_env,
        shell=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        _wait_for_http(
            f"http://127.0.0.1:{api_port}/api/health",
            backend_proc,
            "Live SQLite FastAPI backend",
        )
        _wait_for_http(
            f"http://127.0.0.1:{ui_port}",
            frontend_proc,
            "Live integration Vite frontend",
        )
        yield f"http://127.0.0.1:{ui_port}"
    finally:
        _terminate_process(frontend_proc)
        _terminate_process(backend_proc)


def test_live_sqlite_end_to_end_user_journey(
    live_stack, playwright_browser, request
):
    """[Live FastAPI + SQLite Integration] Real signup, upload, analytics, report, logout, login."""
    rows = ["Date,Customer_ID,Region,Category,Revenue,Profit,Units_Sold"]
    for i in range(40):
        month = "01" if i < 28 else "02"
        date_str = f"2025-{month}-{(i % 28) + 1:02d}"
        cust = f"CUST_{(i % 5) + 1:02d}"
        rev = 1000 + i * 50
        profit = 250 + i * 10
        rows.append(f"{date_str},{cust},North,Electronics,{rev},{profit},{(i % 4) + 1}")
    csv_bytes = ("\n".join(rows) + "\n").encode("utf-8")

    page = playwright_browser.new_page(viewport={"width": 1440, "height": 1000})
    page.set_default_timeout(20000)
    page_errors = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    try:
        # 1. Signup against real FastAPI + SQLite
        page.goto(f"{live_stack}/signup")
        page.get_by_label("Full name").fill("Integration User")
        page.get_by_label("Email").fill("liveqa@example.com")
        page.get_by_label("Password").fill("password123")
        page.get_by_role("button", name="Create account").click()

        page.wait_for_url("**/workspace")
        expect(page.get_by_role("heading", name="Data workspace.")).to_be_visible()
        expect(page.get_by_text("Integration User")).to_be_visible()

        # 2. Upload CSV to real FastAPI + SQLite
        page.locator('input[type="file"]').first.set_input_files({
            "name": "live_sales.csv",
            "mimeType": "text/csv",
            "buffer": csv_bytes,
        })
        expect(page.get_by_text("live_sales.csv").first).to_be_visible()
        expect(page.get_by_role("button", name="Active dataset")).to_be_visible()

        # 3. Reload page to verify real /api/auth/me + persisted dataset list
        page.reload()
        expect(page.get_by_text("live_sales.csv").first).to_be_visible()

        # 4. Run real analytics on uploaded dataset
        page.get_by_role("link", name="Business Analytics").click()
        expect(page.get_by_role("heading", name="Sales Forecast")).to_be_visible()
        expect(
            page.get_by_role("heading", name="Customer Segmentation")
        ).to_be_visible()
        expect(
            page.get_by_role("heading", name="Anomaly Detection")
        ).to_be_visible()

        # 4b. Generate & persist AI Insights via real backend route (stubbed Groq)
        page.get_by_role("link", name="AI Insights").click()
        expect(
            page.get_by_role("heading", name="AI Business Insights")
        ).to_be_visible()
        expect(
            page.get_by_text("No saved AI insights for this dataset yet.")
        ).to_be_visible()
        page.get_by_role("button", name="Generate AI Insights").click()
        expect(
            page.get_by_role("heading", name="Generated Business Intelligence")
        ).to_be_visible()
        expect(
            page.get_by_text("Deterministic QA insight for live SQLite integration.")
        ).to_be_visible()
        expect(page.get_by_text("1 saved")).to_be_visible()

        # 5. Generate & download real Markdown report
        page.get_by_role("link", name="Reports").click()
        page.get_by_role("button", name="Generate Report").click()
        expect(
            page.get_by_role(
                "heading", name="ANVAYA — Business Intelligence Report"
            )
        ).to_be_visible()

        with page.expect_download() as download_info:
            page.get_by_role("button", name="Download").click()
        download = download_info.value
        assert download.suggested_filename.endswith(".md")
        assert page.locator(".report-markdown table").count() >= 1
        assert page.locator(".report-markdown pre code", has_text='"forecast"').count() == 0
        downloaded_live_report = Path(download.path()).read_text(encoding="utf-8")
        assert "```json" not in downloaded_live_report
        assert "| Forecast Date | Predicted Revenue |" in downloaded_live_report

        # 6. Logout and sign back in
        page.get_by_role("button", name="Logout").click()
        page.wait_for_url("**/login")

        page.get_by_label("Email").fill("liveqa@example.com")
        page.get_by_label("Password").fill("password123")
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_url("**/workspace")
        expect(page.get_by_text("live_sales.csv").first).to_be_visible()

        assert not page_errors, page_errors
    except Exception:
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(
            path=str(SCREENSHOT_DIR / f"{request.node.name}.png"),
            full_page=True,
        )
        raise
    finally:
        page.close()
