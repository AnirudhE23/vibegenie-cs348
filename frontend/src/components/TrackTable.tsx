import type { ReactNode } from 'react'
import type { SavedTrack } from '../types'

type Props = {
  tracks: SavedTrack[]
  renderActions?: (track: SavedTrack) => ReactNode
}

const audioColumns = [
  ['energy', 'Energy'], ['danceability', 'Danceability'],
  ['valence', 'Valence'], ['tempo', 'Tempo (BPM)'],
  ['acousticness', 'Acousticness'], ['instrumentalness', 'Instrumentalness'],
  ['liveness', 'Liveness'], ['loudness', 'Loudness (dB)'],
  ['speechiness', 'Speechiness'], ['key_value', 'Key'], ['mode_value', 'Mode'],
] as const
const pitchClasses = ['C', 'C♯', 'D', 'D♯', 'E', 'F', 'F♯', 'G', 'G♯', 'A', 'A♯', 'B']
const featureDescriptions = [
  ['Energy', '0–1. Higher values suggest more intense, active sound.'],
  ['Danceability', '0–1. Higher values suggest stronger suitability for dancing.'],
  ['Valence', '0–1. Higher values suggest a more positive musical mood.'],
  ['Tempo', 'Estimated speed in beats per minute (BPM).'],
  ['Acousticness', '0–1 confidence that a track is acoustic.'],
  ['Instrumentalness', '0–1 prediction that a track has no vocals. Higher means more instrumental.'],
  ['Liveness', '0–1. Higher values suggest a greater likelihood of a live audience.'],
  ['Loudness', 'Average loudness in decibels (dB). Values closer to zero are louder.'],
  ['Speechiness', '0–1. Higher values suggest more spoken words.'],
  ['Key', 'Estimated musical pitch class, shown as a note name.'],
  ['Mode', 'Estimated major or minor tonality.'],
]

function feature(track: SavedTrack, key: typeof audioColumns[number][0]) {
  const value = track[key]
  if (value === null || value === undefined || (key === 'key_value' && value === -1)) {
    return <span aria-label="Not available">—</span>
  }
  if (key === 'key_value') return pitchClasses[value] ?? String(value)
  if (key === 'mode_value') return value === 1 ? 'Major' : value === 0 ? 'Minor' : String(value)
  return <span title={String(value)}>{value > 0 && value < 0.005 ? '<0.01' : value.toFixed(2)}</span>
}

export function TrackTable({ tracks, renderActions }: Props) {
  return <>
    <div className="table-tools">
      <span>Scroll horizontally to explore all 11 audio features.</span>
      <details className="feature-guide">
        <summary>Audio feature guide</summary>
        <dl>{featureDescriptions.map(([name, description]) => <div key={name}>
          <dt>{name}</dt><dd>{description}</dd>
        </div>)}</dl>
        <p>Unavailable values appear as a dash. Small positive values below rounding precision appear as &lt;0.01.</p>
      </details>
    </div>
    <div className="table-scroll" role="region" aria-label="Track data and audio features" tabIndex={0}>
    <table>
      <caption className="sr-only">
        Saved tracks and audio features. Scroll horizontally for more columns.
        Tempo is in beats per minute and loudness in decibels.
      </caption>
      <thead>
        <tr>
          <th scope="col" className="song-column">Song</th>
          <th scope="col">Artist</th>
          <th scope="col">Collection</th>
          {audioColumns.map(([key, label]) => <th scope="col" className="numeric" key={key}>{label}</th>)}
          {renderActions && <th scope="col" className="actions">Actions</th>}
        </tr>
      </thead>
      <tbody>
        {tracks.map(track => <tr key={track.id}>
          <th scope="row" className="song-column">{track.track_name}</th>
          <td>{track.artists}</td>
          <td><span className="collection">{track.collection}</span></td>
          {audioColumns.map(([key]) => <td className="numeric" key={key}>{feature(track, key)}</td>)}
          {renderActions && <td className="actions">{renderActions(track)}</td>}
        </tr>)}
      </tbody>
    </table>
  </div></>
}
