from fastapi import Depends
from sqlalchemy.orm import Session
from app.models.analysis import AnalysisResult
from datetime import datetime, timezone

from app.database import get_db

from app.services.dataset_analytics import (
    load_dataset,
    forecast_dataset,
    segment_dataset,
    detect_dataset_anomalies
)
from fastapi import APIRouter, HTTPException, Query

from app.services.prediction_service import (
    forecast_sales,
    segment_customers,
    detect_anomalies
)


def get_or_create_analysis(
    db,
    dataset_id,
    analysis_type,
    compute_function,
    refresh=False
):
    # Reuse the latest saved result unless refresh is requested
    existing = (
        db.query(AnalysisResult)
        .filter(
            AnalysisResult.dataset_id == dataset_id,
            AnalysisResult.analysis_type == analysis_type
        )
        .order_by(AnalysisResult.created_at.desc())
        .first()
    )

    if existing and not refresh:
        return {
            "dataset_id": dataset_id,
            "analysis_type": analysis_type,
            **existing.results,
            "cached": True
        }

    # Generate fresh analysis
    result = compute_function()

    # Save the result in PostgreSQL
    record = AnalysisResult(
        dataset_id=dataset_id,
        analysis_type=analysis_type,
        results=result
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "dataset_id": dataset_id,
        "analysis_type": analysis_type,
        **result,
        "cached": False
    }


router = APIRouter(
    prefix="/api/analytics",
    tags=["Analytics"]
)


@router.get("/forecast")
def get_forecast(
    days: int = Query(default=7, ge=1, le=30)
):
    try:
        return forecast_sales(days)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/segments")
def get_segments():
    try:
        return segment_customers()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/anomalies")
def get_anomalies(
    limit: int = Query(default=50, ge=1, le=500)
):
    try:
        return detect_anomalies(limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



@router.get("/datasets/{dataset_id}/forecast")
def dataset_forecast(
    dataset_id: int,
    days: int = Query(default=7, ge=1, le=30),
    refresh: bool = False,
    db: Session = Depends(get_db)
):
    try:
        return get_or_create_analysis(
            db,
            dataset_id,
            f"forecast_{days}_days",
            lambda: forecast_dataset(
                load_dataset(db, dataset_id), days
            ),
            refresh
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/datasets/{dataset_id}/segments")
def dataset_segments(
    dataset_id: int,
    refresh: bool = False,
    db: Session = Depends(get_db)
):
    try:
        return get_or_create_analysis(
            db,
            dataset_id,
            "segmentation",
            lambda: segment_dataset(
                load_dataset(db, dataset_id)
            ),
            refresh
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/datasets/{dataset_id}/anomalies")
def dataset_anomalies(
    dataset_id: int,
    limit: int = Query(default=50, ge=1, le=500),
    refresh: bool = False,
    db: Session = Depends(get_db)
):
    try:
        return get_or_create_analysis(
            db,
            dataset_id,
            f"anomaly_detection_{limit}",
            lambda: detect_dataset_anomalies(
                load_dataset(db, dataset_id), limit
            ),
            refresh
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/datasets/{dataset_id}/history")
def dataset_analysis_history(
    dataset_id: int,
    db: Session = Depends(get_db)
):
    from app.models import Dataset

    dataset = db.query(Dataset).filter(
        Dataset.id == dataset_id
    ).first()

    if not dataset:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found."
        )

    records = (
        db.query(AnalysisResult)
        .filter(AnalysisResult.dataset_id == dataset_id)
        .order_by(AnalysisResult.created_at.desc())
        .limit(50)
        .all()
    )

    return {
        "dataset_id": dataset_id,
        "total_saved_analyses": len(records),
        "history": [
            {
                "id": item.id,
                "analysis_type": item.analysis_type,
                "created_at": item.created_at,
                "results": item.results
            }
            for item in records
        ]
    }
