import { useEffect, useState } from 'react'
import { addTrack, searchCatalog } from '../api'
import type { CatalogTrack, CollectionOption } from '../types'
import { CollectionField } from './CollectionField'
import { Dialog } from './Dialog'

type Props = { collections: CollectionOption[]; onClose: () => void; onSaved: () => void }

export function AddTrackDialog({ collections, onClose, onSaved }: Props) {
  const [query, setQuery] = useState('')
  const [collection, setCollection] = useState('')
  const [results, setResults] = useState<CatalogTrack[]>([])
  const [loading, setLoading] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [searched, setSearched] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      if (query.trim().length < 2) return
      setLoading(true)
      setError('')
      try {
        const rows = await searchCatalog(query.trim(), controller.signal)
        if (!controller.signal.aborted) {
          setResults(rows)
          setSearched(true)
        }
      } catch (error) {
        if (!controller.signal.aborted) setError((error as Error).message)
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }, 300)
    return () => { clearTimeout(timer); controller.abort() }
  }, [query])

  async function save(track: CatalogTrack) {
    setBusy(true)
    setError('')
    try {
      await addTrack(track.spotify_track_id, collection.trim())
      onSaved()
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return <Dialog title="Add track" busy={busy} onClose={onClose}>
    <CollectionField collections={collections} value={collection} onChange={setCollection} />
    <label className="dialog-field">Search catalog
      <input autoFocus type="search" value={query} disabled={busy}
        placeholder="Song or artist (at least 2 characters)"
        onChange={event => {
          setQuery(event.target.value)
          setResults([])
          setSearched(false)
          setLoading(false)
          setError('')
        }} />
    </label>
    {error && <p role="alert" className="error-message">{error}</p>}
    <div className="search-results" aria-busy={loading}>
      {loading && <p role="status">Searching catalog...</p>}
      {!loading && searched && results.length === 0 && <p>No tracks found. Try another song or artist.</p>}
      {results.map(track => <div className="search-result" key={track.spotify_track_id}>
        <div><strong>{track.track_name}</strong><p>{track.artists}</p></div>
        <button className="primary" disabled={busy || track.already_saved || !collection.trim()}
          onClick={() => save(track)}>{track.already_saved ? 'Saved' : busy ? 'Saving...' : 'Save'}</button>
      </div>)}
    </div>
  </Dialog>
}
