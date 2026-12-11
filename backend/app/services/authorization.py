from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Dataset


def get_owned_dataset_or_404(
    db: Session,
    dataset_id: int,
    current_user
):
    dataset = (
        db.query(Dataset)
        .filter(
            Dataset.id == dataset_id,
            Dataset.user_id == current_user.id
        )
        .first()
    )

    if not dataset:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found"
        )

    return dataset