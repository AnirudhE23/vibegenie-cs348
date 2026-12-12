# Stage 3 database concepts

## SQL injection protection

FastAPI validates inputs in `api.py`. The library functions in `library_db.py` pass user values as parameters through psycopg2. The driver adapts and quotes those values on the client before sending the statement to PostgreSQL. This code does not use server-side prepared statements.

- Catalog search binds the search pattern, user ID, and result limit. The pattern escapes backslash, percent, and underscore inside the search term and uses a backslash as the SQL `ESCAPE` character. The outer percent signs still make this a case-insensitive substring search.
- Add Track binds the track ID and collection name. Edit and delete bind the integer row ID and the signed session's user ID. A client-supplied ID cannot select a row belonging to another session.
- Library Report binds the collection name and the four numeric bounds. The API accepts bounds between zero and one and rejects reversed ranges. The report's interpolated `WHERE` clause is built from fixed fragments, and the interpolated `COLUMNS` list is a constant.
- Spotify login binds the Spotify ID and display name in the user upsert. Requests cannot supply the session identity as an API parameter.
- Non-loopback database connections require TLS through `sslmode=require`. Query parameter binding protects SQL structure. TLS protects the connection in transit.

`tests/test_sql_injection.py` exercises literal wildcard and quote searches, collection text through add, edit, and report, and invalid track IDs, numeric row IDs, and report bounds. Test records use a throwaway user and synthetic catalog ID.

Step 3.1 extends those checks to recommendation requests. The API validates mood labels against a fixed set, bounds the requested count and diversity, accepts playlist names as text, and limits playlist track IDs to 22 ASCII letters or digits. Taste analysis is computed on the server. The feature read binds only the authenticated session's user ID. Playlist names and track IDs go to Spotify through its client library.

## Indexes

The `user_tracks` composite index puts the user ID first and collection second. Library queries always scope to the user and can then narrow to a collection. GIN trigram indexes support substring searches over catalog track names and artists. The saved-track and catalog unique indexes also support duplicate checks and the feature cache lookup. The pre- and post-migration plans show the planner choices for the measured queries. [Final index list](database-design.md#stage-3-indexes) · [Before](evidence/explain-before.txt) · [After](evidence/explain-after.txt)

## Transactions and isolation

**Import.** `store_import` in `library_db.py` uses the server default, READ COMMITTED. It upserts the user and inserts catalog tracks and saved tracks in one transaction. A failure in the saved-track batch rolls back the earlier writes. A transaction-scoped advisory lock keyed by Spotify user ID makes imports for the same user take turns across app instances. Unique constraints govern conflicts with other writers. Repeating the operation with the same input produces the same final state since the user upsert converges to the same display name and existing track rows win conflicts. READ COMMITTED is sufficient because no insert depends on a prior count or decision about row existence. If the connection fails while acknowledging the commit, a replay remains safe for the rows, though the replay may report zero additions. [PostgreSQL advisory locks](https://www.postgresql.org/docs/18/explicit-locking.html#ADVISORY-LOCKS)

**Library Report.** `run_report` in `library_db.py` starts a REPEATABLE READ, READ ONLY transaction before querying the list and then the aggregate statistics. Both statements see the snapshot established by the first query. With READ COMMITTED, a visitor could add a track to the shared demo library between those two statements, so the report count could disagree with the listed tracks. [PostgreSQL transaction isolation](https://www.postgresql.org/docs/18/transaction-iso.html)

**Add Track.** `add_track` in `library_db.py` uses READ COMMITTED. The insert copies the catalog fields in one statement, and the unique saved-track key settles simultaneous requests for the same user and track. If the insert returns no row, a catalog lookup in the same transaction distinguishes a missing track from an already-saved track. The API returns 201 to the successful request and 409 to the duplicate.

**Demo reset.** `main` wraps `run_action` in `stage2_db_setup.py` in one READ COMMITTED transaction. Reset deletes and re-seeds the demo user's saved rows together, so readers see a committed version and a failed seed rolls back the delete. The copy uses one INSERT ... SELECT and the saved-track uniqueness constraint. This transaction assumes the reset runs as a maintenance action without simultaneous demo edits.

**Isolation choice.** Import and Add Track use unique constraints to enforce ownership and duplicate rules. The report needs one stable snapshot for its two reads. These requirements are covered by READ COMMITTED and REPEATABLE READ. SERIALIZABLE would add the possibility of serialization failures and require transaction-level retry handling. [PostgreSQL transaction isolation](https://www.postgresql.org/docs/18/transaction-iso.html)

**Connection pooling.** Neon uses transaction-mode PgBouncer for pooled connections. Its server connection can change between transactions, so the report uses `SET TRANSACTION` and the import uses `pg_advisory_xact_lock`. Both settings end at commit or rollback. In the application, `execute` commits or rolls back on the psycopg2 connection context and retries once on a broken interface or operational connection error. [Neon connection pooling](https://neon.com/docs/connect/connection-pooling)

**External calls.** `run` in `import_service.py` completes Spotify and ReccoBeats requests before starting the save transaction. The cache lookup uses a separate short read. Playlist export calls Spotify through `create_playlist_from_recommendations` in `spotify_utils.py`. A PostgreSQL rollback cannot undo an already-created Spotify playlist, so the API reports counts for tracks added, skipped, and failed.

### Demo and verification

`tests/test_transactions.py` checks that a database constraint failure in the saved batch leaves all three tables without fixture rows. It starts two imports with overlapping database transactions and verifies one set of inserts and a zero-add replay. It also starts Add Track from two HTTP clients for the same fixture user and verifies one 201, one 409, and one saved row.

For the recording, run `python -m scripts.demo_isolation` and point out how Session A sees Session B's commit under READ COMMITTED and keeps the original count under REPEATABLE READ. Then show the cleanup line and run `python -m pytest -q tests/test_transactions.py`. Saved output is in [the isolation demo evidence](evidence/isolation-demo.txt).
