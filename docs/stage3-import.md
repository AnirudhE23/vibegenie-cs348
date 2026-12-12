# Stage 3 Spotify import

## Step 4.1 API and storage

`POST /api/import` requires a Spotify session and uses the existing same-origin check. It streams newline-delimited JSON with progress for Spotify, audio features and saving. The final line contains either a summary with row counts and per-stage timings or a user-facing error. Import reads playlists, Liked Songs and all three top-track time ranges in that order. The first source containing a track supplies its collection label.

The service reads audio features from the catalog in one query, fetches cache misses from ReccoBeats in batches of 40, then tries the remaining tracks in popularity order with up to four workers. The fallback shares a 60 s request budget by default, configurable through `IMPORT_FALLBACK_SECONDS`. Three rate-limit responses stop new fallback requests, and retry waits are capped at 10 s. Outstanding requests finish before saving begins. Tracks with no usable features are counted and skipped.

`library_db.store_import` locks per Spotify user with a transaction-scoped PostgreSQL advisory lock. It upserts the user, inserts catalog tracks and inserts saved tracks in one transaction. Both track inserts ignore conflicts, preserving earlier collection edits and manual additions. PostgreSQL returns the inserted row counts. Track names and collection labels are truncated to the schema limits, non-finite numbers are stored as `NULL`, and Spotify and ReccoBeats values are bound as data. Disconnecting before the save starts closes the import without storing rows.

## Verification and recording

- The import tests use fake Spotify and ReccoBeats clients and disposable Neon users and catalog tracks. They cover source precedence, a literal SQL injection-shaped title, a re-import after editing a collection, skipped tracks, provider timeouts, rate limits, a disconnect at the save boundary, and a forced saved-track error that rolls back all three tables.
- The local benchmark replay returned zero additions on re-import. See [import performance](stage3-performance.md) for stage timings and the separate 338-row storage comparison.
- For the database portion of the final video, show the import summary, rename an imported track's collection, re-import, then show the zero-added result and retained name. Run `python -m pytest -q tests/test_import.py -k rollback` to demonstrate the rollback without affecting a real library.
- For the pending live check once deployed, use **Sync from Spotify** on the owner's account and capture the stage timings from the Network panel. Confirm that an already-synced library reports zero additions and compare the saved rows before and after.

## Step 4.2 My Library

- An empty Spotify library offers **Import my Spotify library** and **Add a track from the catalog**. Import starts when the listener chooses it. A populated Spotify library opens the same panel from **Sync from Spotify**. Demo sessions keep the existing library and empty state.
- The panel reads the NDJSON stream incrementally and announces the current stage and latest progress. The progress bar is determinate once the server reports a total. **Cancel** aborts the request before saving. Once saving begins, the panel waits for the transaction result. An interrupted response with an unknown outcome prompts the listener to check the refreshed library before retrying.
- Completion reports added, already-saved and skipped tracks and elapsed time. The library reloads in place, and **Get recommendations** opens the Recommendations tab. An empty Recommendations tab links back to My Library. A 401 returns to the existing session-expired screen.

### Demo sequence

1. Sign in with a new Spotify account. Show the empty My Library and the two ways to add tracks.
2. Choose **Import my Spotify library**. Show one progress update, the completion summary and the saved table. Open **Get recommendations**.
3. Use **Sync from Spotify** on a populated library. Show the zero-add result on an already-synced account. Demo mode can show the original library operations without Spotify import controls.

Playwright checked the new, returning and demo session flows with simulated responses, including a split UTF-8 stream, keyboard activation, cancellation, retry, an interrupted save response and session expiration. The desktop and mobile layouts were inspected, and the import prompt fit down to 320 px. The Stage 2 browser regression used an in-memory library to exercise add, edit, remove, filters and report statistics. The API regression suite passed with disposable Neon fixtures. The live first import and re-sync still need a Spotify account on the deployed app.
