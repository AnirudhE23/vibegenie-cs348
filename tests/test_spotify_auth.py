from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from spotipy.exceptions import SpotifyOauthError

import api
import spotify_auth


@pytest.fixture
def auth_client(monkeypatch):
    monkeypatch.setattr(api.library_db, "open_pool", lambda: None)
    monkeypatch.setattr(api.library_db, "close_pool", lambda: None)
    with TestClient(api.app, follow_redirects=False) as client:
        yield client


@pytest.fixture
def login_state(monkeypatch):
    monkeypatch.setenv("CLIENT_ID", "test-client")
    monkeypatch.setenv("CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("SPOTIPY_REDIRECT_URI", "http://127.0.0.1:5173/api/auth/callback")

    def start(client):
        response = client.get("/api/auth/login", follow_redirects=False)
        assert response.status_code == 303
        authorize_url = urlsplit(response.headers["Location"])
        assert (authorize_url.scheme, authorize_url.netloc, authorize_url.path) == (
            "https", "accounts.spotify.com", "/authorize",
        )
        query = parse_qs(authorize_url.query)
        assert query["show_dialog"][0].lower() == "true"
        return query["state"][0]

    return start


def test_session_gate_logout_and_tampered_cookie(auth_client):
    assert auth_client.get("/api/me").status_code == 401
    assert auth_client.get("/api/library").status_code == 401
    assert auth_client.post("/api/auth/demo", headers={"Origin": "https://example.org"}).status_code == 403
    started = auth_client.post("/api/auth/demo", headers={"Origin": "http://testserver"})
    assert started.json()["mode"] == "demo"
    assert "httponly" in started.headers["set-cookie"].lower()
    assert "samesite=lax" in started.headers["set-cookie"].lower()
    assert "max-age=1209600" in started.headers["set-cookie"].lower()
    assert auth_client.get("/api/me").json() == started.json()
    assert auth_client.post("/api/auth/logout").status_code == 204
    assert auth_client.get("/api/me").status_code == 401
    auth_client.cookies.set("vibegenie_session", "tampered")
    assert auth_client.get("/api/me").status_code == 401


def test_production_session_cookie_requires_https(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "test-signing-key")
    app = FastAPI()
    spotify_auth.configure_sessions(app)
    app.include_router(spotify_auth.router)
    with TestClient(app, base_url="https://testserver") as client:
        started = client.post("/api/auth/demo")
        assert "; secure" in started.headers["set-cookie"].lower()
        assert client.get("/api/me").status_code == 200
        assert client.get("http://testserver/api/me").status_code == 401


def test_invalid_state_and_denied_consent(auth_client, login_state):
    state = login_state(auth_client)
    assert auth_client.get("/api/auth/callback", params={"state": "wrong", "code": "unused"}).headers[
        "Location"
    ] == "/?auth_error=invalid_state"
    assert auth_client.get("/api/auth/callback", params={"state": state, "code": "unused"}).headers[
        "Location"
    ] == "/?auth_error=invalid_state"
    state = login_state(auth_client)
    assert auth_client.get("/api/auth/callback", params={"state": state, "error": "access_denied"}).headers[
        "Location"
    ] == "/?auth_error=denied"
    assert auth_client.get("/api/me").status_code == 401


def test_repeated_spotify_callback_upserts_throwaway_user(client, test_user_id, login_state, monkeypatch):
    def exchange(oauth, code, *, as_dict, check_cache):
        assert code == "test-code"
        assert as_dict is False and check_cache is False
        oauth.cache_handler.save_token_to_cache({"access_token": "test-token"})
        return "test-token"

    monkeypatch.setattr(spotify_auth.SpotifyOAuth, "get_access_token", exchange)
    monkeypatch.setattr(
        spotify_auth, "Spotify",
        lambda **kwargs: SimpleNamespace(current_user=lambda: {"id": test_user_id, "display_name": "Spotify Test"}),
    )
    for _ in range(2):
        response = client.get(
            "/api/auth/callback",
            params={"state": login_state(client), "code": "test-code"},
            follow_redirects=False,
        )
        assert response.headers["Location"] == "/"
        assert client.get("/api/me").json() == {
            "user_id": test_user_id, "display_name": "Spotify Test", "mode": "spotify",
        }

    def find_users(cursor):
        cursor.execute("SELECT display_name FROM users WHERE spotify_user_id = %s", (test_user_id,))
        return cursor.fetchall()

    assert api.library_db.execute(find_users) == [{"display_name": "Spotify Test"}]


def test_spotify_dependency_refresh_and_demo_restriction(monkeypatch):
    request = SimpleNamespace(session={"user_id": "vibegenie_test_mock", "mode": "demo"})
    with pytest.raises(spotify_auth.HTTPException) as error:
        spotify_auth.get_spotify_client(request)
    assert error.value.status_code == 403

    request.session.update(mode="spotify", spotify_token={"access_token": "expired"})

    def validate(cache, token):
        assert token["access_token"] == "expired"
        refreshed = {"access_token": "refreshed"}
        cache.save_token_to_cache(refreshed)
        return refreshed

    def oauth(cache):
        return SimpleNamespace(validate_token=lambda token: validate(cache, token))

    monkeypatch.setattr(spotify_auth, "spotify_oauth", oauth)
    assert spotify_auth.get_spotify_client(request)
    assert request.session["spotify_token"]["access_token"] == "refreshed"

    def fail(token):
        raise SpotifyOauthError("invalid_grant")

    monkeypatch.setattr(spotify_auth, "spotify_oauth", lambda cache: SimpleNamespace(validate_token=fail))
    with pytest.raises(spotify_auth.HTTPException) as error:
        spotify_auth.get_spotify_client(request)
    assert error.value.status_code == 401
    assert request.session == {}
