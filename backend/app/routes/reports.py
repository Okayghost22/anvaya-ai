
import math
import re
from io import BytesIO
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.logging_config import logger
from app.models import Dataset, AnalysisResult, Report, User
from app.routes.auth import get_current_user
from app.services.authorization import get_owned_dataset_or_404


router = APIRouter(
    prefix="/api/reports",
    tags=["Reports"]
)


def _to_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(numeric) or math.isinf(numeric):
        return None
    return numeric


def _to_int(value: Any) -> Optional[int]:
    numeric = _to_float(value)
    if numeric is None:
        return None
    return int(round(numeric))


def _format_indian_commas(integer_digits: str) -> str:
    if len(integer_digits) <= 3:
        return integer_digits
    last_three = integer_digits[-3:]
    rest = integer_digits[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    return ",".join(reversed(groups)) + "," + last_three


def _format_currency_inr(value: Any) -> str:
    numeric = _to_float(value)
    if numeric is None:
        return "—"
    negative = numeric < 0
    formatted = f"{abs(numeric):.2f}"
    integer_part, decimal_part = formatted.split(".")
    grouped = _format_indian_commas(integer_part)
    prefix = "-₹" if negative else "₹"
    return f"{prefix}{grouped}.{decimal_part}"


def _format_int(value: Any) -> str:
    numeric = _to_int(value)
    if numeric is None:
        return "—"
    return f"{numeric:,}"


def _escape_md_cell(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return "—"
    text = str(value).replace("\r\n", " ").replace("\r", " ").replace("\n", " ").replace("\t", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return "—"
    return text.replace("\\", "\\\\").replace("|", "\\|")


def _clean_inline_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    return re.sub(r"\s+", " ", text).strip()


def _pick_field(record: Dict[str, Any], candidates: List[str]) -> Any:
    if not isinstance(record, dict):
        return None
    for key in candidates:
        if key in record and record[key] is not None and str(record[key]).strip() != "":
            return record[key]
    normalized_map = {
        re.sub(r"[\s\-]+", "_", str(k).strip().lower()): v
        for k, v in record.items()
    }
    for key in candidates:
        norm_key = re.sub(r"[\s\-]+", "_", key.strip().lower())
        if norm_key in normalized_map:
            val = normalized_map[norm_key]
            if val is not None and str(val).strip() != "":
                return val
    return None


def _build_markdown_table(headers: List[str], rows: List[List[Any]]) -> List[str]:
    lines = [
        "| " + " | ".join(_escape_md_cell(header) for header in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_escape_md_cell(cell) for cell in row) + " |")
    return lines


def _format_segment_label(value: Any) -> str:
    if value is None:
        return "—"
    text = _clean_inline_text(value)
    if not text:
        return "—"
    if text.isdigit():
        return f"Segment {text}"
    return text


def format_forecast_section(results: Any) -> List[str]:
    lines = ["## Sales Forecast", ""]
    if not isinstance(results, dict) or not results.get("available"):
        reason = _clean_inline_text(results.get("reason")) if isinstance(results, dict) else ""
        msg = "Not available for this dataset."
        if reason:
            msg = f"{msg} ({reason})"
        lines.extend([msg, ""])
        return lines

    forecast_rows = results.get("forecast")
    if not isinstance(forecast_rows, list) or not forecast_rows:
        lines.extend(["Not available for this dataset.", ""])
        return lines

    table_rows: List[List[Any]] = []
    total_predicted = 0.0
    valid_revenue_count = 0

    for entry in forecast_rows:
        if not isinstance(entry, dict):
            continue
        date_val = entry.get("date")
        revenue_num = _to_float(entry.get("predicted_revenue"))
        if revenue_num is not None:
            total_predicted += revenue_num
            valid_revenue_count += 1
        table_rows.append([
            date_val,
            _format_currency_inr(revenue_num),
        ])

    if not table_rows:
        lines.extend(["Not available for this dataset.", ""])
        return lines

    total_display = _format_currency_inr(total_predicted) if valid_revenue_count > 0 else "—"
    lines.append(f"**Forecast Horizon:** {len(table_rows)} days")
    lines.append(f"**Total Predicted Revenue:** {total_display}")
    lines.append("")
    lines.extend(_build_markdown_table(["Forecast Date", "Predicted Revenue"], table_rows))
    lines.append("")
    return lines


def format_segmentation_section(results: Any) -> List[str]:
    lines = ["## Customer Segmentation", ""]
    if not isinstance(results, dict) or not results.get("available"):
        reason = _clean_inline_text(results.get("reason")) if isinstance(results, dict) else ""
        msg = "Not available for this dataset."
        if reason:
            msg = f"{msg} ({reason})"
        lines.extend([msg, ""])
        return lines

    segments = results.get("segments")
    if not isinstance(segments, list) or not segments:
        lines.extend(["Not available for this dataset.", ""])
        return lines

    total_customers = _format_int(results.get("total_customers"))
    num_segments = _format_int(results.get("number_of_segments"))
    lines.append(f"**Total Customers Profiled:** {total_customers} | **Segments:** {num_segments}")
    lines.append("")
    lines.extend(["### Segment Summary", ""])

    summary_rows: List[List[Any]] = []
    for seg in segments:
        if not isinstance(seg, dict):
            continue
        seg_name = _format_segment_label(seg.get("segment") if "segment" in seg else seg.get("label"))
        customer_count = _format_int(seg.get("customer_count"))
        avg_revenue = _format_currency_inr(seg.get("average_revenue"))
        avg_profit = _format_currency_inr(seg.get("average_profit"))
        summary_rows.append([seg_name, customer_count, avg_revenue, avg_profit])

    lines.extend(_build_markdown_table(
        ["Segment", "Customer Count", "Average Revenue", "Average Profit"],
        summary_rows,
    ))
    lines.append("")

    lines.extend(["### Customer Allocation Details", ""])
    customers = results.get("customers")
    if isinstance(customers, list) and customers:
        allocation_rows: List[List[Any]] = []
        for customer in customers:
            if not isinstance(customer, dict):
                continue
            customer_id = _pick_field(
                customer,
                ["Customer_ID", "customer_id", "CustomerID", "customer", "id"],
            )
            assigned_segment = _pick_field(
                customer,
                ["Segment", "segment", "Assigned_Segment", "assigned_segment"],
            )
            allocation_rows.append([
                customer_id,
                _format_segment_label(assigned_segment),
            ])

        if allocation_rows:
            lines.extend(_build_markdown_table(
                ["Customer ID", "Assigned Segment"],
                allocation_rows,
            ))
            lines.append("")
        else:
            lines.extend(["Customer allocation details are not available for this dataset.", ""])
    else:
        lines.extend(["Customer allocation details are not available for this dataset.", ""])

    return lines


def format_anomalies_section(results: Any) -> List[str]:
    lines = ["## Anomaly Detection", ""]
    if not isinstance(results, dict) or not results.get("available"):
        reason = _clean_inline_text(results.get("reason")) if isinstance(results, dict) else ""
        msg = "Not available for this dataset."
        if reason:
            msg = f"{msg} ({reason})"
        lines.extend([msg, ""])
        return lines

    anomaly_rows = results.get("anomalies")
    if not isinstance(anomaly_rows, list):
        anomaly_rows = []

    total_tx = _to_int(results.get("total_transactions"))
    detected = _to_int(results.get("anomalies_detected"))
    if detected is None:
        detected = len(anomaly_rows)
    normal_tx = _to_int(results.get("normal_transactions"))
    if normal_tx is None and total_tx is not None:
        normal_tx = max(0, total_tx - detected)

    if total_tx is not None and total_tx > 0:
        anomaly_rate = f"{(detected / total_tx) * 100:.2f}%"
    elif total_tx == 0:
        anomaly_rate = "0.00%"
    else:
        anomaly_rate = "—"

    lines.extend(["### Anomaly Summary", ""])
    lines.extend(_build_markdown_table(
        ["Metric", "Value"],
        [
            ["Total Transactions", _format_int(total_tx)],
            ["Normal Transactions", _format_int(normal_tx)],
            ["Detected Anomalies", _format_int(detected)],
            ["Anomaly Rate", anomaly_rate],
        ],
    ))
    lines.append("")

    lines.extend(["### Detected Transaction Details", ""])
    if detected == 0 or not anomaly_rows:
        lines.extend(["No anomalous transactions were detected for this dataset.", ""])
        return lines

    detail_rows: List[List[Any]] = []
    for item in anomaly_rows:
        if not isinstance(item, dict):
            continue
        tx_id = _pick_field(item, ["Transaction_ID", "transaction_id", "TransactionID", "tx_id", "id"])
        tx_date = _pick_field(
            item,
            ["Date", "date", "Order_Date", "order_date", "Transaction_Date", "transaction_date", "Timestamp", "timestamp"],
        )
        cust_id = _pick_field(item, ["Customer_ID", "customer_id", "CustomerID", "customer"])
        product = _pick_field(item, ["Product", "product", "Product_Name", "product_name", "Item", "item"])
        category = _pick_field(item, ["Category", "category", "Product_Category", "product_category"])
        region = _pick_field(item, ["Region", "region", "Location", "location", "Territory", "territory"])
        revenue_raw = _pick_field(
            item,
            ["Revenue", "revenue", "Sales", "sales", "Total_Sales", "total_sales", "Amount", "amount", "Order_Amount"],
        )
        score_raw = _pick_field(item, ["Anomaly_Score", "anomaly_score", "Score", "score"])
        score_num = _to_float(score_raw)
        score_display = f"{score_num:.4f}" if score_num is not None else "—"

        detail_rows.append([
            tx_id,
            tx_date,
            cust_id,
            product,
            category,
            region,
            _format_currency_inr(revenue_raw),
            score_display,
        ])

    if not detail_rows:
        lines.extend(["No anomalous transactions were detected for this dataset.", ""])
    else:
        lines.extend(_build_markdown_table(
            ["Transaction ID", "Date", "Customer ID", "Product", "Category", "Region", "Revenue", "Anomaly Score"],
            detail_rows,
        ))
        lines.append("")

    return lines


def _normalize_ai_insights_markdown(raw_insights: str) -> str:
    normalized_lines: List[str] = []
    in_code_fence = False

    for line in raw_insights.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_fence = not in_code_fence
            normalized_lines.append(line)
            continue

        if not in_code_fence:
            heading_match = re.match(r"^(#{1,4})\s+(.+)$", stripped)
            if heading_match:
                level = len(heading_match.group(1))
                adjusted_level = min(6, level + 2)
                normalized_lines.append(f"{'#' * adjusted_level} {heading_match.group(2).strip()}")
                continue

        normalized_lines.append(line)

    return "\n".join(normalized_lines).strip()


def format_ai_insights_section(results: Any) -> List[str]:
    lines = ["## AI Business Insights", ""]
    if not isinstance(results, dict):
        lines.extend(["Not available for this dataset.", ""])
        return lines

    insights = str(results.get("insights") or "").strip()
    if not insights:
        lines.extend(["Not available for this dataset.", ""])
        return lines

    lines.append(_normalize_ai_insights_markdown(insights))
    lines.append("")
    return lines


# --------------------------------------------------
# GENERATE REPORT
# --------------------------------------------------

@router.post("/datasets/{dataset_id}")
def generate_report(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    dataset = get_owned_dataset_or_404(
        db,
        dataset_id,
        current_user
    )

    records = (
        db.query(AnalysisResult)
        .filter(
            AnalysisResult.dataset_id == dataset_id
        )
        .order_by(AnalysisResult.created_at.desc())
        .limit(100)
        .all()
    )

    if not records:
        raise HTTPException(
            status_code=400,
            detail="Generate analytics before creating a report."
        )

    latest = {}

    for record in records:
        analysis_type = record.analysis_type

        if analysis_type.startswith("forecast_"):
            latest.setdefault("forecast", record.results)

        elif analysis_type == "segmentation":
            latest.setdefault("segmentation", record.results)

        elif analysis_type.startswith("anomaly_detection_"):
            latest.setdefault("anomalies", record.results)

        elif analysis_type == "ai_insights":
            latest.setdefault("ai_insights", record.results)

    sections = [
        "# ANVAYA — Business Intelligence Report",
        "",
        f"**Dataset:** {_clean_inline_text(dataset.filename)}",
        f"**Dataset ID:** {dataset.id}",
        f"**Total rows:** {dataset.row_count}",
        f"**Total columns:** {dataset.column_count}",
        f"**Report generated:** {records[0].created_at}",
        "",
        "---",
        "",
        "## Executive Summary",
        "",
        "This report consolidates the available analytics and "
        "AI-generated insights for the selected business dataset.",
        ""
    ]

    sections.extend(format_forecast_section(latest.get("forecast")))
    sections.extend(format_segmentation_section(latest.get("segmentation")))
    sections.extend(format_anomalies_section(latest.get("anomalies")))
    sections.extend(format_ai_insights_section(latest.get("ai_insights")))

    sections.extend([
        "---",
        "",
        "## Report Notes",
        "",
        "- Forecasts are model-generated estimates, not guarantees.",
        "- Customer segments are based on the available dataset.",
        "- Anomaly detection identifies potentially unusual records.",
        "- AI insights are generated from saved analytics results.",
        "",
        "*Generated by ANVAYA Business Intelligence Platform.*"
    ])

    content = "\n".join(sections)

    report = Report(
        dataset_id=dataset_id,
        title=f"Business Intelligence Report - {dataset.filename}",
        content=content
    )

    try:
        db.add(report)
        db.commit()
        db.refresh(report)
        logger.info(
            "Report generated report_id=%s dataset_id=%s user_id=%s",
            report.id,
            dataset_id,
            current_user.id,
        )

    except Exception as error:
        db.rollback()
        logger.error(
            "Report creation failed dataset_id=%s error_type=%s",
            dataset_id,
            type(error).__name__,
        )
        raise HTTPException(
            status_code=500,
            detail="Could not save the business report."
        )

    return {
        "status": "success",
        "message": "Business report generated successfully.",
        "report_id": report.id,
        "dataset_id": dataset_id,
        "title": report.title,
        "content": report.content,
        "created_at": report.created_at
    }


# --------------------------------------------------
# LIST REPORTS FOR A DATASET
# --------------------------------------------------

@router.get("/datasets/{dataset_id}")
def list_reports(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_owned_dataset_or_404(
        db,
        dataset_id,
        current_user
    )

    reports = (
        db.query(Report)
        .filter(
            Report.dataset_id == dataset_id
        )
        .order_by(Report.created_at.desc())
        .all()
    )

    return {
        "dataset_id": dataset_id,
        "total": len(reports),
        "reports": [
            {
                "id": report.id,
                "title": report.title,
                "created_at": report.created_at
            }
            for report in reports
        ]
    }


# --------------------------------------------------
# GET SINGLE REPORT
# --------------------------------------------------

@router.get("/{report_id}")
def get_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    report = (
        db.query(Report)
        .filter(Report.id == report_id)
        .first()
    )

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    get_owned_dataset_or_404(
        db,
        report.dataset_id,
        current_user
    )

    return {
        "id": report.id,
        "dataset_id": report.dataset_id,
        "title": report.title,
        "content": report.content,
        "created_at": report.created_at
    }


# --------------------------------------------------
# DOWNLOAD REPORT
# --------------------------------------------------

@router.get("/{report_id}/download")
def download_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    report = (
        db.query(Report)
        .filter(Report.id == report_id)
        .first()
    )

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    get_owned_dataset_or_404(
        db,
        report.dataset_id,
        current_user
    )

    filename = f"anvaya_report_{report.id}.md"
    logger.info(
        "Report downloaded report_id=%s dataset_id=%s user_id=%s",
        report.id,
        report.dataset_id,
        current_user.id,
    )

    return StreamingResponse(
        BytesIO(report.content.encode("utf-8")),
        media_type="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )
