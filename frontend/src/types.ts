export type SavedTrack = { id: number; spotify_track_id: string; track_name: string; artists: string; collection: string; energy: number | null; danceability: number | null; valence: number | null; tempo: number | null; acousticness: number | null; instrumentalness: number | null; liveness: number | null; loudness: number | null; speechiness: number | null; key_value: number | null; mode_value: number | null; added_at: string }
export type CatalogTrack = { spotify_track_id: string; track_name: string; artists: string; energy: number | null; danceability: number | null; already_saved: boolean }
export type CollectionOption = { name: string; track_count: number }
export type ImportProgress = {
  stage: 'spotify' | 'features' | 'saving'
  done: number
  total: number | null
  message: string
}
export type ImportSummary = {
  found: number
  added: number
  already_saved: number
  skipped_no_features: number
  catalog_added: number
  seconds: { spotify: number; cache_lookup: number; batch: number; fallback: number; store: number; total: number }
}
export type ImportEvent = ImportProgress | { stage: 'done'; summary: ImportSummary } | { stage: 'error'; message: string }

export const emptyFilters: ReportFilters = {
  collection: '', minEnergy: '', maxEnergy: '', minDanceability: '', maxDanceability: '',
}
export type ReportFilters = { collection: string; minEnergy: string; maxEnergy: string; minDanceability: string; maxDanceability: string }
export type ReportResult = { rows: SavedTrack[]; summary: { count: number; avg_energy: number | null; avg_danceability: number | null; avg_valence: number | null; avg_tempo: number | null } }

export type RecommendationProfile = {
  model: { total_songs: number; embedding_dim: number; model_type: string }
  total_tracks: number
  tracks_with_features: number
  can_recommend: boolean
  reason: string | null
  listening_patterns: { type: string; mood?: string; percentage?: number; description: string }[]
  moods: { mood: string; count: number; percentage: number }[]
  style: string[]
  top_tracks: { track_id: string; track_name: string; artists: string; collection: string }[]
}

export const energyPreferences = ['Match My Taste', 'High Energy', 'Medium Energy', 'Low Energy', 'Mixed'] as const
export type EnergyPreference = typeof energyPreferences[number]

export type RecommendationOptions = {
  n: number
  quick_mode: boolean
  selected_moods: string[]
  diversity_level: number
  energy_preference: EnergyPreference
}

export type RecommendationTrack = {
  track_id: string
  track_name: string
  artists: string
  popularity: number | null
  similarity_score: number | null
  source_mood?: string
  source_track?: string
  source_artist?: string
  spotify_url: string
}

export type RecommendationResult = { recommendations: RecommendationTrack[]; reason: string | null }
export type PlaylistResult = {
  playlist_info: { name: string; url: string; public: boolean }
  stats: { tracks_added: number; tracks_skipped: number; tracks_failed: number }
}
