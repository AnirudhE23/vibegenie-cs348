"""Prepare the Stage 2 demo library and its user foreign key."""

import argparse
import sys
from contextlib import closing

FIND_USERS = """
SELECT spotify_user_id FROM users
WHERE spotify_user_id <> 'vibegenie_demo'
ORDER BY spotify_user_id
"""

COUNTS = """
SELECT (SELECT COUNT(*) FROM users),
       COUNT(*),
       COUNT(*) FILTER (WHERE spotify_user_id = %(source)s),
       COUNT(*) FILTER (WHERE spotify_user_id = 'vibegenie_demo'),
       COUNT(DISTINCT playlist_name) FILTER (WHERE spotify_user_id = 'vibegenie_demo')
FROM user_tracks
"""

SEED_USER = """
INSERT INTO users (spotify_user_id, display_name)
SELECT 'vibegenie_demo', 'VibeGenie Demo'
WHERE NOT EXISTS (
    SELECT 1 FROM users WHERE spotify_user_id = 'vibegenie_demo'
)
ON CONFLICT (spotify_user_id) DO NOTHING
"""

SEED_TRACKS = """
INSERT INTO user_tracks (
    spotify_user_id, spotify_track_id, track_name, artists, acousticness,
    danceability, energy, instrumentalness, key_value, liveness, loudness,
    mode_value, speechiness, tempo, valence, playlist_name, added_at
)
SELECT 'vibegenie_demo', source.spotify_track_id, source.track_name,
       source.artists, source.acousticness, source.danceability, source.energy,
       source.instrumentalness, source.key_value, source.liveness,
       source.loudness, source.mode_value, source.speechiness, source.tempo,
       source.valence, source.playlist_name, source.added_at
FROM user_tracks AS source
WHERE source.spotify_user_id = %(source)s
  AND NOT EXISTS (
      SELECT 1 FROM user_tracks AS demo
      WHERE demo.spotify_user_id = 'vibegenie_demo'
        AND demo.spotify_track_id = source.spotify_track_id
  )
ON CONFLICT (spotify_user_id, spotify_track_id) DO NOTHING
"""

RESET_DEMO = "DELETE FROM user_tracks WHERE spotify_user_id = 'vibegenie_demo'"

COUNT_ORPHANS = """
SELECT COUNT(*)
FROM user_tracks AS track
WHERE NOT EXISTS (
    SELECT 1 FROM users WHERE users.spotify_user_id = track.spotify_user_id
)
"""

FIND_FK = """
SELECT oid, conname, contype, conrelid::regclass::text,
       confrelid::regclass::text, convalidated, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'user_tracks'::regclass AND conname = 'user_tracks_user_fk'
"""

ADD_FK = """
ALTER TABLE user_tracks
  ADD CONSTRAINT user_tracks_user_fk
  FOREIGN KEY (spotify_user_id) REFERENCES users (spotify_user_id) ON DELETE CASCADE
"""


def print_counts(label, counts):
    users, tracks, source_tracks, demo_tracks, demo_collections = counts
    print(
        f"{label}: users={users}, user_tracks={tracks}, "
        f"source_tracks={source_tracks}, demo_tracks={demo_tracks}, "
        f"demo_collections={demo_collections}",
        flush=True,
    )


def run_action(cursor, action, requested_source):
    cursor.execute(FIND_USERS)
    candidates = [row[0] for row in cursor.fetchall()]
    if requested_source is None and len(candidates) == 1:
        source = candidates[0]
    elif requested_source in candidates:
        source = requested_source
    else:
        raise ValueError("Specify --source with an existing non-demo Spotify user ID.")

    params = {"source": source}
    cursor.execute(COUNTS, params)
    before = cursor.fetchone()
    print(f"Source user: {source}", flush=True)
    print_counts("Before", before)

    if action == "add_fk":
        cursor.execute(COUNT_ORPHANS)
        orphan_count = cursor.fetchone()[0]
        if orphan_count:
            raise ValueError(f"Cannot add foreign key: {orphan_count} orphaned tracks.")

        cursor.execute(FIND_FK)
        existing = cursor.fetchone()
        if existing is None:
            cursor.execute(ADD_FK)
            cursor.execute(FIND_FK)
        constraint = cursor.fetchone() if existing is None else existing
        if not constraint or not constraint[5] or constraint[6] != (
            "FOREIGN KEY (spotify_user_id) REFERENCES users(spotify_user_id) ON DELETE CASCADE"
        ):
            raise ValueError("The named constraint does not match the validated foreign key.")
        result = f"pg_constraint (oid, name, type, table, referenced table, validated, definition): {constraint}"
    else:
        deleted = 0
        if action == "reset_demo":
            cursor.execute(RESET_DEMO)
            deleted = cursor.rowcount
        cursor.execute(SEED_USER)
        users_inserted = cursor.rowcount
        cursor.execute(SEED_TRACKS, params)
        result = (
            f"Demo users inserted={users_inserted}, demo tracks inserted={cursor.rowcount}, "
            f"demo tracks deleted={deleted}"
        )

    cursor.execute(COUNTS, params)
    after = cursor.fetchone()
    if after[2] != before[2]:
        raise ValueError("The source track count changed during this action.")
    return result, after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    for action in ("seed", "reset-demo", "add-fk"):
        actions.add_argument(f"--{action}", action="store_true")
    parser.add_argument("--source", help="Spotify user ID to use as the source")
    args = parser.parse_args()
    action = "add_fk" if args.add_fk else "reset_demo" if args.reset_demo else "seed"

    try:
        import psycopg2
        from database import db
    except ImportError:
        print("Cannot load the project's database dependencies.", file=sys.stderr)
        return 1

    try:
        with closing(psycopg2.connect(**db.connection_params, connect_timeout=15)) as conn:
            with conn, conn.cursor() as cursor:
                result, after = run_action(cursor, action, args.source)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    except psycopg2.Error as error:
        # Driver error text can include connection details. Report only safe metadata.
        print(
            f"Database action failed: {type(error).__name__}, "
            f"SQLSTATE={error.pgcode or 'unavailable'}.",
            file=sys.stderr,
        )
        return 1

    print(result)
    print_counts("After commit", after)
    return 0


if __name__ == "__main__":
    sys.exit(main())
