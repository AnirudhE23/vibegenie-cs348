# Stage 3.1 recommendation API and demo notes

The React app will use three endpoints to run the existing recommender. The API derives the listener's identity from the signed session. It reads their saved tracks through the database pool, computes taste analysis on the server, and passes the settings to the trained engine.

## API contract

- `GET /api/recommendations/profile` returns the model facts, total saved tracks, tracks with complete audio features, listening patterns, mood breakdown, style labels, and up to 15 saved tracks from Top Tracks collections. An empty library still returns a profile with `can_recommend: false` and a reason.
- `POST /api/recommendations` accepts `n` (5–50, default 20), `quick_mode` (default true), `selected_moods` (the six known mood labels, or an empty list to use the listener's moods), and `diversity_level` (0–1, default 0.3). The response has `recommendations` and a `reason` when fewer than requested are available. Full mode includes source names when the engine identifies a similar library track. Results exclude already-saved IDs, supply Spotify URLs, and omit internal array indices.
- `POST /api/recommendations/playlist` accepts a name (1–100 characters), `is_public` (default false), and 3–100 Spotify track IDs. An active Spotify connection is required. This uses the existing playlist creation and batch-add path, including skipped and failed track counts.
- The API returns `409` when generation needs more tracks with features, `503` when the model is unavailable, `403` when demo mode tries to save a playlist, and `502` when Spotify playlist creation fails.

## What to show in the recording

1. Use **Try the demo library** to get repeatable data. For an API rehearsal, open `/docs` on the same site after entering demo mode. Run the profile endpoint and point out the track counts and mood breakdown.
2. Generate 20 recommendations with defaults. Then set `quick_mode: false` and show a result with `source_track` and `source_artist`. These are the basis for the upcoming **Similar to** labels.
3. Show the distinction between demo and Spotify mode. Demo users can generate recommendations. Test playlist creation with a connected account during the end-to-end rehearsal.
4. For the implementation explanation, show `library_db.list_feature_rows` and `recommendations_service._load_engine`. The model loads on the first profile or generation request. Generation shares the load lock, and no training happens on web requests. The candidate pool still comes from saved model artifacts. The user's library shapes the recommendations.

The API can also be rehearsed through the FastAPI docs. Step 3.2 adds the user-facing flow below.

## Verification and timing

The local API with live Neon returned **20 quick-mode and 20 full-mode recommendations** for the read-only demo library. All 338 demo tracks had complete features. Both responses serialized as strict JSON, excluded saved tracks, and full mode returned real source-track names. The loaded model reported 112,199 candidate songs and 64-dimensional embeddings.

Two direct legacy calls using the same demo library and settings returned different track IDs. The engine samples candidates during diversity selection, so exact ID-by-ID parity is not a stable check. The API reuses that engine and preserves its settings.

One local run measured 6.673 s for the first profile, 0.176 s for the next profile, 1.428 s for warm quick generation, and 1.053 s for warm full generation. These are individual measurements with the demo library, not a comparison of the two modes over multiple trials. API module import was 2.437 s before this step and 2.261 s with the new routes in separate processes. Neither import loaded TensorFlow. Cloud Run timing is still to be measured.

Pytest passed 15 tests. Database writes were limited to throwaway fixtures, and Spotify playlist creation was mocked. The suite reported the existing Starlette TestClient warning and two scikit-learn version warnings for saved scalers. No model artifacts were changed.

## Step 3.2 recording walkthrough

1. Open **Recommendations** from the demo library. Show the saved-track and audio-feature counts, listening patterns, mood percentages, and the track count behind each mood. The first visit may show the model-loading message.
2. Point out the defaults: all of the listener's moods selected, diversity **0.3**, **20 songs**, and **Quick mode** on. Select **Generate** and show the numbered results and Spotify links. Switch to **Library Report**, then back, to show the same results and settings.
3. Change the song count to **5**, turn **Quick mode** off, and generate again. Show a **Similar to** line. Expand **Top tracks used** below export and point out the model facts.
4. Select **Download CSV** and open `ai_music_recommendations.csv`. Show that it has the same rows, including the Spotify URLs. The browser generates the file from the displayed results and prefixes spreadsheet formula-like values with an apostrophe.
5. In demo mode, point out **Connect with Spotify to save playlists**. In a connected session, generate a list and use **Save as Spotify playlist** with **Make public** off. Check the created playlist link, privacy, and counts. If Spotify adds only part of the list, show the skipped or failed count.

Playwright exercised the screen at 1280 px and 375 px. Against the read-only Neon demo, it generated 20 quick-mode tracks, kept the results across tab switches, generated five full-mode tracks with source names, and downloaded the CSV. A mocked Spotify session covered private playlist defaults, failure and retry, and a partial save result. The browser also verified the empty and insufficient-track states, the CSV byte-order mark, quoted multiline titles, and formula escaping. Live playlist creation still needs a connected test account.

For local Windows rehearsal, launch the API with `$env:PYTHONIOENCODING = 'utf-8'` in the Uvicorn terminal. The model's console progress output can fail in a non-UTF-8 terminal. The browser verification used UTF-8 for the local API process.

## Step 3.3 Energy Preference

**Change since Stage 2:** The old Energy Preference control did not change results. The React control now filters recommendations by the candidate tracks' stored energy. **Match My Taste** keeps the original generation path and skips the energy lookup.

For the other selections, the API asks the existing engine for up to three times the requested number of candidates, capped at 150. It reads their energy scores in one parameterized catalog query. **High Energy** uses scores above 0.7, **Medium Energy** includes 0.4 through 0.7, and **Low Energy** uses scores below 0.4. **Mixed** takes turns selecting from the three bands, then orders the selected tracks by similarity. A missing catalog score cannot qualify for a band. When too few candidates qualify, the API explains why it returned a shorter list.

For the recording, generate once with **Match My Taste**, choose **High Energy**, and generate again. Point to the applied preference beside the result count. If fewer tracks match, show the message. For the code walkthrough, show the candidate limit and parameterized lookup in `recommendations_service.py`. This uses the same trained model and candidate catalog.

The result badges show the engine's mood classification. Energy Preference uses the numeric catalog score, so a track can meet the High Energy threshold and carry a different mood badge.

In the local Playwright check, the demo profile returned 20 tracks with **Match My Taste** and nine with **High Energy** for a request of 20. A read-only catalog check confirmed all nine scores were above 0.7, with a range of 0.715 to 0.963.
