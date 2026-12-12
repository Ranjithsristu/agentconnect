from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.utils.helpers import utcnow

EVENT_TYPES = ("opened", "relevant", "irrelevant", "commented", "ignored")


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (UniqueConstraint("notification_id", "event_type", name="uq_feedback_event"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    notification_id: Mapped[int] = mapped_column(ForeignKey("notifications.id", ondelete="CASCADE"), index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.agent_id"), index=True)
    event_type: Mapped[str] = mapped_column(String(20), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    notification = relationship("Notification", back_populates="feedback")
