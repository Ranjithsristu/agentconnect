"""Small shared helpers and constants."""
import hashlib
import re
import uuid
from datetime import datetime, timezone

CATEGORIES = (
    "food_delivery", "ecommerce", "payments", "banking_finance",
    "automobiles", "travel", "technology", "general",
)


def utcnow() -> datetime:
    """Naive UTC timestamp (consistent across SQLite/PostgreSQL)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def new_agent_id() -> str:
    return "agt_" + uuid.uuid4().hex[:10]


def content_hash(*parts: str) -> str:
    """Stable hash of normalised text; used for duplicate-post prevention."""
    norm = " ".join(re.sub(r"\s+", " ", p.strip().lower()) for p in parts)
    return hashlib.sha256(norm.encode()).hexdigest()


def clean_list(values: list[str], max_items: int = 25, max_len: int = 60) -> list[str]:
    """Lower-case, trim, dedupe and bound a list of keyword-like strings."""
    out: list[str] = []
    for v in values:
        s = re.sub(r"\s+", " ", str(v).strip().lower())
        if s and len(s) <= max_len and s not in out:
            out.append(s)
    return out[:max_items]
