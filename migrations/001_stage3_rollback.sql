CREATE INDEX IF NOT EXISTS idx_users_spotify_id ON users (spotify_user_id);
CREATE INDEX IF NOT EXISTS idx_tracks_spotify_id ON tracks (spotify_track_id);
CREATE INDEX IF NOT EXISTS idx_user_tracks_user_id ON user_tracks (spotify_user_id);
CREATE INDEX IF NOT EXISTS idx_user_tracks_track_id ON user_tracks (spotify_track_id);

DROP INDEX IF EXISTS idx_user_tracks_user_collection;
DROP INDEX IF EXISTS idx_tracks_track_name_trgm;
DROP INDEX IF EXISTS idx_tracks_artists_trgm;
