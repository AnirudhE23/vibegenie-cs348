from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg2.errors import NotNullViolation

import api
import library_db


@pytest.fixture
def transaction_tracks(client):
    rows = [{
        "spotify_track_id": f"vgtest_{uuid4().hex}",
        "track_name": f"Transaction Test {index}",
        "artists": "Test Artist",
        "playlist_name": "Test Collection",
        "energy": 0.5,
    } for index in (1, 2)]
    try:
        yield rows
    finally:
        ids = [row["spotify_track_id"] for row in rows]
        library_db.execute(lambda cursor: cursor.execute(
            "DELETE FROM tracks WHERE spotify_track_id = ANY(%s)", (ids,),
        ))


def _counts(user, rows):
    ids = [row["spotify_track_id"] for row in rows]

    def query(cursor):
        cursor.execute("""
            SELECT (SELECT count(*) FROM users WHERE spotify_user_id = %s) AS users,
                   (SELECT count(*) FROM user_tracks WHERE spotify_user_id = %s) AS saved,
                   (SELECT count(*) FROM tracks WHERE spotify_track_id = ANY(%s)) AS catalog
        """, (user, user, ids))
        return cursor.fetchone()

    return library_db.execute(query)


def _overlap_transactions(monkeypatch):
    """Release both requests once they each have an open PostgreSQL transaction."""
    both_started = Barrier(2, timeout=20)
    execute = library_db.execute

    def execute_together(operation):
        def synchronized(cursor):
            cursor.execute("SET LOCAL statement_timeout = '20s'")
            both_started.wait()
            return operation(cursor)
        return execute(synchronized)

    monkeypatch.setattr(library_db, "execute", execute_together)


def test_failed_saved_batch_rolls_back_all_three_tables(test_user_id, transaction_tracks):
    # Remove only the fixture's user so the production upsert must insert a user.
    library_db.execute(lambda cursor: cursor.execute(
        "DELETE FROM users WHERE spotify_user_id = %s", (test_user_id,),
    ))
    invalid_saved = {**transaction_tracks[0], "spotify_track_id": None}
    with pytest.raises(NotNullViolation) as failure:
        library_db.store_import(test_user_id, "Rollback Test", transaction_tracks, [invalid_saved])

    assert failure.value.diag.table_name == "user_tracks"
    assert failure.value.diag.column_name == "spotify_track_id"
    assert _counts(test_user_id, transaction_tracks) == {"users": 0, "saved": 0, "catalog": 0}


def test_concurrent_imports_save_once_and_rerun_adds_nothing(test_user_id, transaction_tracks, monkeypatch):
    def import_tracks():
        return library_db.store_import(test_user_id, "Concurrent Import Test", transaction_tracks, transaction_tracks)

    with monkeypatch.context() as patch, ThreadPoolExecutor(max_workers=2) as workers:
        _overlap_transactions(patch)
        first = workers.submit(import_tracks)
        second = workers.submit(import_tracks)
        assert sorted((first.result(), second.result())) == [[0, 0], [2, 2]]

    assert import_tracks() == [0, 0]
    assert _counts(test_user_id, transaction_tracks) == {"users": 1, "saved": 2, "catalog": 2}


def test_parallel_add_requests_return_created_and_conflict(client, test_user_id, transaction_tracks, monkeypatch):
    assert library_db.store_import(test_user_id, "Concurrent Add Test", transaction_tracks, []) == [0, 2]
    body = {"spotify_track_id": transaction_tracks[0]["spotify_track_id"], "collection": "Concurrent Add"}

    # The first client owns app startup. The second has its own cookies and
    # connection to the ASGI app. Both authenticate as the fixture user.
    with monkeypatch.context() as patch, ThreadPoolExecutor(max_workers=2) as workers:
        _overlap_transactions(patch)
        other_session = TestClient(api.app)
        try:
            first = workers.submit(client.post, "/api/library", json=body)
            second = workers.submit(other_session.post, "/api/library", json=body)
            responses = {response.status_code: response.json() for response in (first.result(), second.result())}
        finally:
            other_session.close()

    assert responses.keys() == {201, 409}
    assert responses[201]["spotify_track_id"] == body["spotify_track_id"]
    assert responses[409]["detail"] == "Already in your library"
    assert _counts(test_user_id, transaction_tracks) == {"users": 1, "saved": 1, "catalog": 2}
