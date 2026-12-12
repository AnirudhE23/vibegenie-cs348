"""Spotify authorization and signed browser sessions."""

import os
import secrets
import time

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from psycopg2 import Error as DatabaseError
from requests.exceptions import RequestException
from spotipy import Spotify
from spotipy.cache_handler import CacheHandler, MemoryCacheHandler
from spotipy.exceptions import SpotifyException, SpotifyOauthError
from spotipy.oauth2 import SpotifyOAuth
from starlette.middleware.sessions import SessionMiddleware

import library_db


router = APIRouter(prefix="/api")
DEMO_USER_ID = "vibegenie_demo"
SESSION_MAX_AGE = 14 * 24 * 60 * 60
OAUTH_STATE_MAX_AGE = 10 * 60
SPOTIFY_SCOPE = (
    "user-read-private playlist-read-private playlist-read-collaborative "
    "user-library-read user-top-read playlist-modify-public playlist-modify-private"
)


class SessionTokenCache(CacheHandler):
    def __init__(self, session):
        self.session = session

    def get_cached_token(self):
        return self.session.get("spotify_token")

    def save_token_to_cache(self, token_info):
        self.session["spotify_token"] = token_info


def configure_sessions(app):
    production = os.getenv("APP_ENV") == "production" or bool(os.getenv("K_SERVICE"))
    secret_key = os.getenv("SESSION_SECRET")
    if production and not secret_key:
        raise RuntimeError("SESSION_SECRET must be configured in production.")
    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key or secrets.token_urlsafe(32),
        session_cookie="vibegenie_session",
        max_age=SESSION_MAX_AGE,
        same_site="lax",
        https_only=production,
    )


def spotify_oauth(cache_handler, state=None):
    client_id = os.getenv("CLIENT_ID")
    client_secret = os.getenv("CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI")
    if not all((client_id, client_secret, redirect_uri)):
        raise HTTPException(503, "Spotify sign-in is temporarily unavailable.")
    return SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=SPOTIFY_SCOPE,
        state=state,
        cache_handler=cache_handler,
        show_dialog=True,
        open_browser=False,
        requests_timeout=15,
    )


def get_current_user_id(request: Request, response: Response):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(401, "Sign in to continue.")
    response.headers["Cache-Control"] = "no-store"
    return user_id


def get_spotify_client(request: Request):
    if not request.session.get("user_id"):
        raise HTTPException(401, "Sign in to continue.")
    if request.session.get("mode") == "demo":
        raise HTTPException(403, "Connect with Spotify to use this feature.")
    cache = SessionTokenCache(request.session)
    oauth = spotify_oauth(cache)
    try:
        token = oauth.validate_token(cache.get_cached_token())
    except (SpotifyOauthError, RequestException, KeyError, TypeError, ValueError):
        token = None
    if not token or not token.get("access_token"):
        request.session.clear()
        raise HTTPException(401, "Your Spotify session expired. Sign in again.")
    return Spotify(auth_manager=oauth, requests_timeout=15)


def _redirect(location):
    return RedirectResponse(
        location, status_code=303,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


def _profile(session):
    return {key: session[key] for key in ("user_id", "display_name", "mode")}


def check_session_action_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "This session action must come from VibeGenie.")


@router.get("/auth/login")
def login(request: Request):
    state = secrets.token_urlsafe(32)
    try:
        oauth = spotify_oauth(MemoryCacheHandler(), state)
    except HTTPException:
        return _redirect("/?auth_error=unavailable")
    request.session["spotify_state"] = state
    request.session["spotify_state_expires"] = int(time.time()) + OAUTH_STATE_MAX_AGE
    return _redirect(oauth.get_authorize_url())


@router.get("/auth/callback")
def callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
    expected_state = request.session.pop("spotify_state", None)
    expires = request.session.pop("spotify_state_expires", 0)
    if (
        not state or not expected_state or time.time() >= expires
        or not secrets.compare_digest(state.encode(), expected_state.encode())
    ):
        return _redirect("/?auth_error=invalid_state")
    if error == "access_denied":
        return _redirect("/?auth_error=denied")
    if error or not code:
        return _redirect("/?auth_error=spotify_failed")

    token_cache = MemoryCacheHandler()
    try:
        oauth = spotify_oauth(token_cache, state)
        access_token = oauth.get_access_token(code, as_dict=False, check_cache=False)
        profile = Spotify(auth=access_token, requests_timeout=15).current_user()
        user_id = profile["id"]
        token = token_cache.get_cached_token()
        if not user_id or user_id == DEMO_USER_ID or not token:
            return _redirect("/?auth_error=spotify_failed")
        display_name = (profile.get("display_name") or user_id)[:255]
    except (HTTPException, SpotifyException, SpotifyOauthError, RequestException, KeyError, TypeError, ValueError):
        return _redirect("/?auth_error=spotify_failed")

    try:
        library_db.upsert_user(user_id, display_name)
    except DatabaseError:
        return _redirect("/?auth_error=library_unavailable")
    request.session.clear()
    request.session.update(
        user_id=user_id, display_name=display_name, mode="spotify", spotify_token=token
    )
    return _redirect("/")


@router.post("/auth/demo")
def start_demo(request: Request, response: Response):
    check_session_action_origin(request)
    request.session.clear()
    request.session.update(user_id=DEMO_USER_ID, display_name="VibeGenie Demo", mode="demo")
    response.headers["Cache-Control"] = "no-store"
    return _profile(request.session)


@router.post("/auth/logout", status_code=204)
def logout(request: Request):
    check_session_action_origin(request)
    request.session.clear()
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.get("/me")
def me(request: Request, response: Response):
    get_current_user_id(request, response)
    return _profile(request.session)
