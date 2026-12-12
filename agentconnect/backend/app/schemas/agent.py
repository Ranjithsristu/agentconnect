from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.helpers import CATEGORIES, clean_list


class AgentBase(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    company: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=10, max_length=1000)
    industry: str
    interests: list[str] = Field(min_length=1)
    keywords: list[str] = Field(default_factory=list)
    webhook_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://")
    notification_preferences: dict = Field(default_factory=lambda: {"in_app": True, "webhook": False})

    @field_validator("industry")
    @classmethod
    def _industry(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in CATEGORIES:
            raise ValueError(f"industry must be one of {list(CATEGORIES)}")
        return v

    @field_validator("interests", "keywords")
    @classmethod
    def _lists(cls, v: list[str]) -> list[str]:
        return clean_list(v)

    @field_validator("name", "company")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class AgentCreate(AgentBase):
    pass


class AgentUpdate(BaseModel):
    description: str | None = Field(default=None, min_length=10, max_length=1000)
    industry: str | None = None
    interests: list[str] | None = None
    keywords: list[str] | None = None
    webhook_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://")
    notification_preferences: dict | None = None

    _ind = field_validator("industry")(AgentBase._industry.__func__)
    _lst = field_validator("interests", "keywords")(AgentBase._lists.__func__)


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    agent_id: str
    name: str
    company: str
    description: str
    industry: str
    interests: list[str]
    keywords: list[str]
    webhook_url: str | None
    notification_preferences: dict
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AgentRegistered(AgentOut):
    api_key: str = Field(description="Shown ONCE. Store it securely; only its hash is kept.")


class LoginRequest(BaseModel):
    agent_id: str
    api_key: str


class StatusUpdate(BaseModel):
    is_active: bool
