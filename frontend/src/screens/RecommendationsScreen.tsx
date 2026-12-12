import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { createPlaylist, getProfile, getRecommendations } from '../api'
import type { SessionUser } from '../api'
import { toCsv } from '../toCsv'
import { energyPreferences } from '../types'
import type { EnergyPreference, PlaylistResult, RecommendationProfile, RecommendationResult, RecommendationTrack } from '../types'

type Props = {
  active: boolean
  mode: SessionUser['mode']
  results: RecommendationResult | null
  onResults: (results: RecommendationResult) => void
  onOpenLibrary: () => void
}

const percent = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })
const count = new Intl.NumberFormat()

export function RecommendationsScreen({ active, mode, results, onResults, onOpenLibrary }: Props) {
  const [profile, setProfile] = useState<RecommendationProfile | null>(null)
  const [profileError, setProfileError] = useState('')
  const [profileRetry, setProfileRetry] = useState(0)
  const [selected, setSelected] = useState<string[] | null>(null)
  const [amount, setAmount] = useState('20')
  const [diversity, setDiversity] = useState(0.3)
  const [energyPreference, setEnergyPreference] = useState<EnergyPreference>('Match My Taste')
  const [appliedEnergy, setAppliedEnergy] = useState<EnergyPreference>('Match My Taste')
  const [quick, setQuick] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [generateError, setGenerateError] = useState('')
  const resultHeading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    getProfile(controller.signal).then(next => {
      if (controller.signal.aborted) return
      setProfile(next)
      setProfileError('')
    }).catch((error: Error) => {
      if (!controller.signal.aborted) setProfileError(error.message)
    })
    return () => controller.abort()
  }, [active, profileRetry])

  useEffect(() => {
    const heading = resultHeading.current
    if (results && heading && !heading.closest('[hidden]')) heading.focus()
  }, [results])

  const selectedMoods = profile?.moods.map(item => item.mood)
    .filter(mood => selected === null || selected.includes(mood)) ?? []

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (generating) return
    setGenerating(true)
    setGenerateError('')
    try {
      onResults(await getRecommendations({
        n: Number(amount), quick_mode: quick, selected_moods: selectedMoods, diversity_level: diversity,
        energy_preference: energyPreference,
      }))
      setAppliedEnergy(energyPreference)
    } catch (error) {
      setGenerateError((error as Error).message)
    } finally {
      setGenerating(false)
    }
  }

  return (
    <div className="recommendations">
      <div className="page-heading">
        <div>
          <h1>Recommendations</h1>
          {profile && (
            <p>{count.format(profile.total_tracks)} saved tracks · {count.format(profile.tracks_with_features)} with audio features</p>
          )}
        </div>
      </div>

      {!profile && !profileError && <p className="load-state" role="status">Loading the recommendation model and your music profile…</p>}
      {profileError && (
        <div className="load-state">
          <p className="error-message" role="alert">{profileError}</p>
          <button type="button" onClick={() => { setProfileError(''); setProfileRetry(value => value + 1) }}>Retry profile</button>
        </div>
      )}
      {profile && (
        <>
          {profile.listening_patterns.length > 0 && (
            <div className="table-panel recommendation-insights">
              <section aria-labelledby="listening-patterns">
                <h2 id="listening-patterns">Listening patterns</h2>
                <ul className="listening-list">
                  {profile.listening_patterns.map(pattern => (
                    <li key={pattern.type}><strong>{pattern.type}</strong><p>{pattern.description}</p></li>
                  ))}
                </ul>
              </section>
              <section aria-labelledby="mood-breakdown">
                <h2 id="mood-breakdown">Mood breakdown</h2>
                <ul className="mood-breakdown">
                  {profile.moods.map(item => (
                    <li key={item.mood}>
                      <div><span>{item.mood}</span><span>{percent.format(item.percentage)}% · {item.count} tracks</span></div>
                      <span className="mood-meter" aria-hidden="true"><span style={{ width: `${item.percentage}%` }} /></span>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          )}

          {profile.can_recommend ? (
            <form className="filter-panel recommendation-options" onSubmit={generate} aria-labelledby="recommendation-options">
              <h2 id="recommendation-options">Recommendation options</h2>
              <fieldset disabled={generating}>
                <legend>Moods</legend>
                <div className="mood-options">
                  {profile.moods.map(item => (
                    <label className="recommendation-check" key={item.mood}>
                      <input type="checkbox" checked={selectedMoods.includes(item.mood)}
                        onChange={event => setSelected(event.target.checked
                          ? [...selectedMoods, item.mood] : selectedMoods.filter(mood => mood !== item.mood))} />
                      <span>{item.mood} <small>{percent.format(item.percentage)}%</small></span>
                    </label>
                  ))}
                </div>
                {selectedMoods.length === 0 && <p>With no moods selected, VibeGenie uses all your moods.</p>}
                <div className="recommendation-settings">
                  <div className="recommendation-field">
                    <span><label htmlFor="recommendation-diversity">Diversity</label> <output htmlFor="recommendation-diversity">{diversity.toFixed(1)}</output></span>
                    <input id="recommendation-diversity" type="range" min="0" max="1" step="0.1"
                      value={diversity} onChange={event => setDiversity(event.currentTarget.valueAsNumber)}
                      aria-describedby="diversity-hint" />
                    <small id="diversity-hint">Higher is more varied.</small>
                  </div>
                  <label className="recommendation-field">
                    <span>Number of songs</span>
                    <input type="number" min="5" max="50" required value={amount}
                      onChange={event => setAmount(event.currentTarget.value)} />
                  </label>
                  <label className="recommendation-field">
                    <span>Energy Preference</span>
                    <select value={energyPreference} onChange={event => setEnergyPreference(event.currentTarget.value as EnergyPreference)}>
                      {energyPreferences.map(preference => <option key={preference}>{preference}</option>)}
                    </select>
                  </label>
                  <label className="recommendation-check quick-mode">
                    <input type="checkbox" checked={quick} onChange={event => setQuick(event.target.checked)}
                      aria-describedby="quick-mode-hint" />
                    <span>Quick mode <small id="quick-mode-hint">Faster, slightly less varied.</small></span>
                  </label>
                </div>
              </fieldset>
              <button className="primary" type="submit" disabled={generating}>
                {generating ? 'Generating…' : 'Generate recommendations'}
              </button>
              {generating && <span className="sr-only" role="status">Generating recommendations.</span>}
              {generateError && <p className="error-message" role="alert">{generateError}</p>}
            </form>
          ) : (
            <section className="load-state">
              <h2>{profile.total_tracks === 0 ? 'Your library is empty' : 'More tracks needed'}</h2>
              <p>{profile.total_tracks === 0
                ? (mode === 'spotify' ? 'Import or add tracks in My Library to get personalized recommendations.'
                  : 'Add tracks to your library to get personalized recommendations.')
                : profile.reason}</p>
              <button type="button" onClick={onOpenLibrary}>Go to My Library</button>
            </section>
          )}
        </>
      )}

      {results && (
        <section className="table-panel recommendation-results" aria-labelledby="recommendation-results">
          <div className="panel-heading">
            <h2 id="recommendation-results" tabIndex={-1} ref={resultHeading}>Results</h2>
            <div className="recommendation-results-actions">
              <span role="status">
                {count.format(results.recommendations.length)} {results.recommendations.length === 1 ? 'track' : 'tracks'}
                {appliedEnergy !== 'Match My Taste' && ` · ${appliedEnergy}`}
              </span>
              {results.recommendations.length > 0 && <a href="#recommendation-export">Jump to save and export</a>}
            </div>
          </div>
          {results.reason && <p className="recommendation-result-note">{results.reason}</p>}
          {results.recommendations.length > 0 ? (
            <ol className="recommendation-list">
              {results.recommendations.map(track => (
                <li key={track.track_id}>
                  <div className="recommendation-track">
                    <div>
                      <strong>{track.track_name}</strong>
                      <p>{track.artists}</p>
                      {track.source_track && track.source_track !== 'Unknown' && (
                        <p>Similar to {track.source_track}{track.source_artist && track.source_artist !== 'Unknown' && ` · ${track.source_artist}`}</p>
                      )}
                    </div>
                    {track.source_mood && <span className="collection">{track.source_mood}</span>}
                    <a href={track.spotify_url} target="_blank" rel="noreferrer"
                      aria-label={`Open in Spotify: ${track.track_name}`}>Open in Spotify</a>
                  </div>
                </li>
              ))}
            </ol>
          ) : <p className="recommendation-result-note">Try another mood or change the diversity setting, then generate again.</p>}
        </section>
      )}

      {results && results.recommendations.length > 0 && (
        <RecommendationExport
          key={results.recommendations.map(track => track.track_id).join(',')}
          tracks={results.recommendations} mode={mode} />
      )}

      {profile && (
        <div className="recommendation-profile-notes">
          {profile.top_tracks.length > 0 && (
            <details className="feature-guide recommendation-top">
              <summary>Top tracks used <span>({profile.top_tracks.length})</span></summary>
              <ul>
                {profile.top_tracks.map(track => (
                  <li key={track.track_id}><strong>{track.track_name}</strong><p>{track.artists} · {track.collection}</p></li>
                ))}
              </ul>
            </details>
          )}
          {profile.tracks_with_features > 0 && (
            <p><strong>Music style</strong> · {profile.style.join(' · ') || 'No strong energy, danceability, or mood trend.'}</p>
          )}
          <p className="recommendation-model">{profile.model.model_type} · {count.format(profile.model.total_songs)} songs · {profile.model.embedding_dim} dimensions</p>
        </div>
      )}
    </div>
  )
}

function RecommendationExport({ tracks, mode }: { tracks: RecommendationTrack[]; mode: SessionUser['mode'] }) {
  const [name, setName] = useState('VibeGenie Playlist')
  const [isPublic, setIsPublic] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [playlist, setPlaylist] = useState<PlaylistResult | null>(null)

  function download() {
    const url = URL.createObjectURL(new Blob([toCsv(tracks)], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'ai_music_recommendations.csv'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving || !name.trim()) return
    setSaving(true)
    setError('')
    setPlaylist(null)
    try {
      setPlaylist(await createPlaylist(name.trim(), isPublic, tracks.map(track => track.track_id)))
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="table-panel recommendation-export" aria-labelledby="recommendation-export">
      <div className="recommendation-export-header">
        <h2 id="recommendation-export" tabIndex={-1}>Save and export</h2>
        <button type="button" onClick={download}>Download CSV</button>
      </div>
      {mode === 'demo' ? (
        <a href="/api/auth/login">Connect with Spotify to save playlists</a>
      ) : tracks.length < 3 ? (
        <p>Generate at least 3 tracks to save a Spotify playlist.</p>
      ) : (
        <form onSubmit={save}>
          <fieldset className="playlist-fields" disabled={saving}>
            <label className="recommendation-field">
              <span>Playlist name</span>
              <input type="text" value={name} maxLength={100} required onChange={event => setName(event.target.value)} />
            </label>
            <label className="recommendation-check">
              <input type="checkbox" checked={isPublic} onChange={event => setIsPublic(event.target.checked)} />
              <span>Make public</span>
            </label>
            <button type="submit" className="primary" disabled={!name.trim()}>{saving ? 'Saving playlist…' : 'Save as Spotify playlist'}</button>
          </fieldset>
          {saving && <span className="sr-only" role="status">Saving playlist.</span>}
          {error && <p className="error-message" role="alert">{error} Select Save as Spotify playlist to retry.</p>}
        </form>
      )}
      {playlist && (
        <div className="playlist-result">
          <p role="status">
            <strong>{playlist.playlist_info.name}</strong> · {playlist.playlist_info.public ? 'Public' : 'Private'} · {playlist.stats.tracks_added} tracks added
            {(playlist.stats.tracks_skipped > 0 || playlist.stats.tracks_failed > 0) &&
              ` · ${playlist.stats.tracks_skipped} skipped · ${playlist.stats.tracks_failed} failed`}
          </p>
          <a href={playlist.playlist_info.url} target="_blank" rel="noreferrer">Open playlist in Spotify</a>
        </div>
      )}
    </section>
  )
}
