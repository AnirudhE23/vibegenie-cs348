# VibeGenie

VibeGenie uses your Spotify library and audio features to recommend music for the moods and energy levels you choose. The React app runs on FastAPI with PostgreSQL on Neon.

[Open VibeGenie on Cloud Run](https://vibegenie.cloud.run/). For grading, use **Try the demo library**. It opens the shared sample library without Spotify credentials.

## What to try

- **My Library** supports catalog search, adding and removing tracks, and editing collection labels. Spotify users can import playlists, Liked Songs, and top tracks, then sync again without overwriting collection edits.
- **Library Report** filters saved tracks by collection, energy, and danceability and shows counts and average audio features.
- **Recommendations** shows listening patterns and mood breakdowns, generates tracks from your preferences, and exports the results as CSV. Spotify users can also save a playlist to their account.

## Run locally

Use Python 3.12, Node.js 22, and access to an initialized PostgreSQL database. The repository uses lockfiles or pinned requirements for the frontend, runtime, and tests.

```powershell
git clone https://github.com/AnirudhE23/vibegenie-cs348.git
cd vibegenie-cs348
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm.cmd --prefix frontend ci
```

Configure `DATABASE_URL` in a local `.env`. To enable Spotify login, supply `CLIENT_ID`, `CLIENT_SECRET`, `SESSION_SECRET`, and `SPOTIPY_REDIRECT_URI`. Use `http://127.0.0.1:5173/api/auth/callback` for Vite and register the exact URI in the Spotify dashboard. For the built app, use `http://127.0.0.1:8000/api/auth/callback`. Keep credentials outside version control.

Start the API from the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --port 8000 --no-access-log
```

In a second terminal, start Vite and open [the development app](http://127.0.0.1:5173/):

```powershell
npm.cmd --prefix frontend run dev
```

To test production-style asset serving, run `npm.cmd --prefix frontend run build`, then restart Uvicorn and open [the built app](http://127.0.0.1:8000/). FastAPI serves the frontend and API on the same origin.

## Deploy

The root `Dockerfile` builds the frontend, then packages its assets with FastAPI and the recommendation model. Cloud Run can build it from the GitHub `stage3` branch. The app listens on the supplied `PORT` and exposes `GET /api/health`.

Configure `APP_ENV=production` and set `SPOTIPY_REDIRECT_URI` to `https://vibegenie.cloud.run/api/auth/callback`. Reference `DATABASE_URL`, `CLIENT_ID`, `CLIENT_SECRET`, and `SESSION_SECRET` from Secret Manager. Register the same callback in Spotify. Verify the new revision with the health endpoint and the public demo library after deployment.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```

The backend suite uses the configured database and disposable user and catalog fixtures. Use a designated test database where available.

## Repository map

- `frontend/src/` contains the landing page, library, report, import, and recommendation screens.
- `api.py` and `spotify_auth.py` define the API, Spotify OAuth, and signed sessions.
- `library_db.py`, `init.sql`, and `migrations/` define the SQL operations, schema, and index changes.
- `import_service.py`, `spotify_utils.py`, and `reccobeats_utils.py` collect and enrich Spotify libraries before saving.
- `recommendations_service.py`, `recommendation_system.py`, and `models/` load the saved recommendation artifacts and rank tracks.
- `tests/`, `scripts/`, and `stage2_db_setup.py` contain verification and database administration utilities.
