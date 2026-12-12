import { useCallback, useEffect, useRef, useState } from 'react'
import { getCollections, getLibrary } from '../api'
import type { SessionUser } from '../api'
import { AddTrackDialog } from '../components/AddTrackDialog'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EditCollectionDialog } from '../components/EditCollectionDialog'
import { ImportPanel } from '../components/ImportPanel'
import { TrackTable } from '../components/TrackTable'
import type { CollectionOption, SavedTrack } from '../types'

type OpenDialog = { kind: 'add' } | { kind: 'edit' | 'remove'; track: SavedTrack }

export function LibraryScreen({ mode, onOpenRecommendations }: {
  mode: SessionUser['mode']
  onOpenRecommendations: () => void
}) {
  const [tracks, setTracks] = useState<SavedTrack[]>([])
  const [collections, setCollections] = useState<CollectionOption[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [dialog, setDialog] = useState<OpenDialog | null>(null)
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('recent')
  const [importOpen, setImportOpen] = useState(false)
  const libraryRequest = useRef(0)
  const syncButton = useRef<HTMLButtonElement>(null)

  const emptySpotifyLibrary = mode === 'spotify' && !loading && !error && tracks.length === 0

  const query = search.trim().toLocaleLowerCase()
  const visibleTracks = tracks.filter(track =>
    (track.track_name ?? '').toLocaleLowerCase().includes(query)
    || (track.artists ?? '').toLocaleLowerCase().includes(query))
  if (sort === 'song') visibleTracks.sort((a, b) => (a.track_name ?? '').localeCompare(b.track_name ?? ''))
  if (sort === 'artist') visibleTracks.sort((a, b) => (a.artists ?? '').localeCompare(b.artists ?? ''))
  if (sort === 'energy') visibleTracks.sort((a, b) => (b.energy ?? -1) - (a.energy ?? -1))

  const load = useCallback(() => {
    const current = ++libraryRequest.current
    return Promise.all([getLibrary(), getCollections()]).then(([rows, options]) => {
      if (current !== libraryRequest.current) return
      setTracks(rows)
      setCollections(options)
      setError('')
    }).catch(error => {
      if (current === libraryRequest.current) setError((error as Error).message)
    }).finally(() => {
      if (current === libraryRequest.current) setLoading(false)
    })
  }, [])

  useEffect(() => {
    void load()
    return () => { libraryRequest.current += 1 }
  }, [load])

  function reload() {
    setLoading(true)
    setError('')
    void load()
  }

  function saved(message: string) {
    setDialog(null)
    setNotice(message)
    reload()
  }

  return <>
    <div className="page-heading library-heading">
      <div><h1>My Library</h1><p>Browse and organize the tracks you’ve saved.</p></div>
      <div className="library-heading-actions">
        {mode === 'spotify' && !loading && !error && tracks.length > 0 &&
          <button ref={syncButton} aria-expanded={importOpen} onClick={() => setImportOpen(true)}
            disabled={importOpen}>Sync from Spotify</button>}
        {!emptySpotifyLibrary &&
          <button className="primary" disabled={loading || !!error} onClick={() => setDialog({ kind: 'add' })}>+ Add track</button>}
      </div>
    </div>
    {notice && <p className="notice" role="status">{notice}</p>}
    {mode === 'spotify' && (importOpen || emptySpotifyLibrary) && <ImportPanel
      empty={tracks.length === 0}
      focusOnOpen={importOpen}
      onAddTrack={() => setDialog({ kind: 'add' })}
      onComplete={() => {
        setImportOpen(true)
        void load()
      }}
      onDismiss={() => {
        setImportOpen(false)
        requestAnimationFrame(() => syncButton.current?.focus())
      }}
      onOpenRecommendations={onOpenRecommendations}
    />}
    {error ? <div className="load-state" role="alert"><p>{error}</p><button onClick={reload}>Retry</button></div>
      : loading ? <div className="load-state" role="status">Loading your library...</div>
      : tracks.length === 0 ? (mode === 'demo' &&
        <div className="load-state"><h2>Your library is empty</h2><p>Add a track from the catalog to start your collection.</p></div>)
      : <section className="table-panel" aria-label="Library tracks">
        <div className="panel-heading"><h2>Saved tracks <span className="count">{tracks.length}</span></h2>
          <span>{collections.length} {collections.length === 1 ? 'collection' : 'collections'}</span></div>
        <div className="library-toolbar">
          <label>Search saved tracks<input type="search" value={search} placeholder="Song or artist"
            onChange={event => setSearch(event.target.value)} /></label>
          <label>Sort by<select value={sort} onChange={event => setSort(event.target.value)}>
            <option value="recent">Recently added</option><option value="song">Song A–Z</option>
            <option value="artist">Artist A–Z</option><option value="energy">Highest energy</option>
          </select></label>
          {search && <button onClick={() => setSearch('')}>Clear search</button>}
        </div>
        <p className="search-count" role="status">{visibleTracks.length} of {tracks.length} tracks</p>
        {visibleTracks.length === 0 ? <div className="load-state"><p>No saved tracks match “{search}”. Try another song or artist.</p></div>
          : <TrackTable tracks={visibleTracks} renderActions={track => <div className="row-actions">
          <button aria-label={`Edit collection for ${track.track_name}`} onClick={() => setDialog({ kind: 'edit', track })}>Edit collection</button>
          <button aria-label={`Remove ${track.track_name}`} onClick={() => setDialog({ kind: 'remove', track })}>Remove</button>
        </div>} />}
      </section>}
    {dialog?.kind === 'add' && <AddTrackDialog collections={collections} onClose={() => setDialog(null)} onSaved={() => saved('Track added to your library.')} />}
    {dialog?.kind === 'edit' && <EditCollectionDialog track={dialog.track} collections={collections} onClose={() => setDialog(null)} onSaved={() => saved('Collection updated.')} />}
    {dialog?.kind === 'remove' && <ConfirmDialog track={dialog.track} onClose={() => setDialog(null)} onSaved={() => saved('Track removed from your library.')} />}
  </>
}
