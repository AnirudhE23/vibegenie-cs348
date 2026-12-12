from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException

import api
import library_db
import recommendations_service


@pytest.fixture
def copied_tracks(client, test_user_id):
    def seed(cursor):
        cursor.execute("""
            INSERT INTO user_tracks (
                spotify_user_id, spotify_track_id, track_name, artists, acousticness, danceability,
                energy, instrumentalness, key_value, liveness, loudness, mode_value,
                speechiness, tempo, valence, playlist_name
            )
            SELECT %s, spotify_track_id, track_name, artists, acousticness, danceability,
                   energy, instrumentalness, key_value, liveness, loudness, mode_value,
                   speechiness, tempo, valence, %s
            FROM user_tracks
            WHERE spotify_user_id = %s AND acousticness IS NOT NULL
                  AND danceability IS NOT NULL AND energy IS NOT NULL
            ORDER BY id LIMIT 10
            RETURNING spotify_track_id
        """, (test_user_id, "Top Tracks (long_term)", "vibegenie_demo"))
        return {row["spotify_track_id"] for row in cursor.fetchall()}

    return library_db.execute(seed)


def test_empty_recommendation_profile(client):
    response = client.get("/api/recommendations/profile")
    assert response.status_code == 200
    profile = response.json()
    assert profile["total_tracks"] == profile["tracks_with_features"] == 0
    assert profile["model"]["total_songs"] > 0
    assert not profile["can_recommend"]
    assert profile["reason"] and profile["moods"] == []
    assert client.post("/api/recommendations", json={}).status_code == 409


def test_seeded_profile_and_generate(client, copied_tracks):
    profile = client.get("/api/recommendations/profile").json()
    assert profile["total_tracks"] == len(copied_tracks) == 10
    assert profile["tracks_with_features"] >= 3
    assert profile["can_recommend"] and profile["moods"] and profile["listening_patterns"]
    assert {track["track_id"] for track in profile["top_tracks"]} == copied_tracks
    response = client.post("/api/recommendations", json={"n": 5, "quick_mode": False})
    assert response.status_code == 200
    results = response.json()
    tracks = results["recommendations"]
    assert len(tracks) == 5
    assert len({track["track_id"] for track in tracks}) == len(tracks)
    for track in tracks:
        assert track["track_id"] not in copied_tracks
        assert track["spotify_url"] == f"https://open.spotify.com/track/{track['track_id']}"
        assert "original_index" not in track
        assert track["source_track"] and track["source_track"] != "Unknown"
        assert track["source_artist"] and track["source_artist"] != "Unknown"


@pytest.fixture
def playlist_body():
    return {"name": "Test 'playlist';", "track_ids": [letter * 22 for letter in "abc"]}


def test_playlist_export_and_provider_failure(client, monkeypatch, playlist_body):
    fake = Mock()
    fake.current_user_playlist_create.return_value = {
        "id": "mock-playlist", "external_urls": {"spotify": "https://open.spotify.com/playlist/mock"},
    }
    fake.playlist_add_items.return_value = {"snapshot_id": "mock-snapshot"}
    monkeypatch.setitem(api.app.dependency_overrides, api.get_spotify_client, lambda: fake)
    response = client.post("/api/recommendations/playlist", json=playlist_body)
    assert response.status_code == 200
    assert response.json()["stats"]["tracks_added"] == 3
    assert fake.current_user_playlist_create.call_args.kwargs["name"] == playlist_body["name"]
    fake.playlist_add_items.assert_called_once_with("mock-playlist", playlist_body["track_ids"])
    fake.current_user_playlist_create.side_effect = RuntimeError("provider failure")
    response = client.post("/api/recommendations/playlist", json=playlist_body)
    assert response.status_code == 502
    assert "provider failure" not in response.text


def test_playlist_rejects_demo_and_cross_origin(client, playlist_body):
    assert client.post("/api/recommendations/playlist", json=playlist_body).status_code == 401
    assert client.post("/api/auth/demo").status_code == 200
    assert client.post("/api/recommendations/playlist", json=playlist_body).status_code == 403
    response = client.post(
        "/api/recommendations/playlist", json=playlist_body, headers={"Origin": "https://example.org"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "This session action must come from VibeGenie."


def test_model_failure_returns_503(client, monkeypatch):
    def unavailable():
        raise HTTPException(503, "The recommendation model is unavailable. Please retry.")

    monkeypatch.setattr(recommendations_service, "_load_engine", unavailable)
    assert client.get("/api/recommendations/profile").status_code == 503


def test_energy_preference_boundaries_rotation_and_default(client, copied_tracks, monkeypatch):
    prefix = f"vgtest_{uuid4().hex}_"
    candidates = [
        ("high_a", 0.95, 0.98), ("high_b", 0.71, 0.97), ("high_c", 0.9, 0.96),
        ("medium_upper", 0.7, 0.90), ("medium_lower", 0.4, 0.89),
        ("low", 0.39, 0.80), ("unknown", None, 1.0),
    ]
    catalog_rows = [(prefix + name, energy) for name, energy, _ in candidates]

    def insert(cursor):
        cursor.executemany("INSERT INTO tracks (spotify_track_id, energy) VALUES (%s, %s)", catalog_rows)

    def delete(cursor):
        cursor.execute("DELETE FROM tracks WHERE spotify_track_id = ANY(%s)", ([row[0] for row in catalog_rows],))

    def rankings(frame, n, quick_mode, preferences):
        assert preferences["energy_preference"] == "Match My Taste"
        return [
            {"track_id": prefix + name, "similarity_score": score}
            for name, _, score in candidates[:n]
        ], None

    engine = Mock()
    engine.recommender.analyze_user_music_taste.return_value = {"mood_statistics": {"Chill": {}}}
    engine.get_recommendations.side_effect = rankings
    monkeypatch.setattr(recommendations_service, "_load_engine", lambda: engine)
    library_db.execute(insert)
    try:
        omitted = client.post("/api/recommendations", json={"n": 5})
        explicit = client.post("/api/recommendations", json={"n": 5, "energy_preference": "Match My Taste"})
        assert omitted.status_code == explicit.status_code == 200
        assert omitted.content == explicit.content
        assert engine.get_recommendations.call_args.args[1] == 5
        assert [row["track_id"] for row in omitted.json()["recommendations"]] == [row[0] for row in catalog_rows[:5]]

        expected_bands = {
            "High Energy": ["high_a", "high_b", "high_c"],
            "Medium Energy": ["medium_upper", "medium_lower"],
            "Low Energy": ["low"],
            "Mixed": ["high_a", "high_b", "medium_upper", "medium_lower", "low"],
        }
        for preference, expected in expected_bands.items():
            response = client.post("/api/recommendations", json={"n": 5, "energy_preference": preference})
            assert response.status_code == 200
            result = response.json()
            assert [row["track_id"] for row in result["recommendations"]] == [prefix + name for name in expected]
            assert bool(result["reason"]) == (len(expected) < 5)
            assert engine.get_recommendations.call_args.args[1] == 15

        assert client.post("/api/recommendations", json={"energy_preference": "Unknown"}).status_code == 422
    finally:
        library_db.execute(delete)
