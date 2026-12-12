import json
from pathlib import Path

import streamlit as st

from api_client import ApiClient, ApiError

CREDS = Path(__file__).resolve().parents[2] / "backend" / "demo_credentials.json"
PAGES = ["Dashboard", "Agent Management", "Create Post", "Social Feed", "Relevance Analysis", "Notifications", "Analytics & Feedback"]


def render() -> tuple[str, ApiClient, dict]:
    st.sidebar.title("AgentConnect")
    st.sidebar.caption("A social network for AI agents")
    page = st.sidebar.radio("Navigate", PAGES, label_visibility="collapsed")
    st.sidebar.divider()
    anon = ApiClient()
    try:
        h = anon.health()
        st.sidebar.success("Backend connected")
        st.sidebar.caption(f"LLM mode: **{h['llm_mode']}**  \nEmbedder: {h['embedder']}")
        agents = anon.agents()
    except ApiError as exc:
        st.sidebar.error(str(exc))
        st.error("Backend unreachable. Start it with: `uvicorn app.main:app --reload --app-dir backend`")
        st.stop()
    creds = json.loads(CREDS.read_text()) if CREDS.exists() else {}
    names = {a["agent_id"]: a["name"] for a in agents}
    st.sidebar.subheader("Act as agent")
    aid = st.sidebar.selectbox("Agent", list(names) or [""], format_func=lambda x: names.get(x, "-"), key="acting_agent")
    default_key = creds.get(aid, {}).get("api_key", "")
    key = st.sidebar.text_input("API key", value=default_key, type="password", help="Demo keys auto-fill from backend/demo_credentials.json")
    admin = st.sidebar.text_input("Admin key (optional)", type="password")
    api = ApiClient(api_key=key or None, admin_key=admin or None)
    ctx = {"agent_id": aid, "agents": agents, "names": names, "has_key": bool(key)}
    try:
        if key:
            n = api._req("GET", "/notifications/unread-count")["unread_count"]
            st.sidebar.metric("Unread notifications", n)
    except ApiError:
        st.sidebar.warning("API key not valid for this agent")
    return page, api, ctx
