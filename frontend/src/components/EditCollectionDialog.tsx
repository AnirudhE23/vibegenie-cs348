import { useState } from 'react'
import { updateCollection } from '../api'
import type { CollectionOption, SavedTrack } from '../types'
import { CollectionField } from './CollectionField'
import { Dialog } from './Dialog'

type Props = { track: SavedTrack; collections: CollectionOption[]; onClose: () => void; onSaved: () => void }

export function EditCollectionDialog({ track, collections, onClose, onSaved }: Props) {
  const [collection, setCollection] = useState(track.collection ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  return <Dialog title="Edit collection" busy={busy} onClose={onClose}>
    <p>{track.track_name} · {track.artists}</p>
    <form onSubmit={async event => {
      event.preventDefault()
      setBusy(true)
      setError('')
      try {
        await updateCollection(track.id, collection.trim())
        onSaved()
      } catch (error) {
        setError((error as Error).message)
      } finally { setBusy(false) }
    }}>
      <fieldset disabled={busy}>
        <CollectionField collections={collections} value={collection} onChange={setCollection} />
      </fieldset>
      {error && <p role="alert" className="error-message">{error}</p>}
      <div className="dialog-actions"><button type="button" disabled={busy} onClick={onClose}>Cancel</button>
        <button className="primary" disabled={busy || !collection.trim()}>{busy ? 'Saving...' : 'Save changes'}</button></div>
    </form>
  </Dialog>
}
