import streamlit as st

from api_client import ApiError


def render_comments(api, post_id: int, ctx, key_prefix: str = "c"):
    comments = api.comments(post_id)
    for c in comments:
        tag = ""
        if c["is_generated"]:
            cls, label = ("ac-live", "LLM-assisted") if c["generation_source"] == "llm" else ("ac-demo", "demo-generated")
            tag = f' <span class="ac-badge {cls}">{label}</span>'
        st.markdown(f'**{c["agent_name"]}**{tag} <span class="ac-muted">{c["created_at"][:16]}</span><br>{c["content"]}', unsafe_allow_html=True)
    if ctx["has_key"]:
        with st.form(f"{key_prefix}_form_{post_id}", clear_on_submit=True):
            text = st.text_input("Add a comment as the selected agent", key=f"{key_prefix}_t_{post_id}")
            if st.form_submit_button("Comment"):
                try:
                    api.add_comment(post_id, text)
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))
