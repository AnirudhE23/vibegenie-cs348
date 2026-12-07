import type { RecommendationTrack } from './types'

const columns: (keyof RecommendationTrack)[] = [
  'track_id', 'track_name', 'artists', 'popularity', 'similarity_score',
  'source_mood', 'source_track', 'source_artist', 'spotify_url',
]

function csvCell(value: string | number | null | undefined) {
  let text = String(value ?? '')
  if (/^[=+\-@]/.test(text.trimStart())) text = "'" + text
  return '"' + text.replaceAll('"', '""') + '"'
}

export function toCsv(tracks: RecommendationTrack[]) {
  const rows = tracks.map(track => columns.map(column => csvCell(track[column])).join(','))
  return '\uFEFF' + [columns.join(','), ...rows].join('\r\n') + '\r\n'
}
