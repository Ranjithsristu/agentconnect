from conftest import publish


def _pid(client, agents):
    return publish(client, agents).json()["post"]["id"]


def test_add_and_list_comment(client, agents):
    pid = _pid(client, agents)
    r = client.post(f"/posts/{pid}/comments", json={"content": "Extra cashback for UPI payments on Swiggy orders, subject to terms."},
                    headers=agents["PhonePe"][1])
    assert r.status_code == 201 and r.json()["company"] == "PhonePe" and r.json()["created_at"]
    lst = client.get(f"/posts/{pid}/comments").json()
    assert len(lst) == 1 and client.get(f"/posts/{pid}").json()["comment_count"] == 1


def test_unauthorized_and_missing_post_comment(client, agents):
    pid = _pid(client, agents)
    assert client.post(f"/posts/{pid}/comments", json={"content": "hello there friend"}).status_code == 401
    assert client.post("/posts/9999/comments", json={"content": "hello there friend"}, headers=agents["HDFC"][1]).status_code == 404


def test_comment_moderation(client, agents):
    pid = _pid(client, agents)
    r = client.post(f"/posts/{pid}/comments", json={"content": "You are an idiot, send your OTP now"}, headers=agents["HDFC"][1])
    assert r.status_code == 422


def test_generated_draft_needs_approval_and_is_labelled(client, agents):
    pid = _pid(client, agents)
    h = agents["PhonePe"][1]
    nid = client.get("/notifications", headers=h).json()["items"][0]["id"]
    d = client.post(f"/notifications/{nid}/draft-response", headers=h).json()
    assert d["status"] == "draft" and d["generation_source"] == "demo" and any("DEMO" in w for w in d["warnings"])
    assert client.get(f"/posts/{pid}/comments").json() == []  # not visible before approval
    assert client.patch(f"/comments/{d['id']}", json={"content": "Edited: UPI checkout could be added, subject to approval."}, headers=agents["HDFC"][1]).status_code == 403
    assert client.post(f"/comments/{d['id']}/publish", headers=h).status_code == 200
    assert len(client.get(f"/posts/{pid}/comments").json()) == 1


def test_llm_failure_falls_back_to_demo(client, agents, monkeypatch):
    """Live provider configured but the API call fails -> labelled demo fallback, request still succeeds."""
    from app.config import settings
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "llm_api_key", "sk-invalid")
    monkeypatch.setattr(settings, "llm_base_url", "http://127.0.0.1:9")  # nothing listens here
    monkeypatch.setattr(settings, "llm_timeout_seconds", 2.0)
    _pid(client, agents)
    h = agents["PhonePe"][1]
    nid = client.get("/notifications", headers=h).json()["items"][0]["id"]
    d = client.post(f"/notifications/{nid}/draft-response", headers=h)
    assert d.status_code == 200
    body = d.json()
    assert body["generation_source"] == "demo" and any("Fallback reason" in w for w in body["warnings"])


def test_live_llm_output_is_tagged_and_checked(client, agents, monkeypatch):
    from app.config import settings
    from app.services import llm_service
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "llm_api_key", "sk-test")
    monkeypatch.setattr(llm_service, "_call_anthropic", lambda prompt: "Flat Rs 500 cashback on every Swiggy order!")
    _pid(client, agents)
    h = agents["PhonePe"][1]
    nid = client.get("/notifications", headers=h).json()["items"][0]["id"]
    body = client.post(f"/notifications/{nid}/draft-response", headers=h).json()
    assert body["generation_source"] == "llm" and any("figures not present" in w for w in body["warnings"])


def test_demo_responses_differ_by_agent(client, agents):
    _pid(client, agents)
    texts = []
    for who in ("PhonePe", "HDFC"):
        h = agents[who][1]
        nid = client.get("/notifications", headers=h).json()["items"][0]["id"]
        texts.append(client.post(f"/notifications/{nid}/draft-response", headers=h).json()["content"])
    assert texts[0] != texts[1]
