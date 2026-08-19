def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200


def test_list_machines(client):
    r = client.get("/api/machines")
    assert r.status_code == 200
    assert len(r.json()) == 10


def test_get_machine_sensors(client, sample_machine):
    r = client.get(f"/api/machines/{sample_machine.id}/sensors", params={"hours": 6})
    assert r.status_code == 200
    assert len(r.json()) > 0


def test_list_incidents(client):
    r = client.get("/api/incidents")
    assert r.status_code == 200


def test_factory_analytics(client):
    r = client.get("/api/analytics/factory")
    assert r.status_code == 200
    assert r.json()["total_machines"] == 10


def test_rag_search(client):
    r = client.post("/api/rag/search", json={"query": "bearing vibration", "machine_type": None})
    assert r.status_code == 200
    assert len(r.json()) > 0


def test_malformed_uuid_returns_404_not_500(client):
    """Regression test: a malformed UUID path param used to raise an
    unhandled DataError (500) and poison the session for the rest of the
    request. Every lookup-by-id route must return a clean 404 instead."""
    for path in [
        "/api/machines/not-a-uuid",
        "/api/incidents/not-a-uuid",
        "/api/investigations/not-a-uuid",
    ]:
        r = client.get(path)
        assert r.status_code == 404, f"{path} returned {r.status_code}"


def test_session_not_poisoned_after_malformed_uuid_lookup(client):
    """A bad-UUID lookup must not break subsequent queries in the app."""
    client.get("/api/machines/not-a-uuid")
    r = client.get("/api/machines")
    assert r.status_code == 200
    assert len(r.json()) == 10


def test_investigate_without_api_key_returns_503_not_fake_result(client, sample_incident):
    """No LLM key is configured in the test environment -- the endpoint must
    fail loudly rather than silently returning a fabricated investigation."""
    r = client.post(f"/api/incidents/{sample_incident.id}/investigate")
    assert r.status_code == 503
    assert "API key" in r.json()["detail"]
