#!/usr/bin/env python3
"""One-command QA runner for ANVAYA (Phase 5.1)."""

import html
import json
import os
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
RESULTS_DIR = ROOT_DIR / "test-results"
LOGS_DIR = RESULTS_DIR / "logs"
SCREENSHOTS_DIR = RESULTS_DIR / "screenshots"


def resolve_backend_python() -> str:
    candidates = [
        BACKEND_DIR / ".venv" / "Scripts" / "python.exe",
        BACKEND_DIR / ".venv" / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return sys.executable


def resolve_npm() -> str:
    if os.name == "nt":
        return shutil.which("npm.cmd") or "npm.cmd"
    return shutil.which("npm") or "npm"


def parse_junit(xml_path: Path) -> dict:
    if not xml_path.exists():
        return {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "passed": 0}
    try:
        root = ET.parse(xml_path).getroot()
        suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
        tests = sum(int(s.attrib.get("tests", 0)) for s in suites)
        failures = sum(int(s.attrib.get("failures", 0)) for s in suites)
        errors = sum(int(s.attrib.get("errors", 0)) for s in suites)
        skipped = sum(int(s.attrib.get("skipped", 0)) for s in suites)
        passed = max(0, tests - failures - errors - skipped)
        return {
            "tests": tests,
            "passed": passed,
            "failures": failures,
            "errors": errors,
            "skipped": skipped,
        }
    except Exception:
        return {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "passed": 0}


def run_stage(name: str, command: list, cwd: Path, env: dict, slug: str) -> dict:
    print(f"\n=== [{name}] ===", flush=True)
    print(f"Command: {' '.join(command)}", flush=True)
    start = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    duration = round(time.perf_counter() - start, 2)

    combined_output = ""
    if completed.stdout:
        combined_output += completed.stdout
    if completed.stderr:
        combined_output += "\n--- STDERR ---\n" + completed.stderr

    log_path = LOGS_DIR / f"{slug}.log"
    log_path.write_text(combined_output, encoding="utf-8")

    status = "passed" if completed.returncode == 0 else "failed"
    print(
        f"Result: {status.upper()} (exit={completed.returncode}, {duration}s)",
        flush=True,
    )
    if completed.returncode != 0 and combined_output.strip():
        tail = "\n".join(combined_output.strip().splitlines()[-30:])
        print(tail, flush=True)

    return {
        "name": name,
        "slug": slug,
        "status": status,
        "exit_code": completed.returncode,
        "duration_seconds": duration,
        "log_file": str(log_path.relative_to(ROOT_DIR)).replace("\\", "/"),
    }


def write_html_summary(summary: dict, output_path: Path) -> None:
    rows = []
    for stage in summary["stages"]:
        color = "#2e6b3e" if stage["status"] == "passed" else "#a63d32"
        junit_info = ""
        if "junit" in stage:
            j = stage["junit"]
            junit_info = (
                f"{j['passed']}/{j['tests']} passed, "
                f"{j['failures']} failed, {j['errors']} errors, {j['skipped']} skipped"
            )
        rows.append(
            f"<tr>"
            f"<td>{html.escape(stage['name'])}</td>"
            f"<td style='color:{color};font-weight:700'>{html.escape(stage['status'].upper())}</td>"
            f"<td>{stage['exit_code']}</td>"
            f"<td>{stage['duration_seconds']}s</td>"
            f"<td>{html.escape(junit_info or '—')}</td>"
            f"<td><code>{html.escape(stage['log_file'])}</code></td>"
            f"</tr>"
        )

    screenshots = [
        p.name for p in sorted(SCREENSHOTS_DIR.glob("*.png"))
    ] if SCREENSHOTS_DIR.exists() else []
    screenshot_block = (
        "<ul>" + "".join(f"<li>{html.escape(s)}</li>" for s in screenshots) + "</ul>"
        if screenshots
        else "<p>No failure screenshots captured.</p>"
    )

    overall_color = "#2e6b3e" if summary["overall_status"] == "passed" else "#a63d32"
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>ANVAYA QA Summary</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #f4f0e8; color: #18232d; margin: 36px; }}
  h1 {{ margin-bottom: 6px; }}
  .meta {{ color: #666; margin-bottom: 24px; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #ded8cc; }}
  th, td {{ padding: 12px 14px; border-bottom: 1px solid #ece6db; text-align: left; font-size: 14px; }}
  th {{ background: #ebe5da; }}
</style>
</head>
<body>
  <h1>ANVAYA Automated QA Report</h1>
  <p class="meta">
    Generated: {html.escape(summary['generated_at'])} |
    Status: <strong style="color:{overall_color}">{html.escape(summary['overall_status'].upper())}</strong> |
    Total Duration: {summary['total_duration_seconds']}s
  </p>
  <table>
    <thead>
      <tr>
        <th>Stage</th>
        <th>Status</th>
        <th>Exit</th>
        <th>Duration</th>
        <th>Test Counts</th>
        <th>Log</th>
      </tr>
    </thead>
    <tbody>
      {''.join(rows)}
    </tbody>
  </table>
  <h2>Failure Screenshots</h2>
  {screenshot_block}
</body>
</html>
"""
    output_path.write_text(doc, encoding="utf-8")


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    # Clear stale failure screenshots from prior runs
    for old_png in SCREENSHOTS_DIR.glob("*.png"):
        old_png.unlink()

    py = resolve_backend_python()
    npm = resolve_npm()

    isolated_backend_env = os.environ.copy()
    isolated_backend_env["DATABASE_URL"] = "sqlite:///./anvaya_test.db"
    isolated_backend_env.setdefault(
        "JWT_SECRET_KEY", "qa-runner-isolated-secret-key-32chars"
    )
    # Keep empty string so python-dotenv does not load GROQ_API_KEY from backend/.env
    isolated_backend_env["GROQ_API_KEY"] = ""

    frontend_env = os.environ.copy()

    backend_junit = RESULTS_DIR / "backend-junit.xml"
    playwright_junit = RESULTS_DIR / "playwright-junit.xml"

    total_start = time.perf_counter()
    stages = []

    processed_dir = BACKEND_DIR / "data" / "processed"
    required_csvs = [
        processed_dir / "daily_sales.csv",
        processed_dir / "customer_features.csv",
        processed_dir / "clean_transactions.csv",
    ]
    if not all(p.exists() for p in required_csvs):
        stages.append(
            run_stage(
                "Generate Processed Reference CSVs",
                [py, "generate_dataset_v2.py"],
                BACKEND_DIR,
                isolated_backend_env,
                "00a_generate_dataset",
            )
        )
        stages.append(
            run_stage(
                "Prepare Processed Reference CSVs",
                [py, "prepare_data.py"],
                BACKEND_DIR,
                isolated_backend_env,
                "00b_prepare_data",
            )
        )

    stages.append(
        run_stage(
            "Backend Compile Check",
            [py, "-m", "compileall", "-q", "app"],
            BACKEND_DIR,
            isolated_backend_env,
            "01_backend_compile",
        )
    )

    backend_stage = run_stage(
        "Backend Pytest Suite (SQLite Isolated)",
        [
            py,
            "-m",
            "pytest",
            "tests/test_api.py",
            "tests/test_analytics_routes.py",
            "tests/test_ai_routes.py",
            "tests/test_reports_routes.py",
            "tests/test_auth_and_ownership.py",
            "tests/test_database.py",
            "tests/test_ml_analytics.py",
            "tests/test_security_and_performance.py",
            "-v",
            f"--junitxml={backend_junit}",
        ],
        BACKEND_DIR,
        isolated_backend_env,
        "02_backend_pytest",
    )
    backend_stage["junit"] = parse_junit(backend_junit)
    stages.append(backend_stage)

    stages.append(
        run_stage(
            "Frontend Lint (oxlint)",
            [npm, "run", "lint"],
            FRONTEND_DIR,
            frontend_env,
            "03_frontend_lint",
        )
    )

    stages.append(
        run_stage(
            "Frontend Production Build",
            [npm, "run", "build"],
            FRONTEND_DIR,
            frontend_env,
            "04_frontend_build",
        )
    )

    pw_stage = run_stage(
        "Playwright Browser E2E + Live SQLite Integration",
        [
            py,
            "-m",
            "pytest",
            "tests/test_frontend_e2e.py",
            "tests/test_live_browser_integration.py",
            "-v",
            f"--junitxml={playwright_junit}",
        ],
        BACKEND_DIR,
        isolated_backend_env,
        "05_playwright_e2e",
    )
    pw_stage["junit"] = parse_junit(playwright_junit)
    stages.append(pw_stage)

    overall_passed = all(s["status"] == "passed" for s in stages)
    total_duration = round(time.perf_counter() - total_start, 2)

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": "passed" if overall_passed else "failed",
        "total_duration_seconds": total_duration,
        "reports": {
            "backend_junit_xml": str(backend_junit.relative_to(ROOT_DIR)).replace("\\", "/"),
            "playwright_junit_xml": str(playwright_junit.relative_to(ROOT_DIR)).replace("\\", "/"),
        },
        "stages": stages,
    }

    summary_json = RESULTS_DIR / "qa-summary.json"
    summary_html = RESULTS_DIR / "qa-summary.html"
    summary_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_html_summary(summary, summary_html)

    print("\n================ QA SUMMARY ================", flush=True)
    for stage in stages:
        extra = ""
        if "junit" in stage:
            j = stage["junit"]
            extra = f" ({j['passed']}/{j['tests']} passed)"
        print(
            f"- {stage['name']}: {stage['status'].upper()}{extra} [{stage['duration_seconds']}s]",
            flush=True,
        )
    print(f"Overall: {summary['overall_status'].upper()} in {total_duration}s", flush=True)
    print(f"Reports: {RESULTS_DIR}", flush=True)

    return 0 if overall_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
