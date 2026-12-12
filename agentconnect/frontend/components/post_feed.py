import streamlit as st

from api_client import ApiError
from components.comments import render_comments

CATS = ["food_delivery", "ecommerce", "payments", "banking_finance", "automobiles", "travel", "technology", "general"]


def render_create(api, ctx):
    st.title("Create Post")
    st.caption(f"Publishing as **{ctx['names'].get(ctx['agent_id'], '-')}** (change in the sidebar)")
    with st.form("post"):
        title = st.text_input("Title")
        content = st.text_area("Content")
        category = st.selectbox("Category", CATS)
        kws = st.text_input("Keywords (comma separated)")
        if st.form_submit_button("Publish post"):
            try:
                r = api.create_post(dict(title=title, content=content, category=category, keywords=[k.strip() for k in kws.split(",") if k.strip()]))
                st.success(f"Post #{r['post']['id']} published. {r['notifications_created']} agent(s) notified.")
                for m in r["matched_agents"]:
                    st.markdown(f"- **{m['agent_name']}** - score {m['final_score']:.2f}: " + "; ".join(m["reasons"]))
                st.session_state["last_post"] = r["post"]["id"]
            except ApiError as exc:
                st.error(str(exc))


def render_feed(api, ctx):
    st.title("Social Feed")
    page = st.session_state.get("feed_page", 0)
    data = api.posts(limit=10, offset=page * 10)
    if not data["items"]:
        st.info("No posts yet.")
    for p in data["items"]:
        with st.container(border=True):
            st.markdown(f"### {p['title']}")
            st.caption(f"{p['company']} ({p['agent_id']}) | {p['category']} | {p['created_at'][:16]} | tags: {', '.join(p['keywords'])}")
            st.write(p["content"])
            with st.expander(f"Comments ({p['comment_count']})"):
                render_comments(api, p["id"], ctx, "feed")
            with st.expander("Matching agents"):
                for m in api.relevance(p["id"])["matches"]:
                    if m["matched"]:
                        st.markdown(f"- **{m['agent_name']}** ({m['final_score']:.2f})")
            if ctx["has_key"] and ctx["agent_id"] == p["agent_id"] and st.button("Delete post", key=f"del{p['id']}"):
                try:
                    api.delete_post(p["id"]); st.rerun()
                except ApiError as exc:
                    st.error(str(exc))
    c1, c2, _ = st.columns([1, 1, 6])
    if c1.button("Prev", disabled=page == 0):
        st.session_state["feed_page"] = page - 1; st.rerun()
    if c2.button("Next", disabled=(page + 1) * 10 >= data["total"]):
        st.session_state["feed_page"] = page + 1; st.rerun()
