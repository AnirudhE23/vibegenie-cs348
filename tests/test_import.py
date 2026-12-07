import json
from threading import Event, Lock
from time import monotonic
from uuid import uuid4

import pandas as pd
import pytest
import requests

import api
import import_service
import library_db
import reccobeats_utils


INJECTION = "'); DROP TABLE users; --"


def track(track_id, title="Test Track", popularity=10):
    return {"id": track_id, "name": title, "artists": [{"name": "Test Artist"}], "popularity": popularity}


def page(items):
    return {"items": items, "total": len(items)}


class FakeSpotify:
    def __init__(self, ids):
        self.cached, self.batch, self.fallback, self.missing = ids

    def current_user_playlists(self, **kwargs):
        return page([{"id": "first", "name": "First Playlist"}, {"id": "second", "name": "x" * 550}])

    def playlist_items(self, playlist_id, **kwargs):
        if playlist_id == "first":
            return page([{"item": track(self.cached, INJECTION)}])
        return page([{"track": track(self.cached)}, {"track": track(self.batch, "y" * 550)}])

    def current_user_saved_tracks(self, **kwargs):
        return page([{"track": track(self.batch)}, {"track": track(self.fallback, popularity=100)}])

    def current_user_top_tracks(self, *, time_range, **kwargs):
        return page([track(self.missing)]) if time_range == "long_term" else page([])


@pytest.fixture
def catalog_ids(client):
    ids = [f"vgtest_{uuid4().hex}" for _ in range(4)]
    try:
        yield ids
    finally:
        def cleanup(cursor):
            cursor.execute("DELETE FROM tracks WHERE spotify_track_id = ANY(%s)", (ids,))
        library_db.execute(cleanup)


def _use_spotify(monkeypatch, test_user_id, spotify):
    def get_spotify(request: api.Request):
        request.session.update(user_id=test_user_id, display_name="x" * 300, mode="spotify")
        return spotify

    monkeypatch.setitem(api.app.dependency_overrides, api.get_spotify_client, get_spotify)


def _events(response):
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/x-ndjson"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-accel-buffering"] == "no"
    return [json.loads(line) for line in response.iter_lines()]


def _seed_cache(track_id):
    library_db.execute(lambda cursor: cursor.execute(
        "INSERT INTO tracks (spotify_track_id, track_name, energy) VALUES (%s, %s, %s)",
        (track_id, "Cached Title", 0.7),
    ))


def _counts(user_id, ids):
    def query(cursor):
        cursor.execute("""
            SELECT (SELECT count(*) FROM users WHERE spotify_user_id = %s) AS users,
                   (SELECT count(*) FROM user_tracks WHERE spotify_user_id = %s) AS saved,
                   (SELECT count(*) FROM tracks WHERE spotify_track_id = ANY(%s)) AS catalog
        """, (user_id, user_id, ids))
        return cursor.fetchone()
    return library_db.execute(query)


def test_import_saves_only_available_tracks_and_preserves_edits(client, test_user_id, catalog_ids, monkeypatch):
    cached, batch, fallback, missing = catalog_ids
    _seed_cache(cached)
    _use_spotify(monkeypatch, test_user_id, FakeSpotify(catalog_ids))
    batch_calls = []
    fallback_calls = []

    def get_batch(ids):
        batch_calls.append(ids)
        return pd.DataFrame([{"Track ID": batch, "energy": 0.9, "tempo": float("inf")}])

    def get_fallback(track_id, *args, **kwargs):
        fallback_calls.append(track_id)
        if track_id == fallback:
            return pd.DataFrame([{"Track ID": fallback, "energy": 0.3}])
        return None

    monkeypatch.setattr(reccobeats_utils, "get_features_from_recco_batch", get_batch)
    monkeypatch.setattr(reccobeats_utils, "get_reccobeats_features", get_fallback)
    events = _events(client.post("/api/import", headers={"Origin": "http://testserver"}))
    assert events[-2]["stage"] == "saving"
    assert events[-1]["stage"] == "done"
    assert [e["message"] for e in events[:-1] if e["message"].startswith("Playlist ")] == [
        "Playlist 1 of 2", "Playlist 2 of 2",
    ]
    assert batch_calls == [[batch, fallback, missing]]
    assert set(fallback_calls) == {fallback, missing}
    summary = events[-1]["summary"]
    assert summary == {
        "found": 4, "added": 3, "already_saved": 0, "skipped_no_features": 1,
        "catalog_added": 2, "seconds": summary["seconds"],
    }
    assert set(summary["seconds"]) == {"spotify", "cache_lookup", "batch", "fallback", "store", "total"}
    assert all(value >= 0 for value in summary["seconds"].values())
    assert _counts(test_user_id, catalog_ids) == {"users": 1, "saved": 3, "catalog": 3}
    rows = {row["spotify_track_id"]: row for row in library_db.list_library(test_user_id)}
    assert rows[cached]["track_name"] == INJECTION
    assert rows[cached]["collection"] == "First Playlist"
    assert rows[batch]["tempo"] is None
    assert len(rows[batch]["track_name"]) == len(rows[batch]["collection"]) == 500
    assert rows[fallback]["collection"] == "Liked Songs"
    library_db.update_collection(test_user_id, rows[cached]["id"], "My Edit")

    before = library_db.list_library(test_user_id)
    summary = _events(client.post("/api/import"))[-1]["summary"]
    assert (summary["added"], summary["already_saved"], summary["catalog_added"]) == (0, 3, 0)
    assert library_db.list_library(test_user_id) == before
    assert any(row["collection"] == "My Edit" for row in before)


