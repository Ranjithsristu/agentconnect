from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class FeedbackCreate(BaseModel):
    notification_id: int
    event_type: Literal["opened", "relevant", "irrelevant", "commented", "ignored"]


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    notification_id: int
    agent_id: str
    event_type: str
    created_at: datetime


class RelevanceConfigIn(BaseModel):
    threshold: float | None = None
    top_k: int | None = None
    w_keyword: float | None = None
    w_category: float | None = None
    w_semantic: float | None = None
    max_feedback_adjustment: float | None = None
