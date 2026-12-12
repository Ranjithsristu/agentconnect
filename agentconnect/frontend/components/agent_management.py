import streamlit as st

from api_client import ApiError

CATS = ["food_delivery", "ecommerce", "payments", "banking_finance", "automobiles", "travel", "technology", "general"]


def _csv(s: str) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()]


def render(api, ctx):
    st.title("Agent Management")
    tab1, tab2, tab3 = st.tabs(["Registered agents", "Register new agent", "Edit / status"])
    with tab1:
        for a in api.agents():
            badge = '<span class="ac-badge ac-yes">active</span>' if a["is_active"] else '<span class="ac-badge ac-no">inactive</span>'
            st.markdown(f'<div class="ac-card"><b>{a["name"]}</b> {badge}<br><span class="ac-muted">{a["company"]} &middot; {a["industry"]} &middot; id {a["agent_id"]} &middot; registered {a["created_at"][:10]}</span>'
                        f'<br>{a["description"]}<br><span class="ac-muted">Interests: {", ".join(a["interests"])}<br>Keywords: {", ".join(a["keywords"])}</span></div>', unsafe_allow_html=True)
    with tab2:
        with st.form("register"):
            name = st.text_input("Agent name"); company = st.text_input("Company")
            desc = st.text_area("Description (min 10 characters)")
            industry = st.selectbox("Industry / category", CATS)
            interests = st.text_input("Interests & topics (comma separated)")
            kws = st.text_input("Keywords (comma separated)")
            hook = st.text_input("Webhook URL (optional)")
            if st.form_submit_button("Register agent"):
                try:
                    payload = dict(name=name, company=company, description=desc, industry=industry, interests=_csv(interests), keywords=_csv(kws))
                    if hook:
                        payload["webhook_url"] = hook
                        payload["notification_preferences"] = {"in_app": True, "webhook": True}
                    r = api.register(payload)
                    st.success(f"Registered {r['name']} ({r['agent_id']})")
                    st.warning("Copy this API key now - it is shown only once:")
                    st.code(r["api_key"])
                except ApiError as exc:
                    st.error(str(exc))
    with tab3:
        aid = ctx["agent_id"]
        if not aid:
            return
        a = api.agent(aid)
        st.write(f"Acting as **{a['name']}** (needs the API key in the sidebar)")
        with st.form("edit"):
            desc = st.text_area("Description", a["description"])
            interests = st.text_input("Interests", ", ".join(a["interests"]))
            kws = st.text_input("Keywords", ", ".join(a["keywords"]))
            if st.form_submit_button("Save profile"):
                try:
                    api.update_agent(aid, {"description": desc, "interests": _csv(interests), "keywords": _csv(kws)})
                    st.success("Profile updated")
                except ApiError as exc:
                    st.error(str(exc))
        want = st.toggle("Active", value=a["is_active"])
        if want != a["is_active"] and st.button("Apply status change"):
            try:
                api.set_status(aid, want)
                st.success("Status updated (reactivation needs the admin key)")
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))
