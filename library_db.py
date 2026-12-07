"""SQL operations for the per-user library."""

import math
from threading import BoundedSemaphore

from psycopg2 import InterfaceError, OperationalError
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from database import db

COLUMNS = (
    "id, spotify_track_id, track_name, artists, playlist_name AS collection, "
    "energy, danceability, valence, tempo, acousticness, instrumentalness, "
    "liveness, loudness, speechiness, key_value, mode_value, added_at"
)
_pool = None
_slots = BoundedSemaphore(4)


def open_pool():
    global _pool
    _pool = ThreadedConnectionPool(1, 4, **db.connection_params, connect_timeout=15)
    try:
        execute(lambda cursor: cursor.execute("SELECT 1"))
    except Exception:
        close_pool()
        raise


def close_pool():
    global _pool
    if _pool is not None:
        _pool.closeall()
        _pool = None


def clean(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(item) for item in value]
    return value


def execute(operation):
    """Commit one operation, discard broken connections, and retry once."""
    if _pool is None:
        raise RuntimeError("Database pool is not open.")
    with _slots:
        for attempt in range(2):
            connection = None
            broken = False
            try:
                connection = _pool.getconn()
                with connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
                    result = operation(cursor)
                return clean(result)
            except (OperationalError, InterfaceError):
                broken = True
                if attempt == 1:
                    raise
            finally:
                if connection is not None:
                    _pool.putconn(connection, close=broken or bool(connection.closed))


def upsert_user(user_id, display_name):
    def query(cursor):
        cursor.execute(
            """
            INSERT INTO users (spotify_user_id, display_name)
            VALUES (%s, %s)
            ON CONFLICT (spotify_user_id) DO UPDATE SET display_name = EXCLUDED.display_name
            """,
            (user_id, display_name),
        )

    execute(query)


def list_library(user):
    def query(cursor):
        cursor.execute(
            f"SELECT {COLUMNS} FROM user_tracks WHERE spotify_user_id = %s "
            "ORDER BY added_at DESC, id DESC", (user,),
        )
        return cursor.fetchall()
    return execute(query)


def list_feature_rows(user):
    """Read saved audio features and metadata, including incomplete tracks."""
    def query(cursor):
        cursor.execute(
            "SELECT * FROM user_tracks WHERE spotify_user_id = %s ORDER BY added_at DESC",
            (user,),
        )
        return cursor.fetchall()

    return execute(query)


def search_catalog(user, q, limit):
    literal = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{literal}%"

    def query(cursor):
        cursor.execute(
            """SELECT t.spotify_track_id, t.track_name, t.artists,
                      t.energy, t.danceability, (ut.id IS NOT NULL) AS already_saved
               FROM tracks t LEFT JOIN user_tracks ut
                 ON ut.spotify_track_id = t.spotify_track_id AND ut.spotify_user_id = %s
               WHERE t.track_name ILIKE %s ESCAPE CHR(92) OR t.artists ILIKE %s ESCAPE CHR(92)
               ORDER BY t.popularity DESC NULLS LAST, t.spotify_track_id LIMIT %s""",
            (user, pattern, pattern, limit),
        )
        return cursor.fetchall()
    return execute(query)


def add_track(user, spotify_track_id, collection):
    def query(cursor):
        cursor.execute(
            f"""INSERT INTO user_tracks (
                spotify_user_id, spotify_track_id, track_name, artists,
                acousticness, danceability, energy, instrumentalness, key_value,
                liveness, loudness, mode_value, speechiness, tempo, valence, playlist_name)
            SELECT %s, t.spotify_track_id, t.track_name, t.artists,
                t.acousticness, t.danceability, t.energy, t.instrumentalness, t.key_value,
                t.liveness, t.loudness, t.mode_value, t.speechiness, t.tempo, t.valence, %s
            FROM tracks t WHERE t.spotify_track_id = %s
            ON CONFLICT (spotify_user_id, spotify_track_id) DO NOTHING
            RETURNING {COLUMNS}""",
            (user, collection, spotify_track_id),
        )
        row = cursor.fetchone()
        if row:
            return row, None
        cursor.execute("SELECT 1 FROM tracks WHERE spotify_track_id = %s", (spotify_track_id,))
        return None, "already_saved" if cursor.fetchone() else "not_found"
    return execute(query)


def update_collection(user, id, collection):
    def query(cursor):
        cursor.execute(
            f"UPDATE user_tracks SET playlist_name = %s "
            f"WHERE id = %s AND spotify_user_id = %s RETURNING {COLUMNS}",
            (collection, id, user),
        )
        return cursor.fetchone()
    return execute(query)


def delete_track(user, id):
    def query(cursor):
        cursor.execute(
            "DELETE FROM user_tracks WHERE id = %s AND spotify_user_id = %s RETURNING id",
            (id, user),
        )
        return cursor.fetchone()
    return execute(query)


def list_collections(user):
    def query(cursor):
        cursor.execute(
            """SELECT playlist_name AS name, COUNT(*) AS track_count FROM user_tracks
               WHERE spotify_user_id = %s AND playlist_name IS NOT NULL
               GROUP BY playlist_name ORDER BY playlist_name""", (user,),
        )
        return cursor.fetchall()
    return execute(query)


def run_report(user, filters):
    clauses = ["spotify_user_id = %s"]
    params = [user]
    for key, condition in (
        ("collection", "playlist_name = %s"),
        ("min_energy", "energy >= %s"), ("max_energy", "energy <= %s"),
        ("min_danceability", "danceability >= %s"),
        ("max_danceability", "danceability <= %s"),
    ):
        if filters.get(key) is not None:
            clauses.append(condition)
            params.append(filters[key])
    where = " AND ".join(clauses)

    def query(cursor):
        # Both queries see the same snapshot even if another request writes.
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        cursor.execute(
            f"SELECT {COLUMNS} FROM user_tracks WHERE {where} "
            "ORDER BY added_at DESC, id DESC", params,
        )
        rows = cursor.fetchall()
        cursor.execute(
            f"""SELECT COUNT(*) AS count, AVG(energy) AS avg_energy,
                AVG(danceability) AS avg_danceability, AVG(valence) AS avg_valence,
                AVG(tempo) AS avg_tempo FROM user_tracks WHERE {where}""", params,
        )
        return {"rows": rows, "summary": cursor.fetchone()}
    return execute(query)
