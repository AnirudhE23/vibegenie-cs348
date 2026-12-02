# Stage 2 recording script — Love Me Not

This guide pairs exact screen actions with suggested narration. Read through once, then use it beside the recording. Adapt the narration to your own words, especially the AI Usage section.

## Readiness and rehearsal results

Step 7's browser rehearsal is complete. The demo copy was reset before rehearsal. INSERT, UPDATE, DELETE, the filtered report, and database-derived collection choices were exercised successfully. Build and lint passed. The original user's library and the cleaned-up demo library were each verified at 338 tracks across 8 collections.

A read-only readiness check after rehearsal confirmed that both servers respond through the React app, the demo has 338 tracks and 8 collections, the song below is unsaved, and Stage 2 Demo Collection does not exist. You can begin recording while those servers remain running. Recording and submission are the author's remaining tasks.

Use these exact values throughout:

- Song **Love Me Not** by **Ravyn Lenae**. Another artist has a song with this title, so check the artist.
- Spotify track ID `4WFgvKVfEhb3IUAFGrutTR`, for identifying the catalog record if needed.
- Existing collection **Top Tracks (long_term)**.
- Energy minimum **0.20**, maximum **0.80**. Leave both danceability inputs blank.
- New collection **Stage 2 Demo Collection**.
- The song's stored energy is **0.731**, displayed as **0.73**, which falls inside the chosen bounds.

Expected visible progression:

- Initial filtered report has **5 matching tracks**, average energy **0.58**.
- After adding the song, the library has **339** tracks. The filtered report has **6 matches**, average energy **0.61**.
- After editing the collection, the library still has **339** tracks. The original report returns to **5 matches**, average energy **0.58**. The new collection appears as **Stage 2 Demo Collection (1)**.
- After deleting the song, the library returns to **338** tracks and **8** collections. The new collection disappears. The original report remains **5 matches**, average energy **0.58**.

## Before you press Record

1. Open http://127.0.0.1:5173/ and confirm My Library loads 338 tracks and 8 collections. Clear any library search. Use Recently added sorting.
2. Keep this script beside your recording window.
3. Have the editor open with these files ready. Use Find to jump to the named functions, so the recording shows the relevant SQL without lengthy scrolling.
   - `library_db.py` for `add_track`, `update_collection`, `delete_track`, `run_report`, `list_collections`, and `execute`.
   - `api.py` for `get_current_user_id`, `add`, `update`, `delete`, and `report`.
   - `frontend/src/screens/ReportScreen.tsx` for `getCollections`, the collection `<select>`, and `collections.map`.
   - `frontend/src/App.tsx` for `reportFilters`.
   - `init.sql`, `docs/database-design.md`, and `README.md` at AI Usage.
4. Check the AI Usage draft and prepare your own truthful wording.
5. Keep credentials and the `.env` file outside the recording frame.

