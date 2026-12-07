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
