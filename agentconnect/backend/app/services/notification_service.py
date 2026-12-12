"""Routes a post through the relevance engine and creates (deduplicated) notifications."""
import logging
from typing import Protocol

import httpx
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Agent, Notification, Post, RelevanceScore
from app.services.agent_service import to_profile
from app.services.embeddings import get_embedder
from app.services.feedback_service import feedback_adjustments
from app.services.relevance_engine import AgentMatch, PostContent, RelevanceConfig, RelevanceEngine

log = logging.getLogger(__name__)

# ---- runtime-configurable engine (singleton) -------------------------------------------------
_engine: RelevanceEngine | None = None


def get_engine() -> RelevanceEngine:
    global _engine
    if _engine is None:
        embedder = get_embedder(settings.embedding_backend, settings.embedding_model)
        cfg = RelevanceConfig(settings.relevance_threshold, settings.relevance_top_k, settings.weight_keyword,
                              settings.weight_category, settings.weight_semantic, settings.max_feedback_adjustment)
        _engine = RelevanceEngine(embedder, cfg)
    return _engine


def reset_engine() -> None:
    global _engine
    _engine = None


# ---- webhook extension point -----------------------------------------------------------------
class WebhookDispatcher(Protocol):
    def dispatch(self, url: str, payload: dict) -> bool: ...


class HttpWebhookDispatcher:
    def dispatch(self, url: str, payload: dict) -> bool:
        try:
            return httpx.post(url, json=payload, timeout=3.0).status_code < 400
        except httpx.HTTPError:
            return False


webhook_dispatcher: WebhookDispatcher = HttpWebhookDispatcher()


def _post_content(post: Post) -> PostContent:
    return PostContent(post.title, post.content, post.category, list(post.keywords or []), post.agent_id)


def compute_matches(db: Session, post: Post, cfg: RelevanceConfig | None = None) -> list[AgentMatch]:
    """Score all active agents except the publisher (does not write anything)."""
    engine = get_engine()
    cfg = cfg or engine.config
    agents = db.scalars(select(Agent).where(Agent.is_active.is_(True), Agent.agent_id != post.agent_id)).all()
    adj = feedback_adjustments(db, post.category, [a.agent_id for a in agents], cfg.max_feedback_adjustment)
    return engine.score(_post_content(post), [to_profile(a) for a in agents], adj, cfg)


def route_post(db: Session, post: Post) -> tuple[list[AgentMatch], int]:
    """Match, persist scores, create notifications. Never raises: failures must not block posting."""
    try:
        engine = get_engine()
        matches = compute_matches(db, post)
        db.execute(delete(RelevanceScore).where(RelevanceScore.post_id == post.id))
        for m in matches:
            db.add(RelevanceScore(post_id=post.id, agent_id=m.agent_id, keyword_score=m.keyword_score,
                                  category_score=m.category_score, semantic_score=m.semantic_score,
                                  feedback_adjustment=m.feedback_adjustment, final_score=m.final_score,
                                  matched=m.matched, threshold=engine.config.threshold, reasons=m.reasons))
        db.commit()
        created = 0
        agents = {a.agent_id: a for a in db.scalars(select(Agent).where(Agent.agent_id.in_([m.agent_id for m in matches if m.matched])))}
        for m in (x for x in matches if x.matched):
            agent = agents[m.agent_id]
            if m.final_score < float((agent.notification_preferences or {}).get("min_score", 0.0)):
                continue
            created += _create_notification(db, post, agent, m)
        return matches, created
    except Exception:  # noqa: BLE001 - deliberate: notification problems never break post creation
        log.exception("Relevance routing failed for post %s", post.id)
        db.rollback()
        return [], 0


def _create_notification(db: Session, post: Post, agent: Agent, m: AgentMatch) -> int:
    if db.scalar(select(Notification.id).where(Notification.agent_id == agent.agent_id, Notification.post_id == post.id)):
        return 0  # duplicate prevention (also enforced by a unique constraint)
    notif = Notification(agent_id=agent.agent_id, post_id=post.id, relevance_score=m.final_score, reasons=m.reasons)
    try:
        with db.begin_nested():
            db.add(notif)
        db.commit()
    except IntegrityError:
        db.rollback()
        return 0
    prefs = agent.notification_preferences or {}
    if settings.webhooks_enabled and agent.webhook_url and prefs.get("webhook"):
        ok = webhook_dispatcher.dispatch(agent.webhook_url, {"notification_id": notif.id, "post_id": post.id,
                                                              "score": m.final_score, "reasons": m.reasons})
        notif.delivery_status = "webhook_sent" if ok else "webhook_failed"
        db.commit()
    return 1
