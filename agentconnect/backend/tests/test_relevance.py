"""Relevance engine tests run the REAL scoring logic against the seeded agent profiles."""
from app.models import Agent
from app.seed.sample_data import SAMPLE_AGENTS
from app.services.embeddings import NgramEmbedder
from app.services.notification_service import get_engine
from app.services.relevance_engine import AgentProfile, PostContent, RelevanceConfig, RelevanceEngine
from conftest import publish

PROFILES = [AgentProfile(f"id_{i}", s["name"], s["company"], s["industry"], s["description"], s["interests"], s["keywords"])
            for i, s in enumerate(SAMPLE_AGENTS)]
SWIGGY_ID = "id_0"
DIWALI = PostContent("Diwali delivery discount", "Get 5% discount on all food deliveries during Diwali.", "food_delivery",
                     ["discount", "diwali", "food delivery"], SWIGGY_ID)


def names(matches, matched=True):
    return {m.company for m in matches if m.matched == matched}


def test_diwali_example_relevant_agents():
    """PhonePe + HDFC relevant, Bajaj excluded, publisher never scored."""
    res = RelevanceEngine(NgramEmbedder()).score(DIWALI, PROFILES)
    assert {"PhonePe", "HDFC Bank"} <= names(res)
    assert "Bajaj Auto" not in names(res)
    assert "Swiggy" not in {m.company for m in res}


def test_reasons_and_scores_are_explained():
    res = RelevanceEngine(NgramEmbedder()).score(DIWALI, PROFILES)
    phonepe = next(m for m in res if m.company == "PhonePe")
    assert 0 < phonepe.final_score <= 1 and any("Keyword" in r for r in phonepe.reasons)
    assert any("Category" in r for r in phonepe.reasons)


def test_thresholds_change_outcome():
    eng = RelevanceEngine(NgramEmbedder())
    loose = names(eng.score(DIWALI, PROFILES, config=RelevanceConfig(threshold=0.05)))
    strict = names(eng.score(DIWALI, PROFILES, config=RelevanceConfig(threshold=0.9)))
    default = names(eng.score(DIWALI, PROFILES, config=RelevanceConfig(threshold=0.35)))
    assert strict == set() and len(loose) >= len(default) >= 2


def test_top_k_limits_matches():
    eng = RelevanceEngine(NgramEmbedder())
    res = eng.score(DIWALI, PROFILES, config=RelevanceConfig(threshold=0.05, top_k=1))
    assert sum(m.matched for m in res) == 1 and res[0].matched


def test_unrelated_post_notifies_nobody_irrelevant():
    post = PostContent("New Pulsar launch", "Bajaj launches the new Pulsar motorcycle with a refreshed engine.",
                       "automobiles", ["pulsar", "motorcycle"], "id_4")
    res = RelevanceEngine(NgramEmbedder()).score(post, PROFILES)
    assert "Swiggy" not in names(res) and "Flipkart" not in names(res)


def test_feedback_adjustment_is_bounded_and_applied():
    eng = RelevanceEngine(NgramEmbedder())
    base = {m.agent_id: m.final_score for m in eng.score(DIWALI, PROFILES)}
    adj = {m: eng.config.max_feedback_adjustment * 10 for m in base}  # absurdly large -> must be clipped
    boosted = eng.score(DIWALI, PROFILES, adj)
    for m in boosted:
        assert m.feedback_adjustment == eng.config.max_feedback_adjustment
        assert m.final_score >= base[m.agent_id]


def test_end_to_end_diwali_via_api(client, agents):
    """Full flow through the API with the real engine and DB-stored agent interests."""
    r = publish(client, agents)
    body = r.json()
    matched = {m["company"] for m in body["matched_agents"]}
    assert {"PhonePe", "HDFC Bank"} <= matched and "Bajaj Auto" not in matched and "Swiggy" not in matched
    assert body["notifications_created"] == len(matched)
    rep = client.get(f"/posts/{body['post']['id']}/relevance").json()
    assert {m["company"] for m in rep["matches"]} == {"PhonePe", "HDFC Bank", "Flipkart", "Bajaj Auto"}  # publisher absent
    assert all(m["reasons"] for m in rep["matches"])


def test_preview_with_threshold_does_not_notify(client, agents):
    pid = publish(client, agents).json()["post"]["id"]
    before = client.get("/analytics/summary").json()["totals"]["notifications"]
    strict = client.post(f"/posts/{pid}/relevance/preview", json={"threshold": 0.95}).json()
    assert not any(m["matched"] for m in strict["matches"])
    assert client.get("/analytics/summary").json()["totals"]["notifications"] == before


def test_admin_can_configure_threshold(client, agents):
    assert client.put("/config/relevance", json={"threshold": 0.99}).status_code == 403
    r = client.put("/config/relevance", json={"threshold": 0.99}, headers={"X-Admin-Key": "test-admin"})
    assert r.json()["threshold"] == 0.99
    body = publish(client, agents).json()
    assert body["notifications_created"] == 0 and body["post"]["id"]  # high threshold -> nobody notified, post still created


def test_inactive_agents_are_not_candidates(client, agents):
    from conftest import ADMIN
    aid, _ = agents["PhonePe"]
    client.patch(f"/agents/{aid}/status", json={"is_active": False}, headers=ADMIN)
    matched = {m["company"] for m in publish(client, agents).json()["matched_agents"]}
    assert "PhonePe" not in matched
