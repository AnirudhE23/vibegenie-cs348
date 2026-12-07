CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX IF NOT EXISTS idx_user_tracks_user_collection
    ON user_tracks (spotify_user_id, playlist_name);
CREATE INDEX IF NOT EXISTS idx_tracks_track_name_trgm
    ON tracks USING gin (track_name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_tracks_artists_trgm
    ON tracks USING gin (artists gin_trgm_ops);

DROP INDEX IF EXISTS idx_users_spotify_id;
DROP INDEX IF EXISTS idx_tracks_spotify_id;
DROP INDEX IF EXISTS idx_user_tracks_user_id;
DROP INDEX IF EXISTS idx_user_tracks_track_id;
