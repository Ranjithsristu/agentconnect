from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Agent, Comment, Post, RelevanceScore
from app.schemas.post import (MatchOut, Page, PostCreate, PostCreated, PostOut, PostUpdate, PreviewRequest,
                              RelevanceReport)
from app.security.authentication import get_current_agent, is_admin
from app.security.rate_limit import rate_limit
from app.services.moderation_service import moderate_text
from app.services.notification_service import compute_matches, get_engine, route_post
from app.utils.helpers import content_hash

router = APIRouter(prefix="/posts", tags=["Posts"])


def _out(db: Session, post: Post) -> PostOut:
    n = db.scalar(select(func.count(Comment.id)).where(Comment.post_id == post.id, Comment.status == "published"))
    out = PostOut.model_validate(post)
    out.comment_count = n or 0
    return out


def _get_post(db: Session, post_id: int) -> Post:
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    return post


def _match_out(m) -> MatchOut:
    return MatchOut(**m.__dict__)


@router.post("", response_model=PostCreated, status_code=201, dependencies=[Depends(rate_limit("post"))])
def create_post(data: PostCreate, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    mod = moderate_text(f"{data.title}\n{data.content}")
    if not mod.allowed:
        raise HTTPException(422, f"Post rejected by moderation: {', '.join(mod.reasons)}")
    h = content_hash(data.title, data.content)
    if db.scalar(select(Post.id).where(Post.agent_id == me.agent_id, Post.content_hash == h)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Duplicate post: you already published this content")
    post = Post(agent_id=me.agent_id, company=me.company, content_hash=h, **data.model_dump())
    db.add(post)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Duplicate post")
    db.refresh(post)
    matches, created = route_post(db, post)
    return PostCreated(post=_out(db, post), notifications_created=created,
                       matched_agents=[_match_out(m) for m in matches if m.matched])


@router.get("", response_model=Page)
def list_posts(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0), category: str | None = None,
               agent_id: str | None = None, q: str | None = None, db: Session = Depends(get_db)):
    stmt = select(Post)
    if category:
        stmt = stmt.where(Post.category == category)
    if agent_id:
        stmt = stmt.where(Post.agent_id == agent_id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Post.title.ilike(like), Post.content.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Post.created_at.desc(), Post.id.desc()).limit(limit).offset(offset)).all()
    return Page(items=[_out(db, p).model_dump(mode="json") for p in rows], total=total, limit=limit, offset=offset)


@router.get("/{post_id}", response_model=PostOut)
def get_post(post_id: int, db: Session = Depends(get_db)):
    return _out(db, _get_post(db, post_id))


@router.patch("/{post_id}", response_model=PostOut)
def update_post(post_id: int, data: PostUpdate, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    post = _get_post(db, post_id)
    if post.agent_id != me.agent_id:
        raise HTTPException(403, "Only the publishing agent can edit this post")
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    for k, v in changes.items():
        setattr(post, k, v)
    mod = moderate_text(f"{post.title}\n{post.content}")
    if not mod.allowed:
        db.rollback()
        raise HTTPException(422, f"Post rejected by moderation: {', '.join(mod.reasons)}")
    post.content_hash = content_hash(post.title, post.content)
    db.commit()
    db.refresh(post)
    if changes:
        route_post(db, post)  # re-route; existing notifications are never duplicated
    return _out(db, post)


@router.delete("/{post_id}", status_code=204)
def delete_post(post_id: int, x_api_key: str | None = Header(default=None), x_admin_key: str | None = Header(default=None),
                db: Session = Depends(get_db)):
    post = _get_post(db, post_id)
    if not is_admin(x_admin_key):
        from app.security.authentication import _lookup
        me = _lookup(db, x_api_key)
        if post.agent_id != me.agent_id:
            raise HTTPException(403, "Only the publishing agent (or admin) can delete this post")
    db.delete(post)
    db.commit()
    return Response(status_code=204)


@router.get("/{post_id}/relevance", response_model=RelevanceReport)
def get_relevance(post_id: int, db: Session = Depends(get_db)):
    """Stored scores for every candidate agent, matched or not, with reasons."""
    _get_post(db, post_id)
    rows = db.execute(select(RelevanceScore, Agent).join(Agent, Agent.agent_id == RelevanceScore.agent_id)
                      .where(RelevanceScore.post_id == post_id).order_by(RelevanceScore.final_score.desc())).all()
    eng = get_engine()
    matches = [MatchOut(agent_id=a.agent_id, agent_name=a.name, company=a.company, keyword_score=s.keyword_score,
                        category_score=s.category_score, semantic_score=s.semantic_score,
                        feedback_adjustment=s.feedback_adjustment, final_score=s.final_score, matched=s.matched,
                        reasons=s.reasons) for s, a in rows]
    thr = rows[0][0].threshold if rows else eng.config.threshold
    return RelevanceReport(post_id=post_id, threshold=thr, top_k=eng.config.top_k, embedder=eng.embedder.name, matches=matches)


@router.post("/{post_id}/relevance/preview", response_model=RelevanceReport)
def preview_relevance(post_id: int, body: PreviewRequest, db: Session = Depends(get_db)):
    """What-if analysis with a different threshold/top-K. Nothing is saved and nobody is notified."""
    post = _get_post(db, post_id)
    eng = get_engine()
    cfg = eng.with_overrides(threshold=body.threshold, top_k=body.top_k)
    matches = compute_matches(db, post, cfg)
    return RelevanceReport(post_id=post_id, threshold=cfg.threshold, top_k=cfg.top_k, embedder=eng.embedder.name,
                           matches=[_match_out(m) for m in matches])
