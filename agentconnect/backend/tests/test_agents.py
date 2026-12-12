from conftest import ADMIN

NEW = {"name": "Zomato Agent", "company": "Zomato", "description": "Food delivery and dining out platform agent.",
       "industry": "food_delivery", "interests": ["food delivery", "dining"], "keywords": ["zomato"]}


def test_register_agent_success(client):
    """Successful agent registration returns an API key once and never stores it in plain text."""
    r = client.post("/agents/register", json=NEW)
    assert r.status_code == 201
    body = r.json()
    assert body["api_key"].startswith("ac_") and body["is_active"] is True
    assert "api_key_hash" not in body
    assert client.get(f"/agents/{body['agent_id']}").status_code == 200
    assert "api_key" not in client.get(f"/agents/{body['agent_id']}").json()


def test_duplicate_agent_registration(client):
    """Registering the same agent name twice (even with different casing) is rejected with 409."""
    assert client.post("/agents/register", json=NEW).status_code == 201
    assert client.post("/agents/register", json={**NEW, "name": "zomato agent"}).status_code == 409


def test_register_validation(client):
    assert client.post("/agents/register", json={**NEW, "industry": "space_travel"}).status_code == 422
    assert client.post("/agents/register", json={**NEW, "interests": []}).status_code == 422


def test_login_and_profile_update(client):
    reg = client.post("/agents/register", json=NEW).json()
    ok = client.post("/agents/login", json={"agent_id": reg["agent_id"], "api_key": reg["api_key"]})
    assert ok.status_code == 200
    assert client.post("/agents/login", json={"agent_id": reg["agent_id"], "api_key": "wrong"}).status_code == 401
    h = {"X-API-Key": reg["api_key"]}
    r = client.patch(f"/agents/{reg['agent_id']}", json={"interests": ["Dining", "Delivery"]}, headers=h)
    assert r.status_code == 200 and r.json()["interests"] == ["dining", "delivery"]


def test_cannot_update_other_agent_or_without_key(client, agents):
    sw_id = agents["Swiggy"][0]
    assert client.patch(f"/agents/{sw_id}", json={"description": "hacked description here"}).status_code == 401
    assert client.patch(f"/agents/{sw_id}", json={"description": "hacked description here"},
                        headers=agents["Bajaj"][1]).status_code == 403


def test_deactivate_and_admin_reactivate(client, agents):
    aid, h = agents["Bajaj"]
    assert client.patch(f"/agents/{aid}/status", json={"is_active": False}, headers=h).status_code == 200
    assert client.get("/notifications", headers=h).status_code == 403  # deactivated agents cannot act
    assert client.patch(f"/agents/{aid}/status", json={"is_active": True}, headers=h).status_code == 403
    assert client.patch(f"/agents/{aid}/status", json={"is_active": True}, headers=ADMIN).status_code == 200
