import { useCallback, useEffect, useState } from 'react'
import { getCollections, getLibrary } from '../api'
import { AddTrackDialog } from '../components/AddTrackDialog'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EditCollectionDialog } from '../components/EditCollectionDialog'
import { TrackTable } from '../components/TrackTable'
import type { CollectionOption, SavedTrack } from '../types'

type OpenDialog = { kind: 'add' } | { kind: 'edit' | 'remove'; track: SavedTrack }

export function LibraryScreen() {
  const [tracks, setTracks] = useState<SavedTrack[]>([])
  const [collections, setCollections] = useState<CollectionOption[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [dialog, setDialog] = useState<OpenDialog | null>(null)
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('recent')

  const query = search.trim().toLocaleLowerCase()
  const visibleTracks = tracks.filter(track =>
    (track.track_name ?? '').toLocaleLowerCase().includes(query)
    || (track.artists ?? '').toLocaleLowerCase().includes(query))
  if (sort === 'song') visibleTracks.sort((a, b) => (a.track_name ?? '').localeCompare(b.track_name ?? ''))
  if (sort === 'artist') visibleTracks.sort((a, b) => (a.artists ?? '').localeCompare(b.artists ?? ''))
  if (sort === 'energy') visibleTracks.sort((a, b) => (b.energy ?? -1) - (a.energy ?? -1))

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [rows, options] = await Promise.all([getLibrary(), getCollections()])
      setTracks(rows)
      setCollections(options)
    } catch (error) {
      setError((error as Error).message)
    } finally { setLoading(false) }
  }, [])

  useEffect(() => {
    let active = true
    Promise.all([getLibrary(), getCollections()]).then(([rows, options]) => {
      if (active) {
        setTracks(rows)
        setCollections(options)
      }
    }).catch(error => {
      if (active) setError((error as Error).message)
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  function saved(message: string) {
    setDialog(null)
    setNotice(message)
    void load()
  }

  return <>
    <div className="page-heading">
      <div><h1>My Library</h1><p>Your saved tracks. The starting point for your next discovery.</p></div>
      <button className="primary" disabled={loading || !!error} onClick={() => setDialog({ kind: 'add' })}>+ Add track</button>
    </div>
    {notice && <p className="notice" role="status">{notice}</p>}
    {error ? <div className="load-state" role="alert"><p>{error}</p><button onClick={() => void load()}>Retry</button></div>
      : loading ? <div className="load-state" role="status">Loading your library...</div>
      : tracks.length === 0 ? <div className="load-state"><h2>Your library is empty</h2><p>Add a track from the catalog to start your collection.</p></div>
      : <section className="table-panel" aria-label="Library tracks">
        <div className="panel-heading"><h2>Saved tracks <span className="count">{tracks.length}</span></h2><span>{collections.length} collections</span></div>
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
