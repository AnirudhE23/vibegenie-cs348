"""Fetch a Spotify library and commit its available tracks together."""

import logging
import os
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from threading import Event, Lock
from time import monotonic

import requests

import config
import library_db
import reccobeats_utils
import spotify_utils


logger = logging.getLogger("uvicorn.error").getChild(__name__)
FALLBACK_WORKERS = 4
FALLBACK_HEARTBEAT = 3


class FallbackStopped(RuntimeError):
    """The fallback has reached a time or rate limit."""


class FallbackRequests:
    """Share the deadline and rate-limit counter across all fallback workers."""

    def __init__(self, seconds):
        self.deadline = monotonic() + seconds
        self.stop = Event()
        self.lock = Lock()
        self.rate_limits = 0

    def remaining(self):
        return max(0, self.deadline - monotonic())

    def get(self, url, *, timeout, **kwargs):
        for attempt in range(4):
            remaining = self.remaining()
            if self.stop.is_set() or not remaining:
                raise FallbackStopped()
            request_timeout = min(timeout, remaining / 2)
            response = requests.get(url, timeout=request_timeout, **kwargs)
            if response.status_code != 429:
                return response

            with self.lock:
                self.rate_limits += 1
                if self.rate_limits >= 3:
                    self.stop.set()
                    raise FallbackStopped()
            if attempt < 3:
                delay = reccobeats_utils._retry_after_seconds(response.headers.get("Retry-After", "5"))
                self.stop.wait(min(10, delay, self.remaining()))
        return response


def _progress(stage, done, total, message):
    return {"stage": stage, "done": done, "total": total, "message": message}


def _track_metadata(sp, tracks):
    logged_shape = False

    def collect(entries, label):
        nonlocal logged_shape
        for entry in entries:
            track = spotify_utils.extract_track_info(entry, label)
            if not track:
                continue
            if not logged_shape:
                shape = "item" if entry.get("item") else "track" if entry.get("track") else "direct"
                raw = entry if shape == "direct" else entry[shape]
                logger.info("Spotify import entry shape: %s; popularity present: %s.", shape, "popularity" in raw)
                logged_shape = True
            track_id = track["Track ID"]
            tracks.setdefault(track_id, {
                "spotify_track_id": track_id, "track_name": track["Track Name"],
                "artists": track["Artist(s)"], "playlist_name": track["Playlist Name"],
                "popularity": library_db.finite_number(track["Popularity"]) or 0,
            })

    yield _progress("spotify", 0, None, "Reading your Spotify playlists.")
    playlists = spotify_utils.get_all_playlists(sp)
    total = len(playlists) + 4
    for index, playlist in enumerate(playlists, 1):
        collect(spotify_utils.get_playlist_tracks(sp, playlist["id"]), playlist["name"])
        yield _progress("spotify", index, total, f"Playlist {index} of {len(playlists)}")
    collect(spotify_utils.get_user_liked_songs(sp), "Liked Songs")
    yield _progress("spotify", len(playlists) + 1, total, "Read Liked Songs.")
    for index, term in enumerate(("short_term", "medium_term", "long_term"), len(playlists) + 2):
        label = f"Top Tracks ({term})"
        collect(spotify_utils.get_user_top_tracks(sp, term), label)
        yield _progress("spotify", index, total, f"Read {label}.")


def _add_features(features, rows, requested, id_key):
    for row in rows:
        track_id = row.get(id_key)
        if track_id in requested:
            values = {column: library_db.finite_number(row.get(column)) for column in library_db.AUDIO_COLUMNS}
            if any(value is not None for value in values.values()):
                features.setdefault(track_id, values)


def _fallback(tracks, features):
    total = len(tracks)
    if not total:
        return
    budget = library_db.finite_number(os.getenv("IMPORT_FALLBACK_SECONDS", "60"))
    policy = FallbackRequests(max(0, budget) if budget is not None else 60)
    ordered = iter(sorted(tracks, key=lambda track: track["popularity"], reverse=True))
    attempted = 0
    limit_reported = False

    def fetch(track):
        return reccobeats_utils.get_reccobeats_features(
            track["spotify_track_id"], track["track_name"], track["artists"], {}, get=policy.get,
        )

    pool = ThreadPoolExecutor(max_workers=FALLBACK_WORKERS)
    pending = {}
    try:
        yield _progress("features", 0, total, "Looking up tracks missing audio features.")
        while True:
            while policy.remaining() and not policy.stop.is_set() and len(pending) < FALLBACK_WORKERS:
                track = next(ordered, None)
                if track is None:
                    break
                pending[pool.submit(fetch, track)] = track["spotify_track_id"]
            if not pending:
                return
            if not policy.remaining() or policy.stop.is_set():
                policy.stop.set()
                if not limit_reported:
                    yield _progress("features", attempted, total, "Finishing outstanding audio feature requests.")
                    limit_reported = True
            interval = FALLBACK_HEARTBEAT if policy.stop.is_set() else min(FALLBACK_HEARTBEAT, policy.remaining())
            completed, _ = wait(pending, timeout=interval, return_when=FIRST_COMPLETED)
            for future in completed:
                track_id = pending.pop(future)
                attempted += 1
                try:
                    result = future.result()
                    if result is not None:
                        _add_features(features, result.to_dict("records"), {track_id}, "Track ID")
                except FallbackStopped:
                    continue
                except Exception as error:
                    logger.info("ReccoBeats fallback lookup failed (%s).", type(error).__name__)
            yield _progress("features", attempted, total, f"Fallback checked {attempted} of {total} tracks.")
    finally:
        policy.stop.set()
        pool.shutdown(wait=False, cancel_futures=True)


def run(sp, user_id, display_name):
    started = monotonic()
    tracks = {}
    yield from _track_metadata(sp, tracks)
    phase_start = monotonic()
    seconds = {"spotify": phase_start - started}
    features = {}
    yield _progress("features", 0, len(tracks), "Checking the catalog for audio features.")
    _add_features(features, library_db.catalog_features(list(tracks)), tracks, "spotify_track_id")
    missing = [track_id for track_id in tracks if track_id not in features]
    seconds["cache_lookup"] = monotonic() - phase_start

    phase_start = monotonic()
    for index in range(0, len(missing), config.BATCH_SIZE):
        batch = missing[index:index + config.BATCH_SIZE]
        try:
            result = reccobeats_utils.get_features_from_recco_batch(batch)
            if result is not None:
                _add_features(features, result.to_dict("records"), set(batch), "Track ID")
        except Exception as error:
            logger.info("ReccoBeats batch lookup failed (%s).", type(error).__name__)
        done = index + len(batch)
        yield _progress("features", done, len(missing), f"Batch checked {done} of {len(missing)} tracks.")
    seconds["batch"] = monotonic() - phase_start

    phase_start = monotonic()
    yield from _fallback([track for track_id, track in tracks.items() if track_id not in features], features)
    seconds["fallback"] = monotonic() - phase_start
    rows = [{**track, **features[track_id]} for track_id, track in tracks.items() if track_id in features]

    yield _progress("saving", 0, len(rows), "Saving your library.")
    phase_start = monotonic()
    added, catalog_added = library_db.store_import(user_id, display_name, rows, rows)
    finished = monotonic()
    seconds.update(store=finished - phase_start, total=finished - started)
    yield {"stage": "done", "summary": {
        "found": len(tracks), "added": added, "already_saved": len(rows) - added,
        "skipped_no_features": len(tracks) - len(rows), "catalog_added": catalog_added,
        "seconds": {stage: round(value, 3) for stage, value in seconds.items()},
    }}
