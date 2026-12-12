import logging
import time

import pandas as pd
from spotipy.exceptions import SpotifyException


logger = logging.getLogger(__name__)


def _page_items(sp, page):
    while page:
        yield from (item for item in page.get("items") or [] if item is not None)
        page = sp.next(page) if page.get("next") else None


def get_all_playlists(sp):
    """Get all user playlists."""
    return list(_page_items(sp, sp.current_user_playlists(limit=50)))


def get_playlist_tracks(sp, playlist_id):
    """Get playlist entries, skipping playlists the user cannot read."""
    try:
        return list(_page_items(sp, sp.playlist_items(playlist_id, limit=50, additional_types=("track",))))
    except SpotifyException as error:
        if error.http_status != 403:
            raise
        logger.info("Skipping a playlist whose items Spotify did not authorize.")
        return []


def get_user_liked_songs(sp):
    """Get all user's liked songs."""
    tracks = []
    offset = 0
    while True:
        results = sp.current_user_saved_tracks(limit=50, offset=offset)
        if not results["items"]:
            break
        tracks.extend(results["items"])
        offset += 50
        if offset >= results["total"]:
            break
    return tracks


def get_user_top_tracks(sp, time_range="medium_term", limit=50):
    """Get user's top tracks for a given time range."""
    try:
        results = sp.current_user_top_tracks(limit=limit, time_range=time_range)
        return results["items"]
    except Exception as error:
        logger.warning("Could not get Spotify top tracks (%s).", type(error).__name__)
        return []


def extract_track_info(track_item, playlist_name="N/A", owner_id=""):
    """Extract standardized track information from either Spotify response shape."""
    if not isinstance(track_item, dict):
        return None
    track = track_item.get("item") or track_item.get("track") or track_item
    if not track.get("id") or track.get("type", "track") != "track":
        return None

    return {
        "Track Name": track["name"],
        "Album Name": (track.get("album") or {}).get("name", ""),
        "Artist(s)": ", ".join(a["name"] for a in (track.get("artists") or [])),
        "Playlist Name": playlist_name,
        "Track ID": track["id"],
        "Popularity": track.get("popularity") or 0,
        "Owner ID": owner_id,
        "ISRC": (track.get("external_ids") or {}).get("isrc"),
    }


def get_all_user_tracks(sp):
    """Collect and deduplicate playlist tracks, liked songs, and top tracks."""
    all_tracks = []
    for playlist in get_all_playlists(sp):
        for item in get_playlist_tracks(sp, playlist["id"]):
            track = extract_track_info(item, playlist["name"], playlist["owner"]["id"])
            if track:
                all_tracks.append(track)

    for item in get_user_liked_songs(sp):
        track = extract_track_info(item, "Liked Songs")
        if track:
            all_tracks.append(track)

    for term in ("short_term", "medium_term", "long_term"):
        for item in get_user_top_tracks(sp, term):
            track = extract_track_info(item, f"Top Tracks ({term})")
            if track:
                all_tracks.append(track)

    columns = ["Track Name", "Album Name", "Artist(s)", "Playlist Name", "Track ID",
               "Popularity", "Owner ID", "ISRC"]
    return pd.DataFrame(all_tracks, columns=columns).drop_duplicates(subset=["Track ID"])


def create_playlist_from_recommendations(sp, recommendations, playlist_name="VibeGenie Playlist", is_public=False):
    """Create a Spotify playlist and report tracks added, skipped, or failed."""
    track_ids = []
    skipped_tracks = []
    for recommendation in recommendations:
        if recommendation.get("track_id"):
            track_ids.append(recommendation["track_id"])
        else:
            skipped_tracks.append({
                "track_name": recommendation.get("track_name", "Unknown"),
                "artists": recommendation.get("artists", "Unknown"),
                "reason": "No track ID found",
            })

    stats = {
        "total_recommendations": len(recommendations),
        "tracks_added": 0,
        "tracks_skipped": len(skipped_tracks),
    }
    if len(track_ids) < 3:
        return {
            "success": False,
            "error": f"Not enough valid tracks found ({len(track_ids)} tracks). Need at least 3 tracks to create a playlist.",
            "playlist_info": None,
            "stats": stats,
        }

    try:
        playlist = sp.current_user_playlist_create(
            name=playlist_name,
            public=is_public,
            description="AI-powered music recommendations from VibeGenie",
        )
        playlist_id = playlist["id"]
        playlist_url = playlist["external_urls"]["spotify"]
    except Exception as error:
        logger.warning("Could not create Spotify playlist (%s).", type(error).__name__)
        return {
            "success": False,
            "error": "Failed to create playlist. Check your Spotify connection and playlist permissions.",
            "playlist_info": None,
            "stats": stats,
        }

    failed_tracks = []
    for start in range(0, len(track_ids), 100):
        batch = track_ids[start:start + 100]
        try:
            if "snapshot_id" in sp.playlist_add_items(playlist_id, batch):
                stats["tracks_added"] += len(batch)
            else:
                failed_tracks.extend(batch)
            time.sleep(0.1)
        except Exception:
            logger.warning("Spotify rejected a playlist batch. Trying tracks individually.")
            for track_id in batch:
                try:
                    sp.playlist_add_items(playlist_id, [track_id])
                    stats["tracks_added"] += 1
                except Exception:
                    failed_tracks.append(track_id)

    stats["tracks_failed"] = len(failed_tracks)
    return {
        "success": True,
        "playlist_info": {
            "id": playlist_id,
            "name": playlist_name,
            "url": playlist_url,
            "public": is_public,
            "total_tracks": stats["tracks_added"],
        },
        "stats": stats,
        "skipped_tracks": skipped_tracks,
        "failed_tracks": failed_tracks,
    }
