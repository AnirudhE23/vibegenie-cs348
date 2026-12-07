"""Adapt the existing recommendation engine to the library API."""

import math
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


def generate(user_id, n, quick_mode, selected_moods, diversity_level):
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
        recommendations, error = engine.get_recommendations(frame, n, quick_mode, preferences)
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

    return _json_values({
        "recommendations": results,
        "reason": "Fewer tracks matched these recommendation options." if len(results) < n else None,
    })
