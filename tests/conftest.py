from contextlib import closing
from uuid import uuid4

import psycopg2
import pytest
from fastapi.testclient import TestClient

import api
from database import db


@pytest.fixture
def test_user_id():
    """Create an isolated user and delete it after the test, cascading to its tracks."""
    user_id = f"vibegenie_test_{uuid4().hex}"
    try:
        with closing(psycopg2.connect(**db.connection_params, connect_timeout=15)) as conn:
            with conn, conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO users (spotify_user_id, display_name) VALUES (%s, %s)",
                    (user_id, "VibeGenie Test"),
                )
        try:
            yield user_id
        finally:
            with closing(psycopg2.connect(**db.connection_params, connect_timeout=15)) as conn:
                with conn, conn.cursor() as cursor:
                    cursor.execute("DELETE FROM users WHERE spotify_user_id = %s", (user_id,))
    except psycopg2.Error as error:
        raise pytest.fail.Exception(
            f"Test user lifecycle failed ({type(error).__name__}, "
            f"SQLSTATE {error.pgcode or 'unavailable'}).",
            pytrace=False,
        ) from None


@pytest.fixture
def client(test_user_id, monkeypatch):
    monkeypatch.setitem(api.app.dependency_overrides, api.get_current_user_id, lambda: test_user_id)
    try:
        with TestClient(api.app) as test_client:
            yield test_client
    except psycopg2.Error as error:
        raise pytest.fail.Exception(
            f"Test API database connection failed ({type(error).__name__}, "
            f"SQLSTATE {error.pgcode or 'unavailable'}).",
            pytrace=False,
        ) from None
