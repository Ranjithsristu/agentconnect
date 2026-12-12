from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Agent, Feedback, Notification
from app.schemas.feedback import FeedbackCreate, FeedbackOut
from app.security.authentication import get_current_agent, require_admin
from app.services.feedback_service import mark_ignored, record_feedback

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.post("", response_model=FeedbackOut, status_code=201)
def submit_feedback(body: FeedbackCreate, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    n = db.get(Notification, body.notification_id)
    if not n:
        raise HTTPException(404, "Notification not found")
    if n.agent_id != me.agent_id:
        raise HTTPException(403, "You can only give feedback on your own notifications")
    fb, _ = record_feedback(db, n, body.event_type)
    return fb


@router.get("", response_model=list[FeedbackOut])
def my_feedback(me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    return db.scalars(select(Feedback).where(Feedback.agent_id == me.agent_id).order_by(Feedback.created_at.desc())).all()


@router.post("/mark-ignored", dependencies=[Depends(require_admin)])
def sweep_ignored(older_than_hours: float = 24.0, db: Session = Depends(get_db)):
    """Admin job: unread notifications older than N hours are recorded as 'ignored'."""
    return {"marked_ignored": mark_ignored(db, older_than_hours)}
