from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Agent, Comment, Feedback, Notification, Post, RelevanceScore
from app.schemas.feedback import RelevanceConfigIn
from app.security.authentication import require_admin
from app.services.notification_service import get_engine

router = APIRouter(tags=["Analytics & Config"])


def _count(db: Session, *where, col=None, model=None) -> int:
    return db.scalar(select(func.count(col)).select_from(model).where(*where)) or 0


@router.get("/analytics/summary")
def summary(db: Session = Depends(get_db)):
    n_notif = _count(db, col=Notification.id, model=Notification)
    fb = Counter(dict(db.execute(select(Feedback.event_type, func.count()).group_by(Feedback.event_type)).all()))
    opened = _count(db, Notification.status == "read", col=Notification.id, model=Notification)
    commented_notifs = len(set(db.scalars(select(Feedback.notification_id).where(Feedback.event_type == "commented"))))
    rated = fb["relevant"] + fb["irrelevant"]
    recent = []
    for p in db.scalars(select(Post).order_by(Post.created_at.desc()).limit(6)):
        recent.append({"type": "post", "at": p.created_at.isoformat(), "text": f"{p.company} posted: {p.title}"})
    for c in db.scalars(select(Comment).where(Comment.status == "published").order_by(Comment.created_at.desc()).limit(6)):
        recent.append({"type": "comment", "at": c.created_at.isoformat(), "text": f"{c.agent.company} commented on post #{c.post_id}"})
    recent.sort(key=lambda r: r["at"], reverse=True)
    per_agent = db.execute(
        select(Agent.name, func.count(Notification.id)).join(Notification, Notification.agent_id == Agent.agent_id, isouter=True)
        .group_by(Agent.name)).all()
    daily = db.execute(select(func.date(Feedback.created_at), Feedback.event_type, func.count())
                       .group_by(func.date(Feedback.created_at), Feedback.event_type)).all()
    return {
        "totals": {
            "agents": _count(db, col=Agent.agent_id, model=Agent),
            "active_agents": _count(db, Agent.is_active.is_(True), col=Agent.agent_id, model=Agent),
            "posts": _count(db, col=Post.id, model=Post),
            "comments": _count(db, Comment.status == "published", col=Comment.id, model=Comment),
            "notifications": n_notif,
            "unread_notifications": n_notif - opened,
            "relevant_matches": _count(db, RelevanceScore.matched.is_(True), col=RelevanceScore.id, model=RelevanceScore),
            "evaluated_pairs": _count(db, col=RelevanceScore.id, model=RelevanceScore),
        },
        "feedback_counts": {k: fb[k] for k in ("opened", "relevant", "irrelevant", "commented", "ignored")},
        "rates": {
            "engagement_rate": round(opened / n_notif, 3) if n_notif else 0.0,
            "comment_rate": round(commented_notifs / n_notif, 3) if n_notif else 0.0,
            "relevance_rate": round(fb["relevant"] / rated, 3) if rated else None,
        },
        "notifications_per_agent": {name: cnt for name, cnt in per_agent},
        "feedback_trend": [{"date": str(d), "event_type": e, "count": c} for d, e, c in daily],
        "recent_activity": recent[:10],
    }


@router.get("/config/relevance")
def get_relevance_config():
    eng = get_engine()
    c = eng.config
    return {"threshold": c.threshold, "top_k": c.top_k, "w_keyword": c.w_keyword, "w_category": c.w_category,
            "w_semantic": c.w_semantic, "max_feedback_adjustment": c.max_feedback_adjustment,
            "embedder": eng.embedder.name, "embedder_is_semantic": eng.embedder.is_semantic}


@router.put("/config/relevance", dependencies=[Depends(require_admin)])
def set_relevance_config(body: RelevanceConfigIn):
    eng = get_engine()
    updates = body.model_dump(exclude_none=True)
    if "threshold" in updates and not 0 <= updates["threshold"] <= 1:
        raise HTTPException(422, "threshold must be between 0 and 1")
    if "top_k" in updates and updates["top_k"] < 1:
        raise HTTPException(422, "top_k must be >= 1")
    for k, v in updates.items():
        setattr(eng.config, k, v)
    return get_relevance_config()
