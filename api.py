"""Stage 2 library API."""

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from anyio import CancelScope
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from psycopg2 import Error as DatabaseError
from starlette.concurrency import run_in_threadpool

import import_service
import library_db
import recommendations_service
from spotify_auth import (
    check_session_action_origin, configure_sessions, get_current_user_id,
    get_spotify_client, router as auth_router,
)
from spotify_utils import create_playlist_from_recommendations

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    try:
        library_db.open_pool()
    except DatabaseError:
        raise RuntimeError("Database unavailable during startup.") from None
    try:
        yield
    finally:
        library_db.close_pool()


app = FastAPI(title="VibeGenie Library API", lifespan=lifespan)
configure_sessions(app)
app.include_router(auth_router)


@app.exception_handler(DatabaseError)
async def database_error(request, error):
    return JSONResponse(status_code=503, content={"detail": "Database unavailable. Please retry."})


CurrentUser = Annotated[str, Depends(get_current_user_id)]
Collection = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
TrackId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Bound = Annotated[float | None, Query(ge=0, le=1, allow_inf_nan=False)]


class CollectionBody(BaseModel):
    collection: Collection


class AddTrackBody(CollectionBody):
    spotify_track_id: TrackId


Mood = Literal["High Energy", "Chill", "Focus", "Emotional", "Party", "Medium Energy"]
EnergyPreference = Literal["Match My Taste", "High Energy", "Medium Energy", "Low Energy", "Mixed"]
SpotifyTrackId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9]{22}$")]


class RecommendationBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    n: int = Field(default=20, ge=5, le=50)
    quick_mode: bool = True
    selected_moods: list[Mood] = Field(default_factory=list, max_length=6)
    diversity_level: float = Field(default=0.3, ge=0, le=1, allow_inf_nan=False)
    energy_preference: EnergyPreference = "Match My Taste"


class RecommendationPlaylistBody(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    is_public: bool = False
    track_ids: list[SpotifyTrackId] = Field(min_length=3, max_length=100)


@app.get("/api/health")
def health():
    library_db.execute(lambda cursor: cursor.execute("SELECT 1"))
    return {"status": "ok"}


@app.get("/api/library")
def library(user_id: CurrentUser):
    return library_db.list_library(user_id)


@app.get("/api/catalog/search")
def search(user_id: CurrentUser, q: Annotated[str, Query(min_length=2)],
           limit: Annotated[int, Query(ge=1, le=100)] = 10):
    return library_db.search_catalog(user_id, q, limit)


@app.post("/api/library", status_code=201)
def add(body: AddTrackBody, user_id: CurrentUser):
    row, error = library_db.add_track(user_id, body.spotify_track_id, body.collection)
    if error == "already_saved":
        raise HTTPException(409, "Already in your library")
    if error == "not_found":
        raise HTTPException(404, "Track not found in catalog")
    return row


@app.patch("/api/library/{id}")
def update(id: int, body: CollectionBody, user_id: CurrentUser):
    row = library_db.update_collection(user_id, id, body.collection)
    if row is None:
        raise HTTPException(404, "Track not found in your library")
    return row


@app.delete("/api/library/{id}", status_code=204)
def delete(id: int, user_id: CurrentUser):
    if library_db.delete_track(user_id, id) is None:
        raise HTTPException(404, "Track not found in your library")
    return Response(status_code=204)


@app.get("/api/collections")
def collections(user_id: CurrentUser):
    return library_db.list_collections(user_id)


@app.get("/api/report")
def report(user_id: CurrentUser, collection: str | None = None,
           min_energy: Bound = None, max_energy: Bound = None,
           min_danceability: Bound = None, max_danceability: Bound = None):
    for minimum, maximum in ((min_energy, max_energy), (min_danceability, max_danceability)):
        if minimum is not None and maximum is not None and minimum > maximum:
            raise HTTPException(422, "Minimum must be less than or equal to maximum")
    return library_db.run_report(user_id, {
        "collection": collection.strip() if collection and collection.strip() else None,
        "min_energy": min_energy, "max_energy": max_energy,
        "min_danceability": min_danceability, "max_danceability": max_danceability,
    })


@app.get("/api/recommendations/profile")
def recommendation_profile(user_id: CurrentUser):
    return recommendations_service.get_profile(user_id)


@app.post("/api/recommendations")
def recommend(body: RecommendationBody, user_id: CurrentUser):
    return recommendations_service.generate(
        user_id, body.n, body.quick_mode, body.selected_moods, body.diversity_level, body.energy_preference,
    )


@app.post("/api/recommendations/playlist", dependencies=[Depends(check_session_action_origin)])
def save_recommendations(body: RecommendationPlaylistBody, spotify=Depends(get_spotify_client)):
    result = create_playlist_from_recommendations(
        spotify, [{"track_id": track_id} for track_id in body.track_ids], body.name, body.is_public,
    )
    if not result["success"]:
        raise HTTPException(502, result["error"])
    return result


async def _import_events(request, events):
    try:
        while not await request.is_disconnected():
            event = await run_in_threadpool(next, events, None)
            if event is None:
                return
            yield json.dumps(event) + "\n"
    except Exception as error:
        logger.warning("Spotify import failed (%s).", type(error).__name__)
        yield json.dumps({
            "stage": "error", "message": "Could not import your Spotify library. Please try again.",
        }) + "\n"
    finally:
        with CancelScope(shield=True):
            await run_in_threadpool(events.close)


@app.post("/api/import", dependencies=[Depends(check_session_action_origin)])
def import_library(request: Request, spotify=Depends(get_spotify_client)):
    user_id = request.session["user_id"]
    events = import_service.run(spotify, user_id, request.session.get("display_name") or user_id)
    return StreamingResponse(
        _import_events(request, events),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


frontend_dist = Path(__file__).resolve().parent / "frontend" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
