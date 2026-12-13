import os
import re
import time
import uuid
from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.logging_config import logger
from app.models import AnalysisResult, Dataset, Report, User
from app.routes.ai import router as ai_router
from app.routes.analytics import router as analytics_router
from app.routes.auth import get_current_user, router as auth_router
from app.routes.reports import router as reports_router

UPLOAD_DIR = Path(
    os.getenv("ANVAYA_UPLOAD_DIR")
    or (Path(__file__).resolve().parents[1] / "uploads" / "datasets")
)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="ANVAYA API", version="1.2.0")
app.include_router(analytics_router)
app.include_router(auth_router)
app.include_router(ai_router)
app.include_router(reports_router)

_default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
_raw_extra = (
    os.getenv("ANVAYA_CORS_ORIGINS")
    or os.getenv("CORS_ORIGINS")
    or ""
)
_extra_origins = [
    origin.strip()
    for origin in _raw_extra.split(",")
    if origin.strip() and origin.strip() != "*"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(_default_origins + _extra_origins)),
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Content-Disposition"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    request_id = uuid.uuid4().hex[:8]
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 1)

    response.headers.setdefault("X-Request-ID", request_id)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault(
        "Referrer-Policy", "strict-origin-when-cross-origin"
    )
    response.headers.setdefault(
        "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
    )

    log_msg = (
        f"request_id={request_id} method={request.method} "
        f"path={request.url.path} status={response.status_code} "
        f"duration_ms={duration_ms}"
    )
    if response.status_code >= 500:
        logger.error(log_msg)
    elif response.status_code >= 400:
        logger.warning(log_msg)
    else:
        logger.info(log_msg)

    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled server error path=%s error_type=%s",
        request.url.path,
        type(exc).__name__,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal error occurred."},
    )


MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def sanitize_filename(filename: str) -> str:
    if not filename:
        raise HTTPException(status_code=400, detail="Upload a CSV file.")

    # Normalize Windows/POSIX separators before taking basename
    cleaned = Path(filename.replace("\\", "/")).name
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", cleaned).strip()

    if not cleaned or cleaned.startswith(".") and cleaned.lower() == ".csv":
        raise HTTPException(status_code=400, detail="Invalid CSV filename.")

    if not cleaned.lower().endswith(".csv") or len(cleaned) <= 4:
        raise HTTPException(status_code=400, detail="Upload a CSV file.")

    return cleaned[:200]


def resolve_safe_upload_path(dataset_id: int) -> Path:
    upload_root = UPLOAD_DIR.resolve()
    target = (upload_root / f"dataset_{int(dataset_id)}.csv").resolve()
    if not target.is_relative_to(upload_root):
        raise HTTPException(status_code=400, detail="Invalid dataset storage path.")
    return target


def read_csv(contents):
    if b"\x00" in contents:
        raise HTTPException(
            status_code=400,
            detail="Invalid CSV file: binary null bytes are not allowed.",
        )

    try:
        df = pd.read_csv(BytesIO(contents))
        if df.empty or len(df.columns) == 0:
            raise ValueError("Dataset is empty.")
        return df
    except ValueError as error:
        if "empty" in str(error).lower():
            raise HTTPException(status_code=400, detail="Dataset is empty.")
        raise HTTPException(status_code=400, detail="Invalid CSV dataset.")
    except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError):
        raise HTTPException(
            status_code=400,
            detail="Malformed or unsupported CSV encoding. Upload a valid UTF-8 CSV file.",
        )
    except Exception:
        raise HTTPException(status_code=400, detail="Could not parse CSV file.")


def validate_file(file):
    return sanitize_filename(getattr(file, "filename", ""))


async def get_file_contents(file):
    contents = await file.read(MAX_UPLOAD_BYTES + 1)

    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail="Maximum file size is 10 MB."
        )

    return contents


def save_dataset(db, filename, rows, columns, contents, user_id):
    safe_name = sanitize_filename(filename)
    dataset = Dataset(
        user_id=user_id,
        filename=safe_name,
        row_count=rows,
        column_count=columns,
        status="uploaded"
    )

    file_path = None
    try:
        db.add(dataset)
        db.commit()
        db.refresh(dataset)

        file_path = resolve_safe_upload_path(dataset.id)
        file_path.write_bytes(contents)

        dataset.file_path = str(file_path)
        dataset.status = "ready"

        db.commit()
        db.refresh(dataset)

        return dataset

    except Exception:
        db.rollback()

        if file_path is not None and file_path.exists():
            file_path.unlink()

        if dataset.id is not None:
            db.query(Dataset).filter(
                Dataset.id == dataset.id
            ).delete()
            db.commit()

        raise HTTPException(
            status_code=500,
            detail="Could not save uploaded dataset."
        )



@app.get("/")
def home():
    return {"message": "Welcome to ANVAYA", "status": "running"}


@app.get("/api/health")
def health():
    return {"status": "healthy", "application": "ANVAYA"}


@app.get("/api/health/ready")
def readiness(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as error:
        logger.error(
            "Readiness check failed: database unavailable error_type=%s",
            type(error).__name__,
        )
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "application": "ANVAYA",
                "database": "unavailable",
            },
        )
    return {
        "status": "ready",
        "application": "ANVAYA",
        "database": "connected",
    }


