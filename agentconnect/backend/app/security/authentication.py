"""API-key authentication. Keys are random, shown once, and stored only as SHA-256 hashes."""
import hashlib
import hmac
import secrets

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Agent


def generate_api_key() -> str:
    return "ac_" + secrets.token_urlsafe(32)


def hash_api_key(key: str) -> str:
    # Keys are 256-bit random values, so a fast hash is appropriate (no brute-force risk like passwords).
    return hashlib.sha256(key.encode()).hexdigest()


def _lookup(db: Session, key: str | None) -> Agent:
    if not key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing X-API-Key header")
    agent = db.scalar(select(Agent).where(Agent.api_key_hash == hash_api_key(key)))
    if agent is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    return agent


def get_current_agent(x_api_key: str | None = Header(default=None), db: Session = Depends(get_db)) -> Agent:
    agent = _lookup(db, x_api_key)
    if not agent.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agent is deactivated")
    return agent


def is_admin(x_admin_key: str | None) -> bool:
    return bool(x_admin_key) and hmac.compare_digest(x_admin_key, settings.admin_api_key)


def require_admin(x_admin_key: str | None = Header(default=None)) -> None:
    if not is_admin(x_admin_key):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin key required (X-Admin-Key)")
