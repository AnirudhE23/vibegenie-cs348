"""Measure the application's read queries without changing database rows."""

from contextlib import closing
from hashlib import sha256
from unittest.mock import patch

import psycopg2

import library_db


DEMO_USER = "vibegenie_demo"
SEARCH_TERMS = ("Ravyn Lenae", "love", "lo")


class ExplainCursor:
    """Run the real library SQL through EXPLAIN in a read-only transaction."""

    def __init__(self, cursor):
        self.cursor = cursor

    def execute(self, sql, params=None):
        if sql.startswith("SET TRANSACTION"):
            return
        self.cursor.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params)
        for (line,) in self.cursor.fetchall():
            print(line)
        self.cursor.execute(sql, params)

    def fetchall(self):
        return self.cursor.fetchall()

    def fetchone(self):
        return self.cursor.fetchone()


def capture(cursor):
    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    cursor.execute("""
        SELECT (SELECT count(*) FROM users), (SELECT count(*) FROM tracks),
               count(*), count(*) FILTER (WHERE spotify_user_id = %s)
        FROM user_tracks
    """, (DEMO_USER,))
    users, tracks, saved, demo = cursor.fetchone()
    print(f"Rows: users={users}, tracks={tracks}, user_tracks={saved}, demo_tracks={demo}")
    cursor.execute("""
        SELECT tablename, indexname FROM pg_indexes
        WHERE schemaname = current_schema() AND tablename IN ('users', 'tracks', 'user_tracks')
        ORDER BY tablename, indexname
    """)
    for table, index in cursor.fetchall():
        print(f"{table}: {index}")

    explain = ExplainCursor(cursor)
    with patch.object(library_db, "execute", lambda operation: operation(explain)):
        print("\nLibrary list")
        library_db.list_library(DEMO_USER)
        print("\nCollections")
        library_db.list_collections(DEMO_USER)
        print("\nReport by collection (rows and summary)")
        library_db.run_report(DEMO_USER, {"collection": "Top Tracks (long_term)"})
        print("\nReport by energy (rows and summary)")
        library_db.run_report(DEMO_USER, {"min_energy": 0.20, "max_energy": 0.80})
        for term in SEARCH_TERMS:
            print(f"\nCatalog search: {term}")
            rows = library_db.search_catalog(DEMO_USER, term, 10)
            ids = ",".join(row[0] for row in rows)
            print(f"Ordered result IDs SHA-256: {sha256(ids.encode()).hexdigest()}")

    print("\nUser lookup")
    explain.execute("SELECT id FROM users WHERE spotify_user_id = %s", (DEMO_USER,))
    cursor.fetchall()
    print("\nImport cache lookup (demo track IDs)")
    cursor.execute("SELECT spotify_track_id FROM user_tracks WHERE spotify_user_id = %s", (DEMO_USER,))
    ids = [row[0] for row in cursor.fetchall()]
    explain.execute("SELECT * FROM tracks WHERE spotify_track_id = ANY(%s)", (ids,))


def main():
    try:
        with closing(psycopg2.connect(**library_db.db.connection_params, connect_timeout=15)) as conn:
            with conn, conn.cursor() as cursor:
                capture(cursor)
    except psycopg2.Error as error:
        print(f"Plan capture failed: {type(error).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
