"""SQL operations for the per-user library."""

import math
from threading import BoundedSemaphore

from psycopg2 import InterfaceError, OperationalError
from psycopg2.extras import RealDictCursor, execute_values
from psycopg2.pool import ThreadedConnectionPool

from database import db

COLUMNS = (
    "id, spotify_track_id, track_name, artists, playlist_name AS collection, "
    "energy, danceability, valence, tempo, acousticness, instrumentalness, "
    "liveness, loudness, speechiness, key_value, mode_value, added_at"
)
AUDIO_COLUMNS = (
    "acousticness", "danceability", "energy", "instrumentalness", "key_value",
    "liveness", "loudness", "mode_value", "speechiness", "tempo", "valence",
)
AUDIO_FIELDS = ", ".join(AUDIO_COLUMNS)
UPSERT_USER = """
    INSERT INTO users (spotify_user_id, display_name) VALUES (%s, %s)
    ON CONFLICT (spotify_user_id) DO UPDATE SET display_name = EXCLUDED.display_name
"""
INSERT_CATALOG = f"""
    INSERT INTO tracks (spotify_track_id, track_name, artists, popularity, {AUDIO_FIELDS})
    VALUES %s ON CONFLICT (spotify_track_id) DO NOTHING RETURNING id
"""
INSERT_SAVED = f"""
    INSERT INTO user_tracks (spotify_user_id, spotify_track_id, track_name, artists, playlist_name, {AUDIO_FIELDS})
    VALUES %s ON CONFLICT (spotify_user_id, spotify_track_id) DO NOTHING RETURNING id
"""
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
    execute(lambda cursor: cursor.execute(UPSERT_USER, (user_id, display_name)))


def catalog_features(track_ids):
    def query(cursor):
        cursor.execute(
            f"SELECT spotify_track_id, {AUDIO_FIELDS} FROM tracks WHERE spotify_track_id = ANY(%s)",
            (track_ids,),
        )
        return cursor.fetchall()
    return execute(query) if track_ids else []


def finite_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _import_text(value, limit=None):
    return value.replace("\0", "")[:limit] if value is not None else None


def store_import(user, display_name, catalog_rows, saved_rows):
    """Atomically insert fetched tracks. Existing catalog and saved rows win conflicts."""
    user = _import_text(user, 255)
    display_name = _import_text(display_name, 255)
    catalog_values = []
    for row in sorted(catalog_rows, key=lambda row: row["spotify_track_id"]):
        popularity = finite_number(row.get("popularity"))
        catalog_values.append((
            _import_text(row["spotify_track_id"], 255), _import_text(row.get("track_name"), 500),
            _import_text(row.get("artists")),
            int(popularity) if popularity is not None and -(2**31) <= popularity < 2**31 else None,
            *(finite_number(row.get(column)) for column in AUDIO_COLUMNS),
        ))
    saved_values = [
        (user, _import_text(row["spotify_track_id"], 255), _import_text(row.get("track_name"), 500),
         _import_text(row.get("artists")), _import_text(row.get("playlist_name"), 500),
         *(finite_number(row.get(column)) for column in AUDIO_COLUMNS))
        for row in sorted(saved_rows, key=lambda row: row["spotify_track_id"])
    ]

    def transaction(cursor):
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (user,))
        cursor.execute(UPSERT_USER, (user, display_name))
        catalog_added = execute_values(cursor, INSERT_CATALOG, catalog_values, fetch=True)
        added = execute_values(cursor, INSERT_SAVED, saved_values, fetch=True)
        return len(added), len(catalog_added)

    return execute(transaction)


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
