"""Agent business logic: registration, profile updates, conversion helpers."""
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Agent
from app.schemas.agent import AgentCreate, AgentUpdate
from app.security.authentication import generate_api_key, hash_api_key
from app.services.relevance_engine import AgentProfile


def register_agent(db: Session, data: AgentCreate) -> tuple[Agent, str]:
    if db.scalar(select(Agent).where(func.lower(Agent.name) == data.name.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "An agent with this name already exists")
    key = generate_api_key()
    agent = Agent(**data.model_dump(), api_key_hash=hash_api_key(key))
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return agent, key


def update_agent(db: Session, agent: Agent, data: AgentUpdate) -> Agent:
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(agent, k, v)
    db.commit()
    db.refresh(agent)
    return agent


def to_profile(a: Agent) -> AgentProfile:
    return AgentProfile(a.agent_id, a.name, a.company, a.industry, a.description,
                        list(a.interests or []), list(a.keywords or []))
