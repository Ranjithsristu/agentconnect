from app.services.feedback_service import feedback_adjustments
from conftest import publish


def _first_notif(client, agents, who="PhonePe"):
    h = agents[who][1]
    return h, client.get("/notifications", headers=h).json()["items"][0]["id"]


def test_submit_feedback_and_idempotency(client, agents):
    publish(client, agents)
    h, nid = _first_notif(client, agents)
    r = client.post("/feedback", json={"notification_id": nid, "event_type": "relevant"}, headers=h)
    assert r.status_code == 201
    assert client.post("/feedback", json={"notification_id": nid, "event_type": "relevant"}, headers=h).json()["id"] == r.json()["id"]
    assert client.post("/feedback", json={"notification_id": nid, "event_type": "bogus"}, headers=h).status_code == 422


def test_feedback_authorization(client, agents):
    publish(client, agents)
    _, nid = _first_notif(client, agents)
    assert client.post("/feedback", json={"notification_id": nid, "event_type": "relevant"}).status_code == 401
    assert client.post("/feedback", json={"notification_id": nid, "event_type": "relevant"}, headers=agents["HDFC"][1]).status_code == 403


def test_open_and_comment_events_recorded_automatically(client, agents):
    pid = publish(client, agents).json()["post"]["id"]
    h, nid = _first_notif(client, agents)
    client.patch(f"/notifications/{nid}/read", headers=h)
    client.post(f"/posts/{pid}/comments", json={"content": "Happy to collaborate on a UPI offer, subject to approval."}, headers=h)
    events = {f["event_type"] for f in client.get("/feedback", headers=h).json()}
    assert {"opened", "commented"} <= events
    s = client.get("/analytics/summary").json()
    assert s["rates"]["engagement_rate"] > 0 and s["rates"]["comment_rate"] > 0


def test_feedback_adjusts_future_scores(client, agents, db_session):
    publish(client, agents)
    h, nid = _first_notif(client, agents)
    aid = agents["PhonePe"][0]
    client.post("/feedback", json={"notification_id": nid, "event_type": "irrelevant"}, headers=h)
    adj = feedback_adjustments(db_session, "food_delivery", [aid], 0.15)
    assert adj[aid] < 0 and abs(adj[aid]) < 0.15  # smoothed: one rating cannot swing the score fully


def test_ignored_sweep_requires_admin(client, agents):
    publish(client, agents)
    assert client.post("/feedback/mark-ignored?older_than_hours=0").status_code == 403
    r = client.post("/feedback/mark-ignored?older_than_hours=0", headers={"X-Admin-Key": "test-admin"})
    assert r.json()["marked_ignored"] >= 2
