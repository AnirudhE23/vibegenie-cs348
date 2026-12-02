# VibeGenie Stage 2 database design

The application stores data in PostgreSQL on Neon. This document describes the schema in [init.sql](../init.sql).

## Tables and column types

The definitions below show the application columns and constraints. PostgreSQL implements `SERIAL` as an integer backed by a sequence. `FLOAT` without a precision is double precision. All columns are nullable unless marked `NOT NULL` or declared as a primary key.

### users

One row represents one Spotify identity, including the Stage 2 demo identity.

```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    spotify_user_id VARCHAR(255) UNIQUE NOT NULL,
    display_name VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

The numeric `id` is the primary key. The unique `spotify_user_id` is the referenced key used by saved-track ownership.

### tracks

This shared catalog supplies candidate songs for Add track and for recommendation processing.

```sql
CREATE TABLE tracks (
    id SERIAL PRIMARY KEY,
    spotify_track_id VARCHAR(255) UNIQUE NOT NULL,
    track_name VARCHAR(500),
    artists TEXT,
    popularity INTEGER,
    acousticness FLOAT,
    danceability FLOAT,
    energy FLOAT,
    instrumentalness FLOAT,
    key_value FLOAT,
    liveness FLOAT,
    loudness FLOAT,
    mode_value FLOAT,
    speechiness FLOAT,
    tempo FLOAT,
    valence FLOAT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

The Spotify track ID identifies a catalog song uniquely. A missing feature can be stored as SQL NULL. The application normalizes non-finite floating-point values to JSON null before responding.

### user_tracks

Each row is one saved song for one user, including its saved audio-feature snapshot. This is the main table for the graded INSERT, UPDATE, DELETE, and report operations.

```sql
CREATE TABLE user_tracks (
    id SERIAL PRIMARY KEY,
    spotify_user_id VARCHAR(255) NOT NULL,
    spotify_track_id VARCHAR(255) NOT NULL,
    track_name VARCHAR(500),
    artists TEXT,
    acousticness FLOAT,
    danceability FLOAT,
    energy FLOAT,
    instrumentalness FLOAT,
    key_value FLOAT,
    liveness FLOAT,
    loudness FLOAT,
    mode_value FLOAT,
    speechiness FLOAT,
    tempo FLOAT,
    valence FLOAT,
    playlist_name VARCHAR(500),
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (spotify_user_id, spotify_track_id),
    CONSTRAINT user_tracks_user_fk
        FOREIGN KEY (spotify_user_id)
        REFERENCES users (spotify_user_id) ON DELETE CASCADE
);
```

The numeric `id` identifies a saved row for edits and removal. The composite unique constraint allows the same song to belong to different users and prevents the same user from saving it twice.

The UI calls `playlist_name` **Collection**. The API exposes it through `playlist_name AS collection`. A saved song has one collection label in this schema. Editing the collection updates this field. Collection choices are derived from existing rows using GROUP BY.

## Relationships

- **users to user_tracks is one-to-many.** `user_tracks_user_fk` enforces that every saved row belongs to an existing `users.spotify_user_id`. Deleting a user cascades to that user's saved tracks.
- **tracks to user_tracks is a logical one-to-many relationship** through `spotify_track_id`. There is currently no foreign-key constraint on this pair.

Add track performs INSERT ... SELECT from the catalog, copying the name, artist, and audio features. Existing import behavior also creates saved snapshots. Later catalog changes do not automatically rewrite saved features.