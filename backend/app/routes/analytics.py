
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.logging_config import logger
from app.models import AnalysisResult, Dataset, User
from app.routes.auth import get_current_user
from app.services.authorization import get_owned_dataset_or_404

from app.services.dataset_analytics import (
    load_dataset,
    forecast_dataset,
    segment_dataset,
    detect_dataset_anomalies
)

from app.services.prediction_service import (
    forecast_sales,
    segment_customers,
    detect_anomalies
)


router = APIRouter(
    prefix="/api/analytics",
    tags=["Analytics"]
)


def get_or_create_analysis(
    db: Session,
    dataset_id: int,
    analysis_type: str,
    compute_function,
    refresh: bool = False
):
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

    result = compute_function()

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


# --------------------------------------------------
# PUBLIC STATIC DEMO ANALYTICS
# --------------------------------------------------

@router.get("/forecast")
def get_forecast(
    days: int = Query(default=7, ge=1, le=30)
):
    try:
        return forecast_sales(days)
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not generate sales forecast."
        )


@router.get("/segments")
def get_segments():
    try:
        return segment_customers()
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not generate customer segments."
        )


@router.get("/anomalies")
def get_anomalies(
    limit: int = Query(default=50, ge=1, le=500)
):
    try:
        return detect_anomalies(limit)
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not detect anomalies."
        )


# --------------------------------------------------
# AUTHENTICATED DATASET ANALYTICS
# --------------------------------------------------

@router.get("/datasets/{dataset_id}/forecast")
def dataset_forecast(
    dataset_id: int,
    days: int = Query(default=7, ge=1, le=30),
    refresh: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_owned_dataset_or_404(db, dataset_id, current_user)

    try:
        res = get_or_create_analysis(
            db,
            dataset_id,
            f"forecast_{days}_days",
            lambda: forecast_dataset(
                load_dataset(db, dataset_id),
                days
            ),
            refresh
        )
        logger.info(
            "Analytics forecast dataset_id=%s user_id=%s cached=%s",
            dataset_id,
            current_user.id,
            res.get("cached"),
        )
        return res
    except ValueError as error:
        logger.warning(
            "Analytics forecast validation error dataset_id=%s reason=%s",
            dataset_id,
            str(error),
        )
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.get("/datasets/{dataset_id}/segments")
def dataset_segments(
    dataset_id: int,
    refresh: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_owned_dataset_or_404(db, dataset_id, current_user)

    try:
        res = get_or_create_analysis(
            db,
            dataset_id,
            "segmentation",
            lambda: segment_dataset(
                load_dataset(db, dataset_id)
            ),
            refresh
        )
        logger.info(
            "Analytics segmentation dataset_id=%s user_id=%s cached=%s",
            dataset_id,
            current_user.id,
            res.get("cached"),
        )
        return res
    except ValueError as error:
        logger.warning(
            "Analytics segmentation validation error dataset_id=%s reason=%s",
            dataset_id,
            str(error),
        )
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.get("/datasets/{dataset_id}/anomalies")
def dataset_anomalies(
    dataset_id: int,
    limit: int = Query(default=50, ge=1, le=500),
    refresh: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_owned_dataset_or_404(db, dataset_id, current_user)

    try:
        res = get_or_create_analysis(
            db,
            dataset_id,
            f"anomaly_detection_{limit}",
            lambda: detect_dataset_anomalies(
                load_dataset(db, dataset_id),
                limit
            ),
            refresh
        )
        logger.info(
            "Analytics anomalies dataset_id=%s user_id=%s cached=%s",
            dataset_id,
            current_user.id,
            res.get("cached"),
        )
        return res
    except ValueError as error:
        logger.warning(
            "Analytics anomalies validation error dataset_id=%s reason=%s",
            dataset_id,
            str(error),
        )
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.get("/datasets/{dataset_id}/history")
def dataset_analysis_history(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_owned_dataset_or_404(db, dataset_id, current_user)

    records = (
        db.query(AnalysisResult)
        .filter(
            AnalysisResult.dataset_id == dataset_id
        )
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
