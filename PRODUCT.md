# VibeGenie

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Spotify listeners who want to discover music for particular moods and activities, informed by their existing music library.

## Product Purpose

Help listeners discover music using their Spotify library, audio features, and an autoencoder. Recommendations should fit the listener's taste and chosen listening context.

## Positioning

Personalized, mood-based discovery combines library analysis, audio features, and autoencoder embeddings. This is the confirmed product mechanism, not a claim of exclusivity or measured superiority.

## Operating Context

The React/Vite frontend and FastAPI backend run in one Cloud Run container. FastAPI serves the built frontend and JSON API on the same origin. Neon PostgreSQL stores the catalog, Spotify identities, and saved libraries.

## Capabilities and Constraints

- Spotify users sign in through OAuth and can import playlists, Liked Songs, and top tracks. Imports reuse catalog audio features and fetch misses through ReccoBeats before saving.
- My Library supports adding and removing tracks and editing collections. Library Report reads filtered tracks and summary statistics from one database snapshot.
- Recommendations use audio features and precomputed embeddings. The user controls mood, diversity, energy preference, result count, and quick mode. CSV export is available in both session modes.
- The public demo uses a shared sample library. Spotify import and playlist creation require a Spotify session.

## Brand Commitments

The existing product name is VibeGenie. No additional binding voice or visual requirements were established during initialization.

## Evidence on Hand

- `README.md`: product workflows, local setup, and the live deployment link.
- `frontend/src/App.tsx` and `frontend/src/screens/`: active React screens and user workflows.
- `api.py`, `spotify_auth.py`, and `import_service.py`: authentication, library import, and API endpoints.
- `recommendation_system.py` and `models/`: recommendation and model implementation.
- `spotify_utils.py` and `reccobeats_utils.py`: provider integration.

## Product Principles

- Ground discovery in the listener's existing library and audio features.
- Let listeners guide discovery by mood and activity.
- Keep the demo usable for visitors without a Spotify account.
