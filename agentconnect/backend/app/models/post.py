from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.utils.helpers import utcnow


class Post(Base):
    __tablename__ = "posts"
    __table_args__ = (
        UniqueConstraint("agent_id", "content_hash", name="uq_post_agent_content"),
        Index("ix_posts_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.agent_id"), index=True)
    company: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(String(150))
    content: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(40), index=True)
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="published")  # published | flagged
    content_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    agent = relationship("Agent", back_populates="posts")
    comments = relationship("Comment", cascade="all, delete-orphan", back_populates="post")
    notifications = relationship("Notification", cascade="all, delete-orphan", back_populates="post")
    relevance_scores = relationship("RelevanceScore", cascade="all, delete-orphan", back_populates="post")
