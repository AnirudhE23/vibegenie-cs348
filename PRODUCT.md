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

The codebase is being ported from Streamlit to a React/Vite frontend. The starter in `frontend/` is the active frontend development target; the existing Python application is a reference for product behavior during the migration.

The existing Streamlit workflow connects Spotify, collects library data, analyzes taste, accepts mood and recommendation preferences, generates recommendations, and lets listeners save a Spotify playlist or export results.

## Capabilities and Constraints

- The existing Python implementation supports Spotify authentication, collection of playlists, liked songs, and top tracks, taste analysis, and mood-based recommendations.
- Existing recommendation controls include mood selection, diversity, energy preference, result count, and quick mode.
- The recommendation pipeline uses audio features, autoencoder models, and stored embeddings; Spotify and ReccoBeats integrations appear in the existing code.
- `frontend/` currently contains a React/TypeScript Vite starter. Its starter UI is not evidence that the Spotify workflows are already connected to React.
- The API boundary between React and the Python recommendation/authentication code remains an open implementation decision.
- Feature migration order, required parity at launch, deployment target for the React app, and measurable product success criteria remain undecided.

## Brand Commitments

The existing product name is VibeGenie. No additional binding voice or visual requirements were established during initialization.

## Evidence on Hand

- `README.md`: documented product purpose, workflows, and setup. Deployment and operational claims have not been independently verified during initialization.
- `new_main.py`: existing Streamlit screens and user workflows.
- `recommendation_system.py` and `models/`: recommendation and model implementation.
- `auth.py`, `data_collection.py`, `spotify_utils.py`, and `reccobeats_utils.py`: existing integration behavior.
- Saved model files, embeddings, and track datasets are present in the repository. Their presence does not establish recommendation quality or benchmark results.
- `frontend/src/App.tsx`: current frontend starter, rather than completed VibeGenie functionality.

## Product Principles

- Ground discovery in the listener's existing library and audio features.
- Let listeners guide discovery by mood and activity.
- Preserve the confirmed product purpose throughout the migration to React/Vite.
- Distinguish implemented frontend behavior from capabilities still housed in the Streamlit application.
