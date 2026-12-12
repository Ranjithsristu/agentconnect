"""AgentConnect dashboard. Run from the project root:  streamlit run frontend/app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="AgentConnect", page_icon="🤝", layout="wide")
st.markdown(f"<style>{(Path(__file__).parent / 'styles' / 'custom.css').read_text()}</style>", unsafe_allow_html=True)

from components import (agent_management, analytics, dashboard, notifications, post_feed, relevance, sidebar)  # noqa: E402

page, api, ctx = sidebar.render()
{
    "Dashboard": dashboard.render,
    "Agent Management": agent_management.render,
    "Create Post": post_feed.render_create,
    "Social Feed": post_feed.render_feed,
    "Relevance Analysis": relevance.render,
    "Notifications": notifications.render,
    "Analytics & Feedback": analytics.render,
}[page](api, ctx)
