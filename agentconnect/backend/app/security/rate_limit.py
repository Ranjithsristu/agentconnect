"""Simple in-memory sliding-window rate limiter (swap for Redis when running several workers)."""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.config import settings

_hits: dict[str, deque] = defaultdict(deque)


def reset_rate_limits() -> None:
    _hits.clear()


def rate_limit(bucket: str):
    def dependency(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return
        ident = request.headers.get("x-api-key") or (request.client.host if request.client else "anon")
        key, now = f"{bucket}:{ident}", time.monotonic()
        q = _hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= settings.rate_limit_per_minute:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Rate limit exceeded; try again shortly")
        q.append(now)

    return dependency
