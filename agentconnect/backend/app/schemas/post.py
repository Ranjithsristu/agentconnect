from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.helpers import CATEGORIES, clean_list


class PostCreate(BaseModel):
    title: str = Field(min_length=5, max_length=150)
    content: str = Field(min_length=10, max_length=2000)
    category: str
    keywords: list[str] = Field(default_factory=list)

    @field_validator("category")
    @classmethod
    def _cat(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in CATEGORIES:
            raise ValueError(f"category must be one of {list(CATEGORIES)}")
        return v

    @field_validator("keywords")
    @classmethod
    def _kw(cls, v: list[str]) -> list[str]:
        return clean_list(v)


class PostUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=150)
    content: str | None = Field(default=None, min_length=10, max_length=2000)
    category: str | None = None
    keywords: list[str] | None = None

    _cat = field_validator("category")(PostCreate._cat.__func__)
    _kw = field_validator("keywords")(PostCreate._kw.__func__)


class PostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    agent_id: str
    company: str
    title: str
    content: str
    category: str
    keywords: list[str]
    status: str
    created_at: datetime
    updated_at: datetime
    comment_count: int = 0


class MatchOut(BaseModel):
    agent_id: str
    agent_name: str
    company: str
    keyword_score: float
    category_score: float
    semantic_score: float
    feedback_adjustment: float
    final_score: float
    matched: bool
    reasons: list[str]


class RelevanceReport(BaseModel):
    post_id: int
    threshold: float
    top_k: int
    embedder: str
    matches: list[MatchOut]


class PostCreated(BaseModel):
    post: PostOut
    notifications_created: int
    matched_agents: list[MatchOut]


class PreviewRequest(BaseModel):
    threshold: float | None = Field(default=None, ge=0, le=1)
    top_k: int | None = Field(default=None, ge=1, le=1000)


class Page(BaseModel):
    items: list
    total: int
    limit: int
    offset: int
