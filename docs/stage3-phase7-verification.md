# Phase 7 verification

## Cloud Run

On December 11, 2026, Playwright opened the signed-out landing and the public demo library on Cloud Run. The health endpoint returned 200, and My Library returned 338 rows and rendered all eleven audio-feature columns. Search and sort worked. Catalog search returned saved markers and collection choices, and the edit and remove dialogs opened. The browser closed those dialogs without saving.

A filtered report returned 28 rows. Playwright compared returned rows and all four averages to the request filters, confirmed that applied filters survived a tab switch, and observed the form and API rejecting reversed bounds.

On two live demo runs, quick mode returned 20 recommendations and full mode returned 10 with source tracks. All returned tracks had titles, artists, and Spotify links and were absent from the saved library. Downloaded CSV track IDs matched the result order. High Energy returned three of five requested tracks with a shortfall message. The public demo received 403 for Spotify import and playlist creation.

The OAuth entry redirected to Spotify with the production callback. Playwright exercised the callback's denial and invalid-state branches and the expired-session UI. The browser did not approve Spotify consent or perform authenticated writes.

## Local verification

Playwright checked the public demo against Vite and against the built frontend served by FastAPI. Simulated Spotify sessions exercised the new-user import prompt, streamed progress, cancel and retry, table refresh, returning-user zero-add sync, and private playlist submission in both serving modes.

The API suite ran against Neon with disposable fixtures and passed all 26 tests. It covered CRUD, duplicate handling, import rollback and disconnect, cached import during provider failure, and Spotify token refresh and repeat login with fake provider responses. Before and after the suite, the counts were identical across users (2), catalog tracks (112,558), saved tracks (1,014), and demo saved tracks (338). Frontend build, lint, and dependency resolution passed.

Two additional local checks passed. The first verified all four report averages after creating, moving, and deleting fixture tracks, then checked that a repeated delete returned 404. The second simulated a lost database connection and confirmed one successful retry. A simulated persistent outage returned the retryable 503 response, and reads recovered when the simulation ended.

## Pending deployment and live evidence

The tested Cloud Run revision served the Phase 6 frontend. The Phase 7 cleanup is local. Verification of a new revision, an authenticated first import and re-sync with timings, and a real private playlist are pending. Cloud Console settings, Cloud Run logs, Neon region proof, and a confirmed Cloud Run cold start were unavailable to the browser verification.

For the recording, the public demo can show catalog search, reports, quick and full recommendations, and CSV download. Use the saved transaction and index evidence for the database section. [Performance timings](stage3-performance.md#phase-7-browser-measurements)
