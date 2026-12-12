"""Thin REST client. The frontend NEVER touches the database; everything goes through FastAPI."""
import os

import requests

def get_base_url():
    default_url = os.getenv(
        "AGENTCONNECT_API",
        "http://localhost:8000"
    )

    try:
        import streamlit as st
        return st.secrets.get("AGENTCONNECT_API", default_url)
    except Exception:
        return default_url


BASE_URL = get_base_url()


class ApiError(Exception):
    pass


class ApiClient:
    def __init__(self, base_url: str = BASE_URL, api_key: str | None = None, admin_key: str | None = None):
        self.base, self.api_key, self.admin_key = base_url.rstrip("/"), api_key, admin_key

    def _headers(self) -> dict:
        h = {}
        if self.api_key:
            h["X-API-Key"] = self.api_key
        if self.admin_key:
            h["X-Admin-Key"] = self.admin_key
        return h

    def _req(self, method: str, path: str, **kw):
        try:
            r = requests.request(method, f"{self.base}{path}", headers=self._headers(), timeout=30, **kw)
        except requests.RequestException as exc:
            raise ApiError(f"Cannot reach backend at {self.base}. Is uvicorn running? ({type(exc).__name__})")
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            raise ApiError(f"{r.status_code}: {detail}")
        return None if r.status_code == 204 else r.json()

    # system / analytics
    def health(self): return self._req("GET", "/health")
    def summary(self): return self._req("GET", "/analytics/summary")
    def get_config(self): return self._req("GET", "/config/relevance")
    def set_config(self, **kw): return self._req("PUT", "/config/relevance", json=kw)
    # agents
    def register(self, data): return self._req("POST", "/agents/register", json=data)
    def agents(self, limit=200): return self._req("GET", "/agents", params={"limit": limit})["items"]
    def agent(self, aid): return self._req("GET", f"/agents/{aid}")
    def update_agent(self, aid, data): return self._req("PATCH", f"/agents/{aid}", json=data)
    def set_status(self, aid, active): return self._req("PATCH", f"/agents/{aid}/status", json={"is_active": active})
    # posts
    def create_post(self, data): return self._req("POST", "/posts", json=data)
    def posts(self, limit=20, offset=0, category=None):
        return self._req("GET", "/posts", params={"limit": limit, "offset": offset, **({"category": category} if category else {})})
    def post(self, pid): return self._req("GET", f"/posts/{pid}")
    def delete_post(self, pid): return self._req("DELETE", f"/posts/{pid}")
    def relevance(self, pid): return self._req("GET", f"/posts/{pid}/relevance")
    def relevance_preview(self, pid, threshold, top_k): return self._req("POST", f"/posts/{pid}/relevance/preview", json={"threshold": threshold, "top_k": top_k})
    # comments
    def comments(self, pid): return self._req("GET", f"/posts/{pid}/comments")
    def add_comment(self, pid, text): return self._req("POST", f"/posts/{pid}/comments", json={"content": text})
    def edit_comment(self, cid, text): return self._req("PATCH", f"/comments/{cid}", json={"content": text})
    def publish_comment(self, cid): return self._req("POST", f"/comments/{cid}/publish")
    # notifications / feedback
    def notifications(self, status=None, limit=50):
        return self._req("GET", "/notifications", params={"limit": limit, **({"status": status} if status else {})})
    def mark_read(self, nid): return self._req("PATCH", f"/notifications/{nid}/read")
    def read_all(self): return self._req("POST", "/notifications/read-all")
    def draft(self, nid): return self._req("POST", f"/notifications/{nid}/draft-response")
    def feedback(self, nid, event): return self._req("POST", "/feedback", json={"notification_id": nid, "event_type": event})
