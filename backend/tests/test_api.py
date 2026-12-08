from datetime import date

from fastapi.testclient import TestClient

from kosh.api.app import app


def test_create_event_accepts_a_date(session):
    """Regression test: EventIn.date used to be declared as `Optional[date]`
    with a default of None, which pydantic v2 silently resolves to
    `Optional[NoneType]` because the field is named the same as its type and
    the default value shadows it in the class namespace — every POST with a
    real date then failed validation. Fixed by qualifying as datetime.date."""
    client = TestClient(app)
    today = date.today().isoformat()
    r = client.post("/api/events", json={"title": "Test event", "kind": "market", "date": today, "tags": {}})
    assert r.status_code == 200, r.text
    assert r.json()["date"] == today


def test_health_starting_page_and_quit(session):
    """Desktop launcher contract: /api/health always answers; while the
    first-run load runs, pages get a "getting ready" page and the API a 503;
    /api/shutdown only works when the launcher set a quit hook, and only with
    the X-Kosh-Quit header (so another website can't stop Kosh)."""
    client = TestClient(app)
    assert client.get("/api/health").json() == {"app": "kosh", "version": app.version, "ready": True}
    assert client.post("/api/shutdown", headers={"X-Kosh-Quit": "1"}).status_code == 404  # `kosh serve`

    calls = []
    app.state.ready, app.state.quit = False, lambda: calls.append(1)
    try:
        assert client.get("/api/health").json()["ready"] is False
        assert client.get("/api/clients").status_code == 503
        page = client.get("/")
        assert page.status_code == 503 and "getting ready" in page.text
        assert client.post("/api/shutdown").status_code == 400
        assert client.post("/api/shutdown", headers={"X-Kosh-Quit": "1"}).json() == {"ok": True}
    finally:
        app.state.ready, app.state.quit = True, None
    import time
    time.sleep(0.8)  # quit runs on a short timer so the response goes out first
    assert calls == [1]
