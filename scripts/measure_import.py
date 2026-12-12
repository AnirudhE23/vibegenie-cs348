"""Measure import using a disposable library and read-only source samples."""

import argparse
import json
from contextlib import redirect_stdout
from io import StringIO
from time import perf_counter
from uuid import uuid4

import psycopg2
from requests import RequestException

import config
import library_db
import reccobeats_utils


def measure_legacy_storage(user, rows):
    library_db.upsert_user(user, "VibeGenie Import Benchmark")
    start = perf_counter()
    with redirect_stdout(StringIO()):
        results = [
            library_db.db.add_user_track(user, {
                **row, "track_id": row["spotify_track_id"], "key": row["key_value"], "mode": row["mode_value"],
            }, "Benchmark")
            for row in rows[:50]
        ]
    elapsed = perf_counter() - start
    if not results or not all(results):
        raise RuntimeError("Legacy storage sample failed.")
    print(f"Legacy storage: {len(results)} rows in {elapsed:.3f} s.", flush=True)
    print(f"Legacy storage projection for 338 rows: {elapsed * 338 / len(results):.3f} s.", flush=True)


def measure_provider(rows):
    ids = [row["spotify_track_id"] for row in rows]
    found = set()
    failures = 0
    start = perf_counter()
    for index in range(0, len(ids), config.BATCH_SIZE):
        try:
            features = reccobeats_utils.get_features_from_recco_batch(ids[index:index + config.BATCH_SIZE])
            if features is not None:
                found.update(features["Track ID"])
        except (RequestException, ValueError):
            failures += 1
    print(f"ReccoBeats batch: {len(found)}/{len(ids)} IDs in {perf_counter() - start:.3f} s"
          f" ({failures} batch exceptions).", flush=True)

    misses = [row for row in rows if row["spotify_track_id"] not in found][:10]
    sample = misses or rows[:10]
    matched = 0
    start = perf_counter()
    for row in sample:
        try:
            features = reccobeats_utils.get_reccobeats_features(
                row["spotify_track_id"], row["track_name"], row["artists"], {},
            )
            matched += features is not None and not features.empty
        except (RequestException, ValueError):
            continue
    elapsed = perf_counter() - start
    print(f"Legacy sequential fallback: {matched}/{len(sample)} matched in {elapsed:.3f} s.", flush=True)
    misses_count = len(ids) - len(found)
    print(f"Sequential fallback projection for {misses_count} batch misses: "
          f"{elapsed * misses_count / len(sample):.3f} s. Legacy catalog expansion excluded.", flush=True)


class CachedSpotifySample:
    """Replay existing metadata without Spotify authentication or provider traffic."""

    def __init__(self, rows):
        self.items = [{"track": {
            "id": row["spotify_track_id"], "name": row["track_name"], "artists": [{"name": row["artists"] or ""}],
        }} for row in rows]

    def current_user_playlists(self, *, limit):
        return {"items": []}

    def current_user_saved_tracks(self, *, limit, offset):
        return {"items": self.items[offset:offset + limit], "total": len(self.items)}

    def current_user_top_tracks(self, *, limit, time_range):
        return {"items": []}


def measure_current_import(user, rows):
    from import_service import run

    cached = library_db.catalog_features([row["spotify_track_id"] for row in rows])
    cached_ids = {row["spotify_track_id"] for row in cached if any(
        library_db.finite_number(row[column]) is not None for column in library_db.AUDIO_COLUMNS
    )}
    sample = [row for row in rows if row["spotify_track_id"] in cached_ids]
    if not sample:
        raise RuntimeError("No tracks with cached audio features for the replay.")
    expected = len(sample)
    sp = CachedSpotifySample(sample)
    for label, new in (("First", expected), ("Re-import", 0)):
        summary = list(run(sp, user, "VibeGenie Import Benchmark"))[-1]["summary"]
        if summary["added"] != new or summary["catalog_added"] or summary["skipped_no_features"]:
            raise RuntimeError("Cache-only replay changed unexpected row counts.")
        print(f"{label} cache-only replay: {json.dumps(summary)}", flush=True)

    if expected < 338:
        def additional_sample(cursor):
            cursor.execute(
                f"SELECT spotify_track_id, track_name, artists, popularity, {library_db.AUDIO_FIELDS} "
                "FROM tracks WHERE energy IS NOT NULL AND NOT (spotify_track_id = ANY(%s)) "
                "ORDER BY spotify_track_id LIMIT %s",
                (list(cached_ids), 338 - expected),
            )
            return cursor.fetchall()
        sample.extend(library_db.execute(additional_sample))
    for row in sample:
        row["playlist_name"] = "Benchmark"

    storage_user = f"vibegenie_test_{uuid4().hex}"
    try:
        start = perf_counter()
        added, catalog_added = library_db.store_import(storage_user, "VibeGenie Storage Benchmark", sample, sample)
        elapsed = perf_counter() - start
        if added != len(sample) or catalog_added:
            raise RuntimeError("Bulk storage changed unexpected row counts.")
        print(f"Bulk storage: {added} rows in {elapsed:.3f} s; {catalog_added} catalog rows added.", flush=True)
    finally:
        delete_user(storage_user)


def delete_user(user):
    library_db.execute(lambda cursor: cursor.execute("DELETE FROM users WHERE spotify_user_id = %s", (user,)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-user", default="vibegenie_demo", help="Library sampled read-only.")
    parser.add_argument("--skip-provider", action="store_true", help="Measure storage only.")
    parser.add_argument("--after", action="store_true", help="Replay the sample through the new import with cached features.")
    args = parser.parse_args()
    user = f"vibegenie_test_{uuid4().hex}"
    try:
        library_db.open_pool()
        rows = sorted(library_db.list_feature_rows(args.source_user), key=lambda row: row["spotify_track_id"])[:338]
        if not rows:
            print("The source library contains no sample tracks.")
            return 1
        try:
            if args.after:
                measure_current_import(user, rows)
            else:
                measure_legacy_storage(user, rows)
        finally:
            delete_user(user)
        if not args.after and not args.skip_provider:
            measure_provider(rows)
    except psycopg2.Error as error:
        print(f"Import benchmark failed ({type(error).__name__}).")
        return 1
    except RuntimeError:
        print("Import benchmark stopped after an unexpected storage or replay result.")
        return 1
    finally:
        library_db.close_pool()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
