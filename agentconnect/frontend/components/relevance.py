import pandas as pd
import streamlit as st


def render(api, ctx):
    st.title("Relevance Analysis")
    posts = api.posts(limit=50)["items"]
    if not posts:
        st.info("Publish a post first.")
        return
    labels = {p["id"]: f"#{p['id']} - {p['company']}: {p['title']}" for p in posts}
    default = st.session_state.get("last_post")
    pid = st.selectbox("Post", list(labels), format_func=labels.get, index=list(labels).index(default) if default in labels else 0)
    post = api.post(pid)
    st.markdown(f"> **{post['title']}**  \n> {post['content']}  \n> _category: {post['category']} - tags: {', '.join(post['keywords'])}_")
    cfg = api.get_config()
    st.caption(f"Active embedder: **{cfg['embedder']}**" + ("" if cfg["embedder_is_semantic"] else " - lexical fallback, install sentence-transformers for true semantic similarity"))
    stored = api.relevance(pid)
    c1, c2 = st.columns(2)
    thr = c1.slider("What-if threshold (preview only, nobody is notified)", 0.0, 1.0, float(stored["threshold"]), 0.01)
    k = c2.number_input("What-if top-K", 1, 50, int(stored["top_k"]))
    rep = api.relevance_preview(pid, thr, int(k))
    st.write(f"Stored routing used threshold **{stored['threshold']:.2f}**; preview uses **{rep['threshold']:.2f}**, top-K {rep['top_k']}.")
    rows = [{"Agent": m["agent_name"], "Decision": "NOTIFY" if m["matched"] else "skip", "Final": m["final_score"], "Keyword": m["keyword_score"],
             "Category": m["category_score"], "Semantic": m["semantic_score"], "Feedback adj.": m["feedback_adjustment"]} for m in rep["matches"]]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.bar_chart(pd.DataFrame(rows).set_index("Agent")[["Keyword", "Category", "Semantic"]])
    st.subheader("Why?")
    for m in rep["matches"]:
        badge = '<span class="ac-badge ac-yes">notified</span>' if m["matched"] else '<span class="ac-badge ac-no">not notified</span>'
        st.markdown(f'**{m["agent_name"]}** {badge} - final {m["final_score"]:.2f}<br><span class="ac-muted">' + " | ".join(m["reasons"] or ["No signal"]) + "</span>", unsafe_allow_html=True)
    st.caption("The publishing agent is never scored or notified about its own post.")
