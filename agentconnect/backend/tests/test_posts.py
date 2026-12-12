from conftest import DIWALI, publish


def test_create_post_success(client, agents):
    r = publish(client, agents)
    assert r.status_code == 201
    assert r.json()["post"]["company"] == "Swiggy"
    assert client.get(f"/posts/{r.json()['post']['id']}").status_code == 200
    assert client.get("/posts").json()["total"] == 1


def test_invalid_post_validation(client, agents):
    h = agents["Swiggy"][1]
    assert client.post("/posts", json={**DIWALI, "title": "x"}, headers=h).status_code == 422
    assert client.post("/posts", json={**DIWALI, "category": "unknown"}, headers=h).status_code == 422
    assert client.post("/posts", json={**DIWALI, "content": "short"}, headers=h).status_code == 422


def test_moderation_blocks_scam_post(client, agents):
    bad = {**DIWALI, "title": "Free money now", "content": "Click here to claim guaranteed returns, share your OTP today."}
    assert client.post("/posts", json=bad, headers=agents["Swiggy"][1]).status_code == 422


def test_unauthorized_post(client, agents):
    assert client.post("/posts", json=DIWALI).status_code == 401
    assert client.post("/posts", json=DIWALI, headers={"X-API-Key": "nope"}).status_code == 401


def test_duplicate_post_prevention(client, agents):
    assert publish(client, agents).status_code == 201
    assert publish(client, agents).status_code == 409


def test_update_and_delete_authorization(client, agents):
    pid = publish(client, agents).json()["post"]["id"]
    other = agents["Bajaj"][1]
    assert client.patch(f"/posts/{pid}", json={"title": "Changed title here"}, headers=other).status_code == 403
    assert client.delete(f"/posts/{pid}", headers=other).status_code == 403
    mine = agents["Swiggy"][1]
    assert client.patch(f"/posts/{pid}", json={"title": "Changed title here"}, headers=mine).json()["title"] == "Changed title here"
    assert client.delete(f"/posts/{pid}", headers=mine).status_code == 204
    assert client.get(f"/posts/{pid}").status_code == 404


def test_rate_limit(client, agents):
    from app.config import settings
    from app.security.rate_limit import reset_rate_limits
    settings.rate_limit_enabled, settings.rate_limit_per_minute = True, 2
    reset_rate_limits()
    try:
        codes = [client.post("/posts", json={**DIWALI, "title": f"Distinct title number {i}", "content": f"Unique content {i} for rate test."},
                             headers=agents["Swiggy"][1]).status_code for i in range(4)]
        assert codes[:2] == [201, 201] and 429 in codes[2:]
    finally:
        settings.rate_limit_enabled, settings.rate_limit_per_minute = False, 30
