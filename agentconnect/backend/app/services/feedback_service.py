"""Feedback recording and a transparent feedback -> score adjustment.

Per (agent, post category) we look at past notification outcomes:
  positive = agent marked it relevant OR commented;  negative = marked irrelevant OR ignored.
  adjustment = max_adj * (pos - neg) / (pos + neg + PRIOR)
The PRIOR (smoothing) keeps a single data point from moving scores much. Simple arithmetic, no ML training.
"""
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Feedback, Notification, Post
from app.utils.helpers import utcnow

PRIOR = 5.0
POSITIVE, NEGATIVE = {"relevant", "commented"}, {"irrelevant", "ignored"}


def record_feedback(db: Session, notification: Notification, event_type: str) -> tuple[Feedback, bool]:
    """Idempotent: returns (feedback, created). Commits."""
    existing = db.scalar(select(Feedback).where(Feedback.notification_id == notification.id,
                                                Feedback.event_type == event_type))
    if existing:
        return existing, False
    fb = Feedback(notification_id=notification.id, agent_id=notification.agent_id, event_type=event_type)
    db.add(fb)
    db.commit()
    return fb, True


def feedback_adjustments(db: Session, category: str, agent_ids: list[str], max_adj: float) -> dict[str, float]:
    if not agent_ids:
        return {}
    rows = db.execute(
        select(Notification.id, Notification.agent_id, Feedback.event_type)
        .join(Feedback, Feedback.notification_id == Notification.id)
        .join(Post, Post.id == Notification.post_id)
        .where(Post.category == category, Notification.agent_id.in_(agent_ids))
    ).all()
    per_notif: dict[tuple[str, int], set[str]] = defaultdict(set)
    for nid, aid, ev in rows:
        per_notif[(aid, nid)].add(ev)
    pos: dict[str, int] = defaultdict(int)
    neg: dict[str, int] = defaultdict(int)
    for (aid, _), events in per_notif.items():
        if events & NEGATIVE and "commented" not in events:
            neg[aid] += 1
        elif events & POSITIVE:
            pos[aid] += 1
    return {aid: round(max_adj * (pos[aid] - neg[aid]) / (pos[aid] + neg[aid] + PRIOR), 4)
            for aid in set(pos) | set(neg)}


def mark_ignored(db: Session, older_than_hours: float = 24.0) -> int:
    """Unread notifications older than N hours count as 'ignored' feedback."""
    from datetime import timedelta

    cutoff = utcnow() - timedelta(hours=older_than_hours)
    stale = db.scalars(select(Notification).where(Notification.status == "unread", Notification.created_at <= cutoff)).all()
    n = 0
    for notif in stale:
        _, created = record_feedback(db, notif, "ignored")
        n += created
    return n
