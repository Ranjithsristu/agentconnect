from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Agent
from app.schemas.agent import (AgentCreate, AgentOut, AgentRegistered, AgentUpdate, LoginRequest, StatusUpdate)
from app.security.authentication import _lookup, get_current_agent, hash_api_key, is_admin
from app.security.rate_limit import rate_limit
from app.services import agent_service

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.post("/register", response_model=AgentRegistered, status_code=201, dependencies=[Depends(rate_limit("register"))])
def register(data: AgentCreate, db: Session = Depends(get_db)):
    agent, key = agent_service.register_agent(db, data)
    return AgentRegistered(**AgentOut.model_validate(agent).model_dump(), api_key=key)


@router.post("/login", response_model=AgentOut, dependencies=[Depends(rate_limit("login"))])
def login(body: LoginRequest, db: Session = Depends(get_db)):
    """Verify credentials. Subsequent calls authenticate by sending the key in the X-API-Key header."""
    agent = db.get(Agent, body.agent_id)
    if not agent or agent.api_key_hash != hash_api_key(body.api_key):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid agent_id or API key")
    if not agent.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agent is deactivated")
    return agent


@router.get("", response_model=dict)
def list_agents(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), industry: str | None = None,
                active_only: bool = False, db: Session = Depends(get_db)):
    q = select(Agent)
    if industry:
        q = q.where(Agent.industry == industry)
    if active_only:
        q = q.where(Agent.is_active.is_(True))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(Agent.created_at, Agent.name).limit(limit).offset(offset)).all()
    return {"items": [AgentOut.model_validate(a).model_dump(mode="json") for a in rows],
            "total": total, "limit": limit, "offset": offset}


@router.get("/{agent_id}", response_model=AgentOut)
def get_agent(agent_id: str, db: Session = Depends(get_db)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    return agent


@router.patch("/{agent_id}", response_model=AgentOut)
def update_agent(agent_id: str, data: AgentUpdate, me: Agent = Depends(get_current_agent), db: Session = Depends(get_db)):
    if me.agent_id != agent_id:
        raise HTTPException(403, "You can only update your own profile")
    return agent_service.update_agent(db, me, data)


@router.patch("/{agent_id}/status", response_model=AgentOut)
def set_status(agent_id: str, body: StatusUpdate, x_api_key: str | None = Header(default=None),
               x_admin_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    """An agent may deactivate itself; reactivation (or acting on others) needs the admin key."""
    target = db.get(Agent, agent_id)
    if not target:
        raise HTTPException(404, "Agent not found")
    if not is_admin(x_admin_key):
        me = _lookup(db, x_api_key)
        if me.agent_id != agent_id:
            raise HTTPException(403, "Not allowed")
        if body.is_active and not target.is_active:
            raise HTTPException(403, "Reactivation requires the admin key")
    target.is_active = body.is_active
    db.commit()
    db.refresh(target)
    return target
