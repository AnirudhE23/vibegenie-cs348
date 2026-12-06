"""Stage 2 library API."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints
from psycopg2 import Error as DatabaseError

import library_db
from spotify_auth import configure_sessions, get_current_user_id, router as auth_router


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


frontend_dist = Path(__file__).resolve().parent / "frontend" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