def test_import_rollback_and_safe_error(client, test_user_id, catalog_ids, monkeypatch):
    _use_spotify(monkeypatch, test_user_id, FakeSpotify(catalog_ids))
    library_db.execute(lambda cursor: cursor.execute("DELETE FROM users WHERE spotify_user_id = %s", (test_user_id,)))
    monkeypatch.setattr(reccobeats_utils, "get_features_from_recco_batch", lambda ids: pd.DataFrame(
        [{"Track ID": tid, "energy": 0.5} for tid in ids],
    ))
    write_values = library_db.execute_values

    def fail_saved_write(cursor, statement, args, **kwargs):
        if statement == library_db.INSERT_SAVED:
            cursor.execute("SELECT 1 / 0")
        return write_values(cursor, statement, args, **kwargs)

    monkeypatch.setattr(library_db, "execute_values", fail_saved_write)
    events = _events(client.post("/api/import"))
    assert events[-2]["stage"] == "saving"
    assert events[-1] == {"stage": "error", "message": "Could not import your Spotify library. Please try again."}
    assert _counts(test_user_id, catalog_ids) == {"users": 0, "saved": 0, "catalog": 0}


def test_provider_errors_leave_cached_tracks_available(client, test_user_id, catalog_ids, monkeypatch):
    _seed_cache(catalog_ids[0])
    _use_spotify(monkeypatch, test_user_id, FakeSpotify(catalog_ids))
    monkeypatch.setattr(reccobeats_utils, "get_features_from_recco_batch", raise_provider_error)
    monkeypatch.setattr(reccobeats_utils, "get_reccobeats_features", raise_provider_error)
    event = _events(client.post("/api/import"))[-1]
    assert event["stage"] == "done"
    assert (event["summary"]["added"], event["summary"]["skipped_no_features"]) == (1, 3)
    assert _counts(test_user_id, catalog_ids) == {"users": 1, "saved": 1, "catalog": 1}


def raise_provider_error(*args, **kwargs):
    raise requests.Timeout()


def test_import_requires_spotify_session_and_same_origin(client):
    assert client.post("/api/import").status_code == 401
    assert client.post("/api/auth/demo").status_code == 200
    assert client.post("/api/import").status_code == 403
    response = client.post("/api/import", headers={"Origin": "https://example.invalid"})
    assert response.status_code == 403
    assert response.json()["detail"] == "This session action must come from VibeGenie."


def test_disconnect_at_saving_boundary_leaves_database_untouched(client, test_user_id, catalog_ids, monkeypatch):
    _use_spotify(monkeypatch, test_user_id, FakeSpotify(catalog_ids))
    monkeypatch.setattr(reccobeats_utils, "get_features_from_recco_batch", lambda ids: pd.DataFrame(
        [{"Track ID": tid, "energy": 0.5} for tid in ids],
    ))
    events = []

    async def disconnect_at_save():
        async def receive():
            if events and events[-1]["stage"] == "saving":
                return {"type": "http.disconnect"}
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            if message.get("body"):
                events.append(json.loads(message["body"]))

        await api.app({
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
            "scheme": "http", "method": "POST", "root_path": "", "path": "/api/import",
            "query_string": b"", "headers": [], "server": ("testserver", 80),
        }, receive, send)

    before = _counts(test_user_id, catalog_ids)
    client.portal.call(disconnect_at_save)
    assert events[-1]["stage"] == "saving"
    assert _counts(test_user_id, catalog_ids) == before


def test_fallback_stops_after_three_rate_limits(monkeypatch):
    class Busy:
        status_code = 429
        headers = {"Retry-After": "0"}

    calls = []
    lock = Lock()

    def rate_limited(*args, **kwargs):
        with lock:
            calls.append(kwargs["timeout"])
        return Busy()

    monkeypatch.setattr(import_service.requests, "get", rate_limited)
    request = import_service.FallbackRequests(60)
    with pytest.raises(import_service.FallbackStopped):
        request.get("https://example.invalid", timeout=15)
    with pytest.raises(import_service.FallbackStopped):
        request.get("https://example.invalid", timeout=15)
    assert calls == [15, 15, 15]


def test_fallback_deadline_stops_new_calls_and_drains_current_request(monkeypatch):
    monkeypatch.setenv("IMPORT_FALLBACK_SECONDS", "0.3")
    began = Event()
    finished = Event()

    def response(*args, timeout, **kwargs):
        began.set()
        finished.wait(timeout * 3)
        return type("Missing", (), {"status_code": 404})()

    def slow_lookup(*args, get, **kwargs):
        try:
            get("https://example.invalid", timeout=10)
            get("https://example.invalid", timeout=10)
        finally:
            finished.set()

    monkeypatch.setattr(import_service.requests, "get", response)
    monkeypatch.setattr(reccobeats_utils, "get_reccobeats_features", slow_lookup)
    start = monotonic()
    events = list(import_service._fallback([
        {"spotify_track_id": "one", "popularity": 1, "track_name": "One", "artists": "Artist"},
    ], {}))
    assert monotonic() - start < 2
    assert began.is_set() and finished.is_set()
    assert any("outstanding" in event["message"] for event in events)
