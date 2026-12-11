
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from io import BytesIO
import pandas as pd

app = FastAPI(title="ANVAYA API", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a CSV file.")

@app.get("/")
def home():
    return {"message": "Welcome to ANVAYA", "status": "running"}

@app.get("/api/health")
def health():
    return {"status": "healthy", "application": "ANVAYA"}

@app.post("/api/upload")
async def upload_dataset(file: UploadFile = File(...)):
    validate_file(file)
    contents = await file.read()

    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Maximum file size is 10 MB.")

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

    preview_df = df.head(10).astype(object).where(pd.notna(df.head(10)), None)

    return {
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
    contents = await file.read()

    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Maximum file size is 10 MB.")

    df = read_csv(contents)

    original_rows = len(df)
    original_missing = int(df.isna().sum().sum())
    original_duplicates = int(df.duplicated().sum())

    # Remove fully duplicated rows
    df = df.drop_duplicates().copy()

    # Fill numeric missing values with column median
    for column in df.select_dtypes(include="number").columns:
        median = df[column].median()
        if pd.notna(median):
            df[column] = df[column].fillna(median)

    # Fill categorical/text missing values with the most frequent value
    for column in df.select_dtypes(include=["object", "category"]).columns:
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
