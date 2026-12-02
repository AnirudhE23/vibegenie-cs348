export type SavedTrack = { id: number; spotify_track_id: string; track_name: string; artists: string; collection: string; energy: number | null; danceability: number | null; valence: number | null; tempo: number | null; acousticness: number | null; instrumentalness: number | null; liveness: number | null; loudness: number | null; speechiness: number | null; key_value: number | null; mode_value: number | null; added_at: string }
export type CatalogTrack = { spotify_track_id: string; track_name: string; artists: string; energy: number | null; danceability: number | null; already_saved: boolean }
export type CollectionOption = { name: string; track_count: number }
export const emptyFilters: ReportFilters = {
  collection: '', minEnergy: '', maxEnergy: '', minDanceability: '', maxDanceability: '',
}
export type ReportFilters = { collection: string; minEnergy: string; maxEnergy: string; minDanceability: string; maxDanceability: string }
export type ReportResult = { rows: SavedTrack[]; summary: { count: number; avg_energy: number | null; avg_danceability: number | null; avg_valence: number | null; avg_tempo: number | null } }