@app.post("/api/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    safe_filename = validate_file(file)
    contents = await get_file_contents(file)
    df = read_csv(contents)

    numeric_df = df.select_dtypes(include="number")

    summary = numeric_df.describe().round(2)
    summary = summary.astype(object).where(pd.notna(summary), None)

    def aggregate(group_column):
        if group_column not in df.columns or "Revenue" not in df.columns:
            return []

        grouped = (
            df.groupby(group_column, dropna=False)["Revenue"]
            .sum()
            .reset_index()
        )

        return [
            {
                "name": str(row[group_column]),
                "revenue": float(row["Revenue"])
            }
            for _, row in grouped.iterrows()
        ]

    head_df = df.head(10)
    preview_df = head_df.astype(object).where(pd.notna(head_df), None)

    dataset = save_dataset(
        db,
        safe_filename,
        len(df),
        len(df.columns),
        contents,
        user_id=current_user.id
    )
    logger.info(
        "Dataset uploaded dataset_id=%s user_id=%s rows=%s cols=%s",
        dataset.id,
        current_user.id,
        len(df),
        len(df.columns),
    )

    return {
        "dataset_id": dataset.id,
        "filename": safe_filename,
        "rows": int(len(df)),
        "columns_count": int(len(df.columns)),
        "column_names": list(df.columns),
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "preview": preview_df.to_dict(orient="records"),
        "numeric_summary": summary.to_dict(),
        "revenue_by_region": aggregate("Region"),
        "revenue_by_category": aggregate("Category")
    }

def apply_dataset_cleaning(df: pd.DataFrame) -> pd.DataFrame:
    df = df.drop_duplicates().copy()

    for column in df.select_dtypes(include="number").columns:
        median = df[column].median()
        if pd.notna(median):
            df[column] = df[column].fillna(median)

    for column in df.select_dtypes(
        include=["object", "category"]
    ).columns:
        mode = df[column].mode()
        fill_value = mode.iloc[0] if not mode.empty else "Unknown"
        df[column] = df[column].fillna(fill_value)

    return df

@app.post("/api/clean")
async def clean_dataset(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    safe_filename = validate_file(file)
    contents = await get_file_contents(file)
    df = read_csv(contents)

    original_rows = len(df)
    original_missing = int(df.isna().sum().sum())
    original_duplicates = int(df.duplicated().sum())

    # Apply the shared cleaning pipeline.
    df = apply_dataset_cleaning(df)

    remaining_missing = int(df.isna().sum().sum())

    head_df = df.head(10)
    preview = head_df.astype(object).where(pd.notna(head_df), None)

    return {
        "filename": safe_filename,
        "original_rows": int(original_rows),
        "cleaned_rows": int(len(df)),
        "duplicates_removed": int(original_duplicates),
        "missing_values_before": original_missing,
        "missing_values_after": remaining_missing,
        "rows_removed": int(original_rows - len(df)),
        "cleaned_preview": preview.to_dict(orient="records")
    }


@app.post("/api/clean/download")
async def download_cleaned_dataset(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    safe_filename = validate_file(file)
    contents = await get_file_contents(file)
    df = read_csv(contents)

    # Use exactly the same cleaning pipeline.
    df = apply_dataset_cleaning(df)

    # Generate the cleaned CSV in memory.
    csv_buffer = BytesIO()
    df.to_csv(csv_buffer, index=False)
    csv_buffer.seek(0)

    download_filename = f"{Path(safe_filename).stem}_cleaned.csv"

    return StreamingResponse(
        csv_buffer,
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{download_filename}"'
            )
        }
    )



@app.get("/api/datasets")
def list_datasets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    datasets = (
        db.query(Dataset)
        .filter(Dataset.user_id == current_user.id)
        .order_by(Dataset.created_at.desc())
        .all()
    )

    return [
        {
            "id": dataset.id,
            "filename": dataset.filename,
            "rows": dataset.row_count,
            "columns": dataset.column_count,
            "status": dataset.status,
            "created_at": dataset.created_at
        }
        for dataset in datasets
    ]


@app.delete("/api/datasets/{dataset_id}")
def delete_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    dataset = db.query(Dataset).filter(
        Dataset.id == dataset_id,
        Dataset.user_id == current_user.id
    ).first()

    if not dataset:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found."
        )

    stored_path = dataset.file_path

    try:
        db.query(Report).filter(
            Report.dataset_id == dataset_id
        ).delete(synchronize_session=False)

        db.query(AnalysisResult).filter(
            AnalysisResult.dataset_id == dataset_id
        ).delete(synchronize_session=False)

        db.delete(dataset)
        db.commit()

        if stored_path:
            candidate = Path(stored_path).resolve()
            upload_root = UPLOAD_DIR.resolve()
            if candidate.is_relative_to(upload_root) and candidate.exists():
                candidate.unlink()

        logger.info(
            "Dataset deleted dataset_id=%s user_id=%s",
            dataset_id,
            current_user.id,
        )

        return {
            "message": "Dataset deleted successfully.",
            "dataset_id": dataset_id
        }

    except SQLAlchemyError as error:
        db.rollback()
        logger.error(
            "Dataset deletion failed dataset_id=%s user_id=%s error_type=%s",
            dataset_id,
            current_user.id,
            type(error).__name__,
        )
        raise HTTPException(
            status_code=500,
            detail="Could not delete dataset."
        )
