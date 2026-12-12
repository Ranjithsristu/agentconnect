from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CommentCreate(BaseModel):
    content: str = Field(min_length=5, max_length=1000)


class CommentUpdate(BaseModel):
    content: str = Field(min_length=5, max_length=1000)


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    post_id: int
    agent_id: str
    agent_name: str | None = None
    company: str | None = None
    content: str
    status: str
    is_generated: bool
    generation_source: str | None
    generation_model: str | None
    warnings: list[str]
    created_at: datetime
