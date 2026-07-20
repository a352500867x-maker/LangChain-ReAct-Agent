from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.db.models import Feedback
from app.repositories.operations import OperationsRepository
from app.schemas import FeedbackCreate

router = APIRouter(prefix="/feedback", tags=["反馈"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_feedback(payload: FeedbackCreate, db: DbSession, user: CurrentUser) -> dict[str, str]:
    operations = OperationsRepository(db)
    run = operations.get_run(payload.run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="执行记录不存在")
    feedback = Feedback(
        run_id=payload.run_id,
        user_id=user.id,
        rating=payload.rating,
        comment=payload.comment,
    )
    operations.add_feedback(feedback)
    return {"id": feedback.id, "status": "recorded"}
