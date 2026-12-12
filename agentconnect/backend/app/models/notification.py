from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, String, UniqueConstraint, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.utils.helpers import utcnow


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("agent_id", "post_id", name="uq_notification_agent_post"),  # no duplicates
        Index("ix_notif_agent_status", "agent_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.agent_id"), index=True)  # recipient
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True)
    relevance_score: Mapped[float] = mapped_column(Float)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="unread")  # unread | read
    delivery_status: Mapped[str] = mapped_column(String(30), default="in_app")  # in_app | webhook_sent | webhook_failed
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    post = relationship("Post", back_populates="notifications")
    agent = relationship("Agent")
    feedback = relationship("Feedback", cascade="all, delete-orphan", back_populates="notification")


class RelevanceScore(Base):
    """Score of every candidate agent for a post (matched or not) - powers the analysis page."""
    __tablename__ = "relevance_scores"
    __table_args__ = (UniqueConstraint("post_id", "agent_id", name="uq_score_post_agent"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.agent_id"), index=True)
    keyword_score: Mapped[float] = mapped_column(Float)
    category_score: Mapped[float] = mapped_column(Float)
    semantic_score: Mapped[float] = mapped_column(Float)
    feedback_adjustment: Mapped[float] = mapped_column(Float, default=0.0)
    final_score: Mapped[float] = mapped_column(Float)
    matched: Mapped[bool] = mapped_column(Boolean, default=False)  # selected (>= threshold and in top-K)
    threshold: Mapped[float] = mapped_column(Float)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    post = relationship("Post", back_populates="relevance_scores")
    agent = relationship("Agent")
