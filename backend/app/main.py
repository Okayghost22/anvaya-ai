from app.routes.auth import get_current_user
from app.models import User
from app.routes.analytics import router as analytics_router
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from app.routes.reports import router as reports_router
from sqlalchemy.orm import Session
from app.routes.auth import router as auth_router
from sqlalchemy.exc import SQLAlchemyError
from io import BytesIO
import pandas as pd
from pathlib import Path
from app.routes.ai import router as ai_router

from app.database import get_db
from app.models import Dataset, AnalysisResult, Report

UPLOAD_DIR = Path(__file__).resolve().parents[1] / "uploads" / "datasets"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="ANVAYA API", version="1.2.0")
app.include_router(analytics_router)
app.include_router(auth_router)
app.include_router(ai_router)
app.include_router(reports_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


def read_csv(contents):
    try:
        df = pd.read_csv(BytesIO(contents))
        if df.empty or len(df.columns) == 0:
            raise ValueError("Dataset is empty.")
        return df
    except Exception as error:
        raise HTTPException(status_code=400, detail=str(error))


def validate_file(file):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a CSV file.")


async def get_file_contents(file):
    contents = await file.read(10 * 1024 * 1024 + 1)

    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="Maximum file size is 10 MB."
        )

    return contents



def save_dataset(db, filename, rows, columns, contents, user_id):
    dataset = Dataset(
        user_id=user_id,
        filename=filename,
        row_count=rows,
        column_count=columns,
        status="uploaded"
    )

    try:
        db.add(dataset)
        db.commit()
        db.refresh(dataset)

        file_path = UPLOAD_DIR / f"dataset_{dataset.id}.csv"
        file_path.write_bytes(contents)

        dataset.file_path = str(file_path.resolve())
        dataset.status = "ready"

        db.commit()
        db.refresh(dataset)

        return dataset

    except Exception:
        db.rollback()

        if "file_path" in locals() and file_path.exists():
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


@app.post("/api/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    validate_file(file)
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

    preview_df = df.head(10).astype(object).where(
        pd.notna(df.head(10)), None
    )

    dataset = save_dataset(
        db,
        file.filename,
        len(df),
        len(df.columns),
        contents,
        user_id=current_user.id
    )

    return {
        "dataset_id": dataset.id,
        "filename": file.filename,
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


@app.post("/api/clean")
async def clean_dataset(file: UploadFile = File(...)):
    validate_file(file)
    contents = await get_file_contents(file)
    df = read_csv(contents)

    original_rows = len(df)
    original_missing = int(df.isna().sum().sum())
    original_duplicates = int(df.duplicated().sum())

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

    remaining_missing = int(df.isna().sum().sum())

    preview = df.head(10).astype(object).where(
        pd.notna(df.head(10)), None
    )

    return {
        "filename": file.filename,
        "original_rows": int(original_rows),
        "cleaned_rows": int(len(df)),
        "duplicates_removed": int(original_duplicates),
        "missing_values_before": original_missing,
        "missing_values_after": remaining_missing,
        "rows_removed": int(original_rows - len(df)),
        "cleaned_preview": preview.to_dict(orient="records")
    }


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

    try:
        db.query(Report).filter(
            Report.dataset_id == dataset_id
        ).delete(synchronize_session=False)

        db.query(AnalysisResult).filter(
            AnalysisResult.dataset_id == dataset_id
        ).delete(synchronize_session=False)

        db.delete(dataset)
        db.commit()

        return {
            "message": "Dataset deleted successfully.",
            "dataset_id": dataset_id
        }

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not delete dataset."
        )
