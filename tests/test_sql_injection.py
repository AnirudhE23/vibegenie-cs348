"""Regression tests for literal text and typing at the API boundary."""

from uuid import uuid4

import pytest

import api
import library_db


@pytest.fixture
def literal_track(client):
    track_id = f"vgtest_{uuid4().hex}"

    def insert(cursor):
        cursor.execute(
            "INSERT INTO tracks (spotify_track_id, track_name, artists, popularity) VALUES (%s, %s, %s, 100)",
            (track_id, r"Checkpoint 100%% __ \\ O'Connor", r"Checkpoint \\ artist"),
        )

    library_db.execute(insert)
    try:
        yield track_id
    finally:
        def delete(cursor):
            cursor.execute("DELETE FROM tracks WHERE spotify_track_id = %s", (track_id,))

        library_db.execute(delete)


def test_catalog_search_keeps_wildcards_and_quotes_literal(client, literal_track):
    for term in ("%%", "__", r"\\", "100%", "O'Connor"):
        response = client.get("/api/catalog/search", params={"q": term, "limit": 100})
        assert response.status_code == 200
        results = response.json()
        assert any(row["spotify_track_id"] == literal_track for row in results)
        assert all(
            any(term.casefold() in (row[field] or "").casefold() for field in ("track_name", "artists"))
            for row in results
        )


def test_collection_text_round_trips_without_changing_scope(client, literal_track):
    original = "O'Connor; Session (Live)"
    edited = r"100%_mix\take 'two';"
    added = client.post("/api/library", json={"spotify_track_id": literal_track, "collection": original})
    assert added.status_code == 201
    item = added.json()
    assert item["collection"] == original
    url = f"/api/library/{item['id']}"
    updated = client.patch(url, json={"collection": edited})
    assert updated.status_code == 200
    assert updated.json()["collection"] == edited
    assert client.get("/api/collections").json() == [{"name": edited, "track_count": 1}]
    for name, count in ((edited, 1), (original, 0), ("%_", 0)):
        report = client.get("/api/report", params={"collection": name})
        assert report.status_code == 200
        assert report.json()["summary"]["count"] == count
    assert client.delete(url).status_code == 204
    assert client.get("/api/library").json() == []


def test_track_id_path_and_bounds_stay_typed(client):
    missing = client.post("/api/library", json={"spotify_track_id": "missing'; part_2", "collection": "test"})
    assert missing.status_code == 404
    assert client.patch("/api/library/1%20OR%201%3D1", json={"collection": "test"}).status_code == 422
    assert client.delete("/api/library/1%20OR%201%3D1").status_code == 422
    for key in ("min_energy", "max_energy", "min_danceability", "max_danceability"):
        response = client.get("/api/report", params={key: "1 OR 1=1"})
        assert response.status_code == 422
    assert client.get("/api/library").json() == []


def test_recommendation_inputs_stay_typed(client, monkeypatch):
    monkeypatch.setitem(api.app.dependency_overrides, api.get_spotify_client, lambda: None)
    for body in (
        {"selected_moods": ["O'Connor; Dance"]},
        {"n": "5 OR 1=1"},
        {"diversity_level": "NaN"},
        {"taste_analysis": {}},
    ):
        assert client.post("/api/recommendations", json=body).status_code == 422

    valid_ids = [letter * 22 for letter in "abc"]
    for name, ids in (
        (" ", valid_ids),
        ("x" * 101, valid_ids),
        ("O'Connor; Live", valid_ids[:2] + ["Track'; something"]),
    ):
        response = client.post("/api/recommendations/playlist", json={"name": name, "track_ids": ids})
        assert response.status_code == 422
