"""Compare PostgreSQL snapshots using two connections and one disposable library."""

from contextlib import closing
from uuid import uuid4

import psycopg2

from database import db


COUNT = "SELECT count(*) FROM user_tracks WHERE spotify_user_id = %s"
TOTALS = """
    SELECT (SELECT count(*) FROM users),
           (SELECT count(*) FROM tracks),
           (SELECT count(*) FROM user_tracks)
"""


def account_count(cursor, user):
    cursor.execute(COUNT, (user,))
    return cursor.fetchone()[0]


def demonstrate(reader, writer, user, track, isolation):
    # `isolation` comes from the two fixed values in main().
    with reader, reader.cursor() as a:
        a.execute(f"SET TRANSACTION ISOLATION LEVEL {isolation} READ ONLY")
        before = account_count(a, user)
        with writer, writer.cursor() as b:
            b.execute("""
                INSERT INTO user_tracks (spotify_user_id, spotify_track_id, track_name, playlist_name)
                VALUES (%s, %s, %s, %s)
            """, (user, track, "Isolation Demo Track", "Isolation Demo"))
        after = account_count(a, user)
    print(f"{isolation}")
    print(f"  Session A counts {before} before Session B commits.")
    print("  Session B inserts one saved track and commits.")
    print(f"  Session A counts {after} in the same transaction.")
    return before, after


def database_counts(cursor):
    cursor.execute(TOTALS)
    users, catalog, saved = cursor.fetchone()
    return f"users={users}, tracks={catalog}, user_tracks={saved}"


def main():
    user = f"vibegenie_test_{uuid4().hex}"
    config = {**db.connection_params, "connect_timeout": 15}
    try:
        with closing(psycopg2.connect(**config)) as reader, closing(psycopg2.connect(**config)) as writer:
            with writer, writer.cursor() as cursor:
                before = database_counts(cursor)
                print(f"Before: {before}")
                cursor.execute("SHOW default_transaction_isolation")
                print(f"Default isolation: {cursor.fetchone()[0]}")
                cursor.execute(
                    "INSERT INTO users (spotify_user_id, display_name) VALUES (%s, %s)",
                    (user, "Isolation Demo"),
                )

            track = f"vgtest_{uuid4().hex}"
            try:
                committed = demonstrate(reader, writer, user, track, "READ COMMITTED")
                with writer, writer.cursor() as cursor:
                    cursor.execute("DELETE FROM user_tracks WHERE spotify_user_id = %s", (user,))
                repeatable = demonstrate(reader, writer, user, track, "REPEATABLE READ")
            finally:
                with writer, writer.cursor() as cursor:
                    cursor.execute("DELETE FROM users WHERE spotify_user_id = %s", (user,))

            with writer, writer.cursor() as cursor:
                after = database_counts(cursor)
                print(f"After:  {after}")
                cursor.execute("SELECT count(*) FROM users WHERE spotify_user_id = %s", (user,))
                remaining_users = cursor.fetchone()[0]
                remaining_tracks = account_count(cursor, user)
            print(f"Remaining throwaway rows: users={remaining_users}, user_tracks={remaining_tracks}.")
            if committed != (0, 1) or repeatable != (0, 0) or remaining_users or remaining_tracks:
                print("Unexpected snapshot or cleanup result.")
                return 1
            if before == after:
                print("All three table counts returned to baseline.")
            else:
                print("Shared table counts changed during the run. The throwaway rows are gone.")
    except psycopg2.Error as error:
        print(f"Isolation demo failed ({type(error).__name__}, SQLSTATE {error.pgcode or 'unavailable'}).")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
