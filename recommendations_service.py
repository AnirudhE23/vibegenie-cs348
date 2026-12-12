"""Adapt the existing recommendation engine to the library API."""

import math
from itertools import islice, zip_longest
from threading import Lock

import numpy as np
import pandas as pd
from fastapi import HTTPException

import library_db


_model_lock = Lock()
_feature_columns = (
    "acousticness", "danceability", "energy", "instrumentalness", "key",
    "liveness", "loudness", "mode", "speechiness", "tempo", "valence",
)
_minimum_tracks = "Need at least 3 tracks with audio features for good recommendations."


def _load_engine():
    try:
        from recommendation_system import recommendation_engine

        if not recommendation_engine.is_loaded:
            recommendation_engine.load_model()
        if recommendation_engine.is_loaded:
            return recommendation_engine
    except Exception:
        pass
    raise HTTPException(503, "The recommendation model is unavailable. Please retry.")


def _feature_frame(rows):
    columns = ("spotify_track_id", "track_name", "artists", "playlist_name",
               "key_value", "mode_value") + tuple(
        name for name in _feature_columns if name not in ("key", "mode")
    )
    frame = pd.DataFrame(rows, columns=columns).rename(columns={
        "spotify_track_id": "track_id", "key_value": "key", "mode_value": "mode",
    })
    return frame.dropna(subset=list(_feature_columns))


def _json_values(value):
    if value is pd.NA:
        return None
    if isinstance(value, np.ndarray):
        return _json_values(value.tolist())
    if isinstance(value, np.floating):
        value = float(value)
    elif isinstance(value, np.generic):
        return _json_values(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _json_values(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_values(item) for item in value]
    return value


def _style(frame):
    labels = []
    for feature, high, low in (
        ("energy", "High Energy", "Low Energy"),
        ("danceability", "Danceable", "Not Danceable"),
        ("valence", "Positive Mood", "Negative Mood"),
    ):
        average = frame[feature].mean()
        if average > 0.7:
            labels.append(high)
        elif average < 0.3:
            labels.append(low)
    return labels


def get_profile(user_id):
    rows = library_db.list_feature_rows(user_id)
    frame = _feature_frame(rows)
    with _model_lock:
        engine = _load_engine()
        model = engine._get_model_info()
        analysis = engine.recommender.analyze_user_music_taste(frame) if not frame.empty else {}

    moods = [
        {"mood": mood, "count": stats["count"], "percentage": stats["percentage"]}
        for mood, stats in analysis.get("mood_statistics", {}).items()
    ]
    top_tracks = [
        {
            "track_id": row["spotify_track_id"],
            "track_name": row["track_name"],
            "artists": row["artists"],
            "collection": row["playlist_name"],
        }
        for row in rows if (row["playlist_name"] or "").startswith("Top Tracks (")
    ][:15]
    return _json_values({
        "model": model,
        "total_tracks": len(rows),
        "tracks_with_features": len(frame),
        "can_recommend": len(frame) >= 3,
        "reason": _minimum_tracks if len(frame) < 3 else None,
        "listening_patterns": analysis.get("listening_patterns", []),
        "moods": sorted(moods, key=lambda mood: (-mood["percentage"], mood["mood"])),
        "style": _style(frame) if not frame.empty else [],
        "top_tracks": top_tracks,
    })


def _filter_by_energy(results, preference, n):
    if not results:
        return []

    def catalog_energy(cursor):
        cursor.execute(
            "SELECT spotify_track_id, energy FROM tracks WHERE spotify_track_id = ANY(%s)",
            ([track["track_id"] for track in results],),
        )
        return {row["spotify_track_id"]: row["energy"] for row in cursor.fetchall()}

    def similarity(track):
        score = track.get("similarity_score")
        return score if score is not None and math.isfinite(score) else -math.inf

    energies = library_db.execute(catalog_energy)
    bands = {"High Energy": [], "Medium Energy": [], "Low Energy": []}
    for track in sorted(results, key=similarity, reverse=True):
        energy = energies.get(track["track_id"])
        if energy is None or not math.isfinite(energy):
            continue
        if energy > 0.7:
            band = "High Energy"
        elif energy >= 0.4:
            band = "Medium Energy"
        else:
            band = "Low Energy"
        bands[band].append(track)

    if preference != "Mixed":
        return bands[preference][:n]
    rotation = (track for round_tracks in zip_longest(*bands.values()) for track in round_tracks if track)
    return sorted(islice(rotation, n), key=similarity, reverse=True)


def generate(user_id, n, quick_mode, selected_moods, diversity_level, energy_preference="Match My Taste"):
    rows = library_db.list_feature_rows(user_id)
    frame = _feature_frame(rows)
    if len(frame) < 3:
        raise HTTPException(409, _minimum_tracks)

    with _model_lock:
        engine = _load_engine()
        analysis = engine.recommender.analyze_user_music_taste(frame)
        preferences = {
            "selected_moods": list(dict.fromkeys(selected_moods)) or list(analysis["mood_statistics"]),
            "diversity_level": diversity_level,
            "energy_preference": "Match My Taste",
            "taste_analysis": analysis,
        }
        candidate_count = n if energy_preference == "Match My Taste" else min(n * 3, 150)
        recommendations, error = engine.get_recommendations(frame, candidate_count, quick_mode, preferences)
    if error:
        raise HTTPException(503, "Could not generate recommendations. Please retry.")

    saved_ids = {row["spotify_track_id"] for row in rows}
    results = []
    for candidate in recommendations or []:
        track_id = candidate.get("track_id")
        if not track_id or track_id in saved_ids:
            continue
        result = {key: value for key, value in candidate.items() if key != "original_index"}
        result["spotify_url"] = f"https://open.spotify.com/track/{track_id}"
        results.append(result)

    reason = "Fewer tracks matched these recommendation options."
    if energy_preference != "Match My Taste":
        results = _filter_by_energy(results, energy_preference, n)
        reason = "Fewer tracks in the candidate list matched your energy preference."

    return _json_values({
        "recommendations": results,
        "reason": reason if len(results) < n else None,
    })
