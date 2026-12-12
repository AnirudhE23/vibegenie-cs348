import { useEffect, useRef, useState } from 'react'
import { importLibrary, ImportRejected } from '../api'
import type { ImportProgress, ImportSummary } from '../types'

type Props = {
  empty: boolean
  focusOnOpen: boolean
  onAddTrack: () => void
  onComplete: () => void
  onDismiss: () => void
  onOpenRecommendations: () => void
}

type State =
  | { kind: 'prompt' }
  | { kind: 'running'; progress: ImportProgress }
  | { kind: 'done'; summary: ImportSummary }
  | { kind: 'failed'; message: string; confirmed: boolean }
  | { kind: 'cancelled' }

const stages = { spotify: 'Reading Spotify', features: 'Finding audio features', saving: 'Saving to My Library' }
const count = new Intl.NumberFormat()
const duration = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })

export function ImportPanel({ empty, focusOnOpen, onAddTrack, onComplete, onDismiss, onOpenRecommendations }: Props) {
  const [state, setState] = useState<State>({ kind: 'prompt' })
  const request = useRef<AbortController | null>(null)
  const panel = useRef<HTMLElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => () => request.current?.abort(), [])
  useEffect(() => {
    const section = panel.current
    if (!section || section.closest('[hidden]')) return
    const focused = document.activeElement
    if ((state.kind === 'prompt' && focusOnOpen) ||
        (state.kind !== 'prompt' && (focused === document.body || section.contains(focused)))) {
      heading.current?.focus()
    }
  }, [state.kind, focusOnOpen])

  async function start() {
    if (request.current) return
    const controller = new AbortController()
    request.current = controller
    setState({ kind: 'running', progress: { stage: 'spotify', done: 0, total: null, message: 'Connecting to Spotify…' } })
    try {
      const summary = await importLibrary(progress => {
        if (!controller.signal.aborted) setState({ kind: 'running', progress })
      }, controller.signal)
      if (!controller.signal.aborted) {
        setState({ kind: 'done', summary })
        onComplete()
      }
    } catch (error) {
      if (!controller.signal.aborted) {
        const status = (error as { status?: number }).status
        const confirmed = error instanceof ImportRejected || (status !== undefined && status >= 400 && status < 500)
        setState({
          kind: 'failed', confirmed,
          message: confirmed && error instanceof Error ? error.message : 'VibeGenie lost the import response.',
        })
        if (!confirmed) onComplete()
      }
    } finally {
      if (request.current === controller) request.current = null
    }
  }

  function cancel() {
    if (state.kind !== 'running' || state.progress.stage === 'saving') return
    request.current?.abort()
    request.current = null
    setState({ kind: 'cancelled' })
  }

  function dismiss() {
    if (empty) {
      setState({ kind: 'prompt' })
      heading.current?.focus()
    }
    onDismiss()
  }

  const title = state.kind === 'prompt' ? (empty ? 'Start with your Spotify library' : 'Sync from Spotify')
    : state.kind === 'running' ? 'Importing your Spotify library'
    : state.kind === 'done' ? 'Import complete'
    : state.kind === 'cancelled' ? 'Import cancelled' : 'Import could not finish'

  return <section className="table-panel import-panel" id="spotify-import" ref={panel} aria-labelledby="spotify-import-title">
    <h2 id="spotify-import-title" tabIndex={-1} ref={heading}>{title}</h2>
    {state.kind === 'prompt' && <>
      <p>{empty
        ? 'Bring in your playlists, Liked Songs, and your short-, medium-, and long-term top tracks. VibeGenie uses their audio features for recommendations.'
        : 'Look for tracks in your playlists, Liked Songs, and top tracks. Your existing tracks and collection edits stay in place.'}</p>
      {empty && <p>Nothing is posted to your Spotify account.</p>}
      <div className="import-actions">
        <button className="primary" onClick={() => void start()}>{empty ? 'Import my Spotify library' : 'Start sync'}</button>
        {empty ? <button onClick={onAddTrack}>Add a track from the catalog</button>
          : <button onClick={dismiss}>Close</button>}
      </div>
    </>}
    {state.kind === 'running' && <>
      <div className="import-progress">
        <div className="import-progress-heading">
          <label htmlFor="spotify-import-progress">{stages[state.progress.stage]}</label>
          {state.progress.total !== null && state.progress.total > 0 &&
            <span aria-hidden="true">{count.format(state.progress.done)} / {count.format(state.progress.total)}</span>}
        </div>
        <progress id="spotify-import-progress"
          max={state.progress.total && state.progress.total > 0 ? state.progress.total : undefined}
          value={state.progress.total && state.progress.total > 0 ? state.progress.done : undefined} />
        <p role="status" aria-atomic="true"><span className="sr-only">{stages[state.progress.stage]}. </span>{state.progress.message}</p>
      </div>
      <div className="import-actions">
        <button onClick={cancel} disabled={state.progress.stage === 'saving'}>Cancel</button>
        {state.progress.stage === 'saving' && <p>Saving has started.</p>}
      </div>
    </>}
    {state.kind === 'done' && <>
      <p role="status">
        Added {count.format(state.summary.added)} {state.summary.added === 1 ? 'track' : 'tracks'}.{' '}
        {count.format(state.summary.already_saved)} {state.summary.already_saved === 1 ? 'was' : 'were'} already in your library.{' '}
        {count.format(state.summary.skipped_no_features)} {state.summary.skipped_no_features === 1
          ? 'had no audio features and was skipped.' : 'had no audio features and were skipped.'}{' '}
        Took {duration.format(state.summary.seconds.total)} {state.summary.seconds.total === 1 ? 'second' : 'seconds'}.
      </p>
      <div className="import-actions">
        <button className="primary" onClick={onOpenRecommendations}>Get recommendations</button>
        <button onClick={dismiss}>Close</button>
      </div>
    </>}
    {(state.kind === 'failed' || state.kind === 'cancelled') && <>
      <p className={state.kind === 'failed' ? 'error-message' : undefined} role={state.kind === 'failed' ? 'alert' : 'status'}>
        {state.kind === 'failed' && `${state.message} `}
        {state.kind === 'cancelled' || state.confirmed
          ? 'No tracks were saved.' : 'Check your library for updates before trying again.'}
      </p>
      <div className="import-actions">
        <button className="primary" onClick={() => void start()}>Try again</button>
        {empty ? <button onClick={onAddTrack}>Add a track from the catalog</button>
          : <button onClick={dismiss}>Close</button>}
      </div>
    </>}
  </section>
}
