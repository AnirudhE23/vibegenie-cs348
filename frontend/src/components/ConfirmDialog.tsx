import { useState } from 'react'
import { deleteTrack } from '../api'
import type { SavedTrack } from '../types'
import { Dialog } from './Dialog'

type Props = { track: SavedTrack; onClose: () => void; onSaved: () => void }

export function ConfirmDialog({ track, onClose, onSaved }: Props) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  return <Dialog title="Remove track?" busy={busy} onClose={onClose}>
    <p>Remove <strong>{track.track_name}</strong> by {track.artists} from your library?</p>
    {error && <p role="alert" className="error-message">{error}</p>}
    <div className="dialog-actions"><button disabled={busy} onClick={onClose}>Cancel</button>
      <button className="primary" disabled={busy} onClick={async () => {
        setBusy(true)
        setError('')
        try { await deleteTrack(track.id); onSaved() }
        catch (error) { setError((error as Error).message) }
        finally { setBusy(false) }
      }}>{busy ? 'Removing...' : 'Remove track'}</button></div>
  </Dialog>
}
