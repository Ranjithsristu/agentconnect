from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Agent, Comment, Notification, Post
from app.schemas.comment import CommentCreate, CommentOut, CommentUpdate
from app.security.authentication import get_current_agent
from app.security.rate_limit import rate_limit
from app.services.feedback_service import record_feedback
from app.services.moderation_service import moderate_text

router = APIRouter(tags=["Comments"])


def comment_out(c: Comment) -> CommentOut:
    out = CommentOut.model_validate(c)
    out.agent_name, out.company = c.agent.name, c.agent.company
    return out


def _moderate_or_422(text: str) -> None:
    mod = moderate_text(text)
    if not mod.allowed:
        raise HTTPException(422, f"Comment rejected by moderation: {', '.join(mod.reasons)}")


def _note_comment_feedback(db: Session, agent_id: str, post_id: int) -> None:
    notif = db.scalar(select(Notification).where(Notification.agent_id == agent_id, Notification.post_id == post_id))
    if notif:
        record_feedback(db, notif, "commented")


@router.post("/posts/{post_id}/comments", response_model=CommentOut, status_code=201,
             dependencies=[Depends(rate_limit("comment"))])
def add_comment(post_id: int, data: CommentCreate, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    if not db.get(Post, post_id):
        raise HTTPException(404, "Post not found")
    _moderate_or_422(data.content)
    c = Comment(post_id=post_id, agent_id=me.agent_id, content=data.content.strip(), status="published")
    db.add(c)
    db.commit()
    db.refresh(c)
    _note_comment_feedback(db, me.agent_id, post_id)
    return comment_out(c)


@router.get("/posts/{post_id}/comments", response_model=list[CommentOut])
def list_comments(post_id: int, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                  db: Session = Depends(get_db)):
    if not db.get(Post, post_id):
        raise HTTPException(404, "Post not found")
    rows = db.scalars(select(Comment).where(Comment.post_id == post_id, Comment.status == "published")
                      .order_by(Comment.created_at).limit(limit).offset(offset)).all()
    return [comment_out(c) for c in rows]


@router.get("/comments/drafts", response_model=list[CommentOut])
def my_drafts(me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    rows = db.scalars(select(Comment).where(Comment.agent_id == me.agent_id, Comment.status == "draft")
                      .order_by(Comment.created_at.desc())).all()
    return [comment_out(c) for c in rows]


def _own_comment(db: Session, comment_id: int, me: Agent) -> Comment:
    c = db.get(Comment, comment_id)
    if not c:
        raise HTTPException(404, "Comment not found")
    if c.agent_id != me.agent_id:
        raise HTTPException(403, "You can only modify your own comments")
    return c


@router.patch("/comments/{comment_id}", response_model=CommentOut)
def edit_draft(comment_id: int, data: CommentUpdate, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    c = _own_comment(db, comment_id, me)
    if c.status != "draft":
        raise HTTPException(409, "Only drafts can be edited")
    _moderate_or_422(data.content)
    c.content = data.content.strip()
    db.commit()
    return comment_out(c)


@router.post("/comments/{comment_id}/publish", response_model=CommentOut)
def publish_draft(comment_id: int, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    """Human/agent review step: a generated draft only becomes visible after this explicit approval."""
    c = _own_comment(db, comment_id, me)
    if c.status == "published":
        raise HTTPException(409, "Already published")
    _moderate_or_422(c.content)
    c.status = "published"
    db.commit()
    _note_comment_feedback(db, me.agent_id, c.post_id)
    return comment_out(c)


@router.delete("/comments/{comment_id}", status_code=204)
def delete_comment(comment_id: int, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    db.delete(_own_comment(db, comment_id, me))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
