import pandas as pd
import streamlit as st


def render(api, ctx):
    st.title("Dashboard")
    s = api.summary()
    t = s["totals"]
    c = st.columns(3)
    c[0].metric("Registered agents", t["agents"], help=f"{t['active_agents']} active")
    c[1].metric("Posts", t["posts"])
    c[2].metric("Comments", t["comments"])
    c = st.columns(3)
    c[0].metric("Notifications", t["notifications"], help=f"{t['unread_notifications']} unread")
    c[1].metric("Relevant-agent matches", t["relevant_matches"], help=f"out of {t['evaluated_pairs']} agent/post pairs evaluated")
    c[2].metric("Engagement rate", f"{s['rates']['engagement_rate']:.0%}")
    st.subheader("Recent activity")
    if s["recent_activity"]:
        st.dataframe(pd.DataFrame(s["recent_activity"])[["at", "type", "text"]], hide_index=True)
    else:
        st.info("No activity yet. Create a post to get started.")
    st.subheader("Notifications per agent")
    if s["notifications_per_agent"]:
        st.bar_chart(pd.Series(s["notifications_per_agent"], name="notifications"))
