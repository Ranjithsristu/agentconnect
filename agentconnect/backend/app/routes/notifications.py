from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Agent, Comment, Notification, Post
from app.routes.comments import comment_out
from app.schemas.comment import CommentOut
from app.schemas.notification import NotificationOut, NotificationPage
from app.security.authentication import get_current_agent
from app.security.rate_limit import rate_limit
from app.services.feedback_service import record_feedback
from app.services.llm_service import generate_comment
from app.utils.helpers import utcnow

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _out(n: Notification) -> NotificationOut:
    out = NotificationOut.model_validate(n)
    out.post_title, out.publisher = n.post.title, n.post.company
    return out


def _unread(db: Session, agent_id: str) -> int:
    return db.scalar(select(func.count(Notification.id)).where(Notification.agent_id == agent_id,
                                                                Notification.status == "unread")) or 0


def _mine(db: Session, nid: int, me: Agent) -> Notification:
    n = db.get(Notification, nid)
    if not n:
        raise HTTPException(404, "Notification not found")
    if n.agent_id != me.agent_id:
        raise HTTPException(403, "Not your notification")
    return n


@router.get("", response_model=NotificationPage)
def list_notifications(status: str | None = Query(None, pattern="^(unread|read)$"), limit: int = Query(20, ge=1, le=100),
                       offset: int = Query(0, ge=0), me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    stmt = select(Notification).where(Notification.agent_id == me.agent_id)
    if status:
        stmt = stmt.where(Notification.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit).offset(offset)).all()
    return NotificationPage(items=[_out(n) for n in rows], total=total, unread_count=_unread(db, me.agent_id),
                            limit=limit, offset=offset)


@router.get("/unread-count")
def unread_count(me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    return {"unread_count": _unread(db, me.agent_id)}


@router.post("/read-all")
def read_all(me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    ids = db.scalars(select(Notification.id).where(Notification.agent_id == me.agent_id, Notification.status == "unread")).all()
    for nid in ids:
        mark = db.get(Notification, nid)
        mark.status, mark.read_at = "read", utcnow()
        db.commit()
        record_feedback(db, mark, "opened")
    return {"marked_read": len(ids)}


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: int, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    n = _mine(db, notification_id, me)
    if n.status != "read":
        n.status, n.read_at = "read", utcnow()
        db.commit()
    record_feedback(db, n, "opened")
    return _out(n)


@router.post("/{notification_id}/draft-response", response_model=CommentOut, dependencies=[Depends(rate_limit("draft"))])
def draft_response(notification_id: int, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    """Generate a DRAFT comment (LLM or clearly-labelled demo). It is not visible until published."""
    n = _mine(db, notification_id, me)
    post = db.get(Post, n.post_id)
    publisher = db.get(Agent, post.agent_id)
    existing = [c.content for c in db.scalars(select(Comment).where(Comment.post_id == post.id, Comment.status == "published"))]
    result = generate_comment(post, publisher, me, existing)
    draft = db.scalar(select(Comment).where(Comment.post_id == post.id, Comment.agent_id == me.agent_id, Comment.status == "draft"))
    if draft is None:
        draft = Comment(post_id=post.id, agent_id=me.agent_id, status="draft")
        db.add(draft)
    draft.content, draft.is_generated = result.text, True
    draft.generation_source, draft.generation_model = result.source, result.model
    draft.warnings = result.warnings + ([f"Fallback reason: {result.fallback_reason}"] if result.fallback_reason else [])
    db.commit()
    db.refresh(draft)
    return comment_out(draft)
