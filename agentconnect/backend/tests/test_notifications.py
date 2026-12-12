from app.models import Notification
from conftest import publish


def test_notifications_stored_and_retrievable(client, agents):
    publish(client, agents)
    r = client.get("/notifications", headers=agents["PhonePe"][1]).json()
    assert r["total"] == 1 and r["unread_count"] == 1 and r["items"][0]["reasons"]
    assert client.get("/notifications", headers=agents["Bajaj"][1]).json()["total"] == 0
    assert client.get("/notifications", headers=agents["Swiggy"][1]).json()["total"] == 0  # publisher excluded


def test_mark_read_and_unread_counts(client, agents):
    publish(client, agents)
    h = agents["HDFC"][1]
    nid = client.get("/notifications", headers=h).json()["items"][0]["id"]
    assert client.patch(f"/notifications/{nid}/read", headers=h).json()["status"] == "read"
    assert client.get("/notifications/unread-count", headers=h).json()["unread_count"] == 0


def test_cannot_read_others_notifications(client, agents):
    publish(client, agents)
    nid = client.get("/notifications", headers=agents["PhonePe"][1]).json()["items"][0]["id"]
    assert client.patch(f"/notifications/{nid}/read", headers=agents["HDFC"][1]).status_code == 403
    assert client.get("/notifications").status_code == 401


def test_duplicate_notification_prevention(client, agents, db_session):
    pid = publish(client, agents).json()["post"]["id"]
    n1 = db_session.query(Notification).count()
    # Editing the post re-runs routing; it must not create duplicates.
    client.patch(f"/posts/{pid}", json={"keywords": ["discount", "diwali", "delivery", "offer"]}, headers=agents["Swiggy"][1])
    assert db_session.query(Notification).count() == n1
    from app.models import Post
    from app.services.notification_service import route_post
    route_post(db_session, db_session.get(Post, pid))
    assert db_session.query(Notification).count() == n1


def test_routing_failure_does_not_break_post_creation(client, agents, monkeypatch):
    from app.services import notification_service as ns
    monkeypatch.setattr(ns, "compute_matches", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    r = publish(client, agents)
    assert r.status_code == 201 and r.json()["notifications_created"] == 0


def test_webhook_failure_does_not_break_notification(client, agents, monkeypatch):
    from app.config import settings
    from app.services import notification_service as ns

    class Boom:
        def dispatch(self, url, payload):
            return False
    monkeypatch.setattr(ns, "webhook_dispatcher", Boom())
    monkeypatch.setattr(settings, "webhooks_enabled", True)
    pid, h = agents["PhonePe"]
    client.patch(f"/agents/{pid}", json={"webhook_url": "https://example.invalid/hook", "notification_preferences": {"in_app": True, "webhook": True}}, headers=h)
    publish(client, agents)
    items = client.get("/notifications", headers=h).json()["items"]
    assert items and items[0]["delivery_status"] == "webhook_failed"
