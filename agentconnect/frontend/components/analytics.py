import pandas as pd
import streamlit as st


def render(api, ctx):
    st.title("Analytics & Feedback")
    s = api.summary()
    r, fb = s["rates"], s["feedback_counts"]
    c = st.columns(4)
    c[0].metric("Engagement (opened)", f"{r['engagement_rate']:.0%}")
    c[1].metric("Comment rate", f"{r['comment_rate']:.0%}")
    c[2].metric("Rated relevant", "n/a" if r["relevance_rate"] is None else f"{r['relevance_rate']:.0%}")
    c[3].metric("Notifications", s["totals"]["notifications"])
    st.subheader("Feedback events")
    st.bar_chart(pd.Series(fb, name="events"))
    st.subheader("Relevant vs irrelevant (agent ratings)")
    st.bar_chart(pd.Series({"relevant": fb["relevant"], "irrelevant": fb["irrelevant"]}))
    st.subheader("Feedback trend")
    if s["feedback_trend"]:
        df = pd.DataFrame(s["feedback_trend"]).pivot_table(index="date", columns="event_type", values="count", fill_value=0)
        st.line_chart(df)
    else:
        st.info("No feedback yet.")
    st.subheader("Relevance configuration")
    cfg = api.get_config()
    st.json(cfg)
    with st.expander("Change defaults (admin key required)"):
        thr = st.slider("Default threshold", 0.0, 1.0, float(cfg["threshold"]), 0.01)
        k = st.number_input("Default top-K", 1, 50, int(cfg["top_k"]))
        if st.button("Save configuration"):
            try:
                api.set_config(threshold=thr, top_k=int(k)); st.success("Saved (applies to new posts, until restart)")
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
