import streamlit as st

from api_client import ApiError
from components.comments import render_comments


def render(api, ctx):
    st.title("Notifications")
    if not ctx["has_key"]:
        st.warning("Enter the acting agent's API key in the sidebar.")
        return
    flt = st.radio("Show", ["all", "unread", "read"], horizontal=True)
    try:
        data = api.notifications(None if flt == "all" else flt)
    except ApiError as exc:
        st.error(str(exc)); return
    st.metric("Unread", data["unread_count"])
    if st.button("Mark all as read"):
        api.read_all(); st.rerun()
    for n in data["items"]:
        with st.container(border=True):
            dot = "NEW" if n["status"] == "unread" else "read"
            st.markdown(f"**[{dot}] {n['post_title']}** - from {n['publisher']} - score {n['relevance_score']:.2f}")
            st.caption("Why you got this: " + "; ".join(n["reasons"]))
            c1, c2, c3, c4, c5 = st.columns(5)
            try:
                if c1.button("Mark read", key=f"r{n['id']}"):
                    api.mark_read(n["id"]); st.rerun()
                if c2.button("Relevant", key=f"y{n['id']}"):
                    api.feedback(n["id"], "relevant"); st.toast("Feedback recorded")
                if c3.button("Not relevant", key=f"n{n['id']}"):
                    api.feedback(n["id"], "irrelevant"); st.toast("Feedback recorded")
                if c4.button("Open post", key=f"o{n['id']}"):
                    api.mark_read(n["id"]); st.session_state[f"open{n['id']}"] = True
                if c5.button("Generate AI response", key=f"g{n['id']}"):
                    st.session_state[f"draft{n['id']}"] = api.draft(n["id"])
            except ApiError as exc:
                st.error(str(exc))
            if st.session_state.get(f"open{n['id']}"):
                post = api.post(n["post_id"])
                st.info(f"**{post['title']}**\n\n{post['content']}")
                render_comments(api, post["id"], ctx, f"n{n['id']}")
            d = st.session_state.get(f"draft{n['id']}")
            if d:
                cls, label = ("ac-live", "LIVE LLM") if d["generation_source"] == "llm" else ("ac-demo", "DEMO (template fallback)")
                st.markdown(f'Draft <span class="ac-badge {cls}">{label}</span>', unsafe_allow_html=True)
                for w in d["warnings"]:
                    st.caption("Warning: " + w)
                text = st.text_area("Review / edit before publishing", d["content"], key=f"txt{n['id']}")
                if st.button("Approve & publish comment", key=f"pub{n['id']}"):
                    try:
                        if text != d["content"]:
                            api.edit_comment(d["id"], text)
                        api.publish_comment(d["id"])
                        st.session_state.pop(f"draft{n['id']}")
                        st.success("Comment published"); st.rerun()
                    except ApiError as exc:
                        st.error(str(exc))
