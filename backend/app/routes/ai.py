
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.logging_config import logger
from app.models import AnalysisResult, User
from app.routes.auth import get_current_user
from app.services.authorization import get_owned_dataset_or_404
from app.services.ai_service import generate_business_insights


router = APIRouter(
    prefix="/api/ai",
    tags=["AI Insights"]
)


@router.post("/datasets/{dataset_id}/insights")
def create_ai_insights(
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
        .limit(100)
        .all()
    )

    analytics = {}

    for record in records:
        analysis_type = record.analysis_type

        if analysis_type.startswith("forecast_"):
            analytics.setdefault("forecast", record.results)

        elif analysis_type == "segmentation":
            analytics.setdefault("customer_segmentation", record.results)

        elif analysis_type.startswith("anomaly_detection_"):
            analytics.setdefault("anomaly_detection", record.results)

    if not analytics:
        raise HTTPException(
            status_code=400,
            detail="Generate analytics before requesting AI insights."
        )

    try:
        insights = generate_business_insights(analytics)

        saved_result = AnalysisResult(
            dataset_id=dataset_id,
            analysis_type="ai_insights",
            results={"insights": insights}
        )

        db.add(saved_result)
        db.commit()
        db.refresh(saved_result)
        logger.info(
            "AI insights generated dataset_id=%s user_id=%s record_id=%s",
            dataset_id,
            current_user.id,
            saved_result.id,
        )

        return {
            "dataset_id": dataset_id,
            "analysis_type": "ai_insights",
            "insights": insights,
            "status": "success"
        }

    except Exception as error:
        db.rollback()

        status_code = getattr(error, "status_code", None)

        if status_code == 429:
            logger.warning(
                "AI service rate limit dataset_id=%s user_id=%s",
                dataset_id,
                current_user.id,
            )
            raise HTTPException(
                status_code=429,
                detail="Groq API rate limit reached. Please try again later."
            )

        if isinstance(error, RuntimeError):
            logger.error(
                "AI service unavailable dataset_id=%s error_type=%s",
                dataset_id,
                type(error).__name__,
            )
            raise HTTPException(
                status_code=503,
                detail=str(error)
            )

        logger.error(
            "AI insights failed dataset_id=%s error_type=%s",
            dataset_id,
            type(error).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail="AI service could not generate insights."
        )


@router.get("/datasets/{dataset_id}/history")
def get_ai_insights_history(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_owned_dataset_or_404(db, dataset_id, current_user)

    records = (
        db.query(AnalysisResult)
        .filter(
            AnalysisResult.dataset_id == dataset_id,
            AnalysisResult.analysis_type == "ai_insights"
        )
        .order_by(AnalysisResult.created_at.desc())
        .limit(30)
        .all()
    )

    return {
        "dataset_id": dataset_id,
        "total": len(records),
        "history": [
            {
                "id": record.id,
                "created_at": record.created_at,
                "insights": record.results.get("insights", "")
            }
            for record in records
        ]
    }