If a server needs starting, use two PowerShell terminals. From the repository root, run:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --port 8000
```

From `frontend/`, run:

```powershell
npm.cmd run dev
```

Use tab switching during the main demonstration. Applied report filters survive tab switches. A full browser refresh resets the in-memory filters, so re-enter the collection and energy bounds after any refresh.

## Scene 1 — Introduce the app and its main table

**Show** My Library with its total count and the Song, Artist, and Collection columns.

**Say**

> This is VibeGenie, a music discovery application. For Stage 2, I am demonstrating management of a user's saved library and a filtered database report. This demonstration uses the vibegenie_demo copy of the library.
>
> The tracks table is our shared catalog of available songs. The user_tracks table contains the songs saved by each user, including the user's ID, collection, and a snapshot of the song's details and audio features. My main table for INSERT, UPDATE, and DELETE is user_tracks.
>
> Adding a song means selecting an existing catalog song and saving it to this user's library. Collection is the interface name for the playlist_name database column.

## Scene 2 — Explain the database design

**Show** `init.sql` and briefly scroll through the three table definitions. Use `docs/database-design.md` for the written explanation.

**Point to and say**

- At `users.id` and `users.spotify_user_id`:

  > users has a numeric primary key, and spotify_user_id is unique. The application uses that Spotify identity to associate saved rows with a user.

- At `tracks.spotify_track_id`:

  > tracks is the shared song catalog. Its Spotify track ID is unique, so one catalog song has one row.

- At `user_tracks.id` and `UNIQUE(spotify_user_id, spotify_track_id)`:

  > Each saved row has its own numeric primary key. The composite unique constraint prevents one user from saving the same song twice, while allowing different users to save that song.

- At `user_tracks_user_fk`:

  > This foreign key links user_tracks.spotify_user_id to users.spotify_user_id. One user can have many saved tracks. ON DELETE CASCADE removes that user's saved rows if the user is deleted.

- At the track ID and audio-feature columns in `user_tracks`:

  > The relationship to tracks through spotify_track_id is logical and currently unenforced. The saved library retains a snapshot of song data, while the catalog can be expanded or pruned. This preserves saved songs even when the catalog changes.

- At the index statements at the bottom:

  > Primary and unique constraints create indexes automatically. The explicit indexes also support Spotify ID and saved-track lookups. The explicit users and tracks Spotify ID indexes overlap their existing unique indexes.

## Scene 3 — Establish the before-report

**Do**

1. Switch to **Library Report**.
2. Choose **Top Tracks (long_term)** in Collection.
3. Enter **0.20** as minimum Energy and **0.80** as maximum Energy.
4. Leave both Danceability inputs blank.
5. Select **Run report**.
6. Point at the applied-filter summary, **5** matching tracks, and average energy **0.58**. Show the matching rows below.

**Say**

> I am selecting which library data to report on. This report includes only my selected collection and songs with energy between 0.20 and 0.80, including both endpoints. The current result has five matching tracks and average energy 0.58. These are my baseline values before changing the database.
>
> The table contains the matching records, and the summary contains the count and averages for that same selection.

**Show** `library_db.py`, function `run_report`.

**Point to and say**

- At `clauses = ["spotify_user_id = %s"]` and the optional conditions:

  > The query starts with the current user's ID. It adds fixed SQL conditions for whichever filters were supplied. The selected values are passed separately as psycopg2 parameters.

- At `where = " AND ".join(clauses)` and both queries:

  > Both queries use exactly the same WHERE clause and parameter values. One returns the matching rows. The other calculates COUNT and the average energy, danceability, valence, and tempo in PostgreSQL.

- At `SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY`:

  > Both report queries run within a repeatable-read transaction, so the rows and statistics come from the same database snapshot.

- At `COUNT(*)` and `AVG(...)`:

  > COUNT counts matching rows. Each AVG ignores null values for that feature. A missing energy value also fails an energy-bound comparison.

**Show briefly** `api.py`, `report`, including `Bound` and the minimum/maximum check.

**Say**

> FastAPI validates that feature bounds are between zero and one and that the minimum is no greater than the maximum. The React screen also provides feedback for reversed ranges.

## Scene 4 — Add Love Me Not and explain INSERT

**Do**

1. Return to **My Library**.
2. Select **Add track**.
3. Enter or choose **Top Tracks (long_term)** in Collection.
4. Search for **Love Me Not**.
5. Choose the result whose artist is **Ravyn Lenae**, then select **Save**.
6. Show the success message and the total **339**.
7. In **Search saved tracks**, enter **Love Me Not**. Point at the new row, its artist, and its collection.

**Say**

> I am searching the shared tracks catalog. I selected Love Me Not by Ravyn Lenae and saved it in Top Tracks (long_term). The saved library total increased from 338 to 339. The new user_tracks row contains the selected song and its collection.

**Show** `library_db.py`, `add_track`.

**Point to and say**

- At `INSERT INTO user_tracks (...) SELECT ... FROM tracks t`:

  > INSERT ... SELECT copies the selected catalog row's song details and audio features into user_tracks. The supplied user ID establishes ownership, and the supplied collection becomes playlist_name.

- At `(user, collection, spotify_track_id)`:

  > These values are bound to the placeholders in this order. The user ID comes from the backend dependency. The browser supplies the selected track ID and collection.

- At `ON CONFLICT ... DO NOTHING`:

  > The unique user-and-track pair prevents duplicates. A second save produces a conflict response instead of another saved row.

- At `RETURNING`:

  > RETURNING gives the API the row that was inserted. The API responds with status 201, and the frontend reloads the library and collection choices.

**Show briefly** `api.py`, `add` and `get_current_user_id`.

**Say**

> The POST route validates the JSON body and calls the database function. Stage 2 defaults to the vibegenie_demo identity through this dependency. Spotify login is planned for the later migration phase.

## Scene 5 — Show the after-INSERT report

**Do** Switch to Library Report. Confirm the collection and energy bounds are still selected. Point to **6** matching tracks, average energy **0.61**, and Love Me Not in the result table.

**Say**

> With the same filters, my result increased from five to six tracks, and average energy changed from 0.58 to 0.61. Love Me Not has stored energy 0.731, which is within my selected range. This demonstrates that the report reflects the inserted database row.

**Show briefly** `frontend/src/App.tsx`, `reportFilters` and its props passed to ReportScreen.

**Say**

> Applied filters live in App, so I can switch between editing the library and viewing the same report selection. The report refetches when I return to it.

## Scene 6 — Edit the collection and explain UPDATE

**Do**

1. Return to My Library.
2. Search saved tracks for **Love Me Not** again if the search field is empty.
3. On the Ravyn Lenae row, select **Edit collection**.
4. Replace the collection with **Stage 2 Demo Collection**.
5. Select **Save changes**.
6. Point at the changed collection on the same saved row. The library total remains **339**.

**Say**

> I am updating the collection of the existing saved row. The song is still in the library, but its collection is now Stage 2 Demo Collection. The total remains 339 because this changes a row rather than adding one.

**Show** `library_db.py`, `update_collection`.

**Say while pointing at the SQL**

> UPDATE sets playlist_name to the new value. The WHERE clause checks both the numeric saved-row ID and the current user's Spotify ID, so this operation targets that user's saved record. RETURNING gives the updated row back to the API.

**Show briefly** `api.py`, the PATCH route.

> PATCH receives the saved-row ID and the validated collection body. A missing row for that user returns 404.

## Scene 7 — Show the after-UPDATE report and database-populated control

**Do**

1. Return to Library Report and keep the original collection and energy range.
2. Show **5** matching tracks and average energy **0.58** again.
3. Open the Collection dropdown. Point at **Stage 2 Demo Collection (1)**, leaving the original selection in place.

**Say**

> The original report returned to five matches because the updated song no longer belongs to Top Tracks (long_term).
>
> The new collection appears automatically with one track. This demonstrates the requirement for a UI control populated from the database.

**Show** `library_db.py`, `list_collections`.

**Say**

> This SELECT groups this user's saved rows by playlist_name and counts each group. A collection exists in this control because saved rows currently use that label.

**Show** `api.py`, GET `/api/collections`, then `frontend/src/screens/ReportScreen.tsx`, the call to `getCollections()` and the collection `<select>` using `collections.map`.

**Say**

> The API returns these database-derived names and counts. React maps the returned options into the dropdown. After my update, the next fetch includes the new collection.

## Scene 8 — Delete the saved song and explain DELETE

**Do**

1. Return to My Library and search for **Love Me Not**.
2. Confirm the artist is **Ravyn Lenae** and the collection is **Stage 2 Demo Collection**.
3. Select **Remove**, then confirm **Remove track**.
4. Show the success message, the total **338**, and the empty search result.

**Say**

> I am removing this song from the demo user's saved library. The total returns to 338, and the saved-track search no longer finds it. The shared catalog still contains the song, so a user could save it again later.

**Show** `library_db.py`, `delete_track`.

**Say**

> DELETE targets user_tracks using both row ID and current user ID. RETURNING id confirms that a row was removed. The API returns status 204 for success. If no matching saved row exists, it returns 404.

**Show briefly** `library_db.execute`.

**Say**

> The shared helper executes each operation inside a transaction. The connection context commits a successful operation and rolls back an exception. It returns the connection to the pool. If a connection breaks, it discards that connection and retries once.

## Scene 9 — Show the final report and persistence

**Do**

1. Return to Library Report with the original filters. Show **5** matches and **0.58** average energy.
2. Open Collection and show that **Stage 2 Demo Collection** has disappeared.
3. Select **Reset**. Show **338** matching tracks across the full library.
4. Return to My Library and refresh the browser. Confirm **338** tracks and **8** collections. Search for **Love Me Not** and show no saved match. Clear the search afterward.

**Say**

> The original report stays at its baseline because the song was already moved out of that collection before removal. The temporary collection disappears because no saved rows use it anymore. Reset shows the full library again. Refreshing confirms that the final database state persists.

## Scene 10 — Explain assistance and close

**Show** README.md, AI Usage. Use your reviewed wording rather than reading unedited draft text.

**Suggested factual narration**

> I used Codex to assist with the React and FastAPI migration, SQL operations, setup script, and documentation. I used the Impeccable skill for interface design and critique. Playwright and HTTP checks exercised the app, and build and lint checks passed. Temporary tracks used during verification were removed. I reviewed the generated work and can explain the queries and request flow shown here.

Use the final sentence only if it accurately reflects your own review and understanding.

**Close by saying**

> This demonstrates INSERT, UPDATE, and DELETE on user_tracks, a user-selected SQL report with matching rows and summary statistics, and a collection control populated from database results. These saved user_tracks rows are also the input that the existing music recommender reads.

## If something differs during recording

- If a result is marked Saved in Add track, it is already in this user's library. Check the existing saved row and finish its cleanup before repeating the demonstration.
- If you refresh between scenes, re-enter Top Tracks (long_term), 0.20, and 0.80 before comparing the report. Tab switching alone preserves them.
- If the backend is unavailable, check the API terminal, start it if needed, and select Retry. A sleeping database may take longer on its first request.
- If the dropdown counts differ, check that Stage 2 Demo Collection is new and that the energy bounds and current collection match this script.
- If restarting midway, check whether the song is already present and which collection it is in before issuing another add. The intended final state is 338 tracks, 8 collections, and no saved Love Me Not by Ravyn Lenae.
- If you need a clean demo copy again, use the setup script's --reset-demo action when you intend to discard changes to the demo library, then repeat the readiness checks. It deletes and reseeds only the demo user's saved rows.