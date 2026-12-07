import { useEffect, useState } from 'react'
import { getCollections, getReport } from '../api'
import { TrackTable } from '../components/TrackTable'
import type { CollectionOption, ReportFilters, ReportResult } from '../types'
import { emptyFilters } from '../types'

type Props = { filters: ReportFilters; onApply: (filters: ReportFilters) => void }
const decimal = (value: number | null) => value === null ? '—' : value.toFixed(2)

export function ReportScreen({ filters, onApply }: Props) {
  const [draft, setDraft] = useState(filters)
  const [collections, setCollections] = useState<CollectionOption[]>([])
  const [result, setResult] = useState<ReportResult | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)
  const [displayedFilters, setDisplayedFilters] = useState(filters)
  const dirty = (Object.keys(draft) as (keyof ReportFilters)[]).some(key => draft[key] !== filters[key])

  useEffect(() => {
    let active = true
    Promise.all([getCollections(), getReport(filters)]).then(([options, report]) => {
      if (active) {
        setCollections(options)
        setResult(report)
        setDisplayedFilters(filters)
        setError('')
      }
    }).catch(error => {
      if (active) {
        setError((error as Error).message)
        setResult(null)
      }
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [filters, refresh])

  function run(next: ReportFilters) {
    for (const [min, max, label] of [
      [next.minEnergy, next.maxEnergy, 'Energy'],
      [next.minDanceability, next.maxDanceability, 'Danceability'],
    ]) {
      if (min !== '' && max !== '' && Number(min) > Number(max)) {
        setError(label + ': minimum must be less than or equal to maximum.')
        return
      }
    }
    setLoading(true)
    setError('')
    setResult(null)
    onApply({ ...next })
    setRefresh(value => value + 1)
  }
  function change(key: keyof ReportFilters, value: string) {
    setDraft(previous => ({ ...previous, [key]: value }))
  }

  const summary = result?.summary
  return <>
    <div className="page-heading"><div><h1>Library Report</h1><p>Filter saved tracks and compare their audio features.</p></div></div>
    <section className="filter-panel" aria-labelledby="filter-heading">
      <div className="panel-heading"><h2 id="filter-heading">Filter tracks</h2><span>Energy and danceability range from 0 to 1</span></div>
      <form onSubmit={event => { event.preventDefault(); run(draft) }}>
        <fieldset disabled={loading} className="filters">
          <legend className="sr-only">Report filters</legend>
          <label>Collection<select value={draft.collection} onChange={event => change('collection', event.target.value)}>
            <option value="">All collections</option>
            {draft.collection && !collections.some(option => option.name === draft.collection)
              && <option value={draft.collection}>{draft.collection} (0)</option>}
            {collections.map(option => <option key={option.name} value={option.name}>{option.name} ({option.track_count})</option>)}
          </select></label>
          {([
            ['Energy', 'minEnergy', 'maxEnergy'],
            ['Danceability', 'minDanceability', 'maxDanceability'],
          ] as const).map(([name, min, max]) => <div key={name}>
            <span className="field-label">{name}</span>
            <div className="range">
              <label><span className="sr-only">Minimum {name.toLowerCase()}</span>
                <input type="number" placeholder="Min" min="0" max="1" step="0.05"
                  value={draft[min]} onChange={event => change(min, event.target.value)} /></label>
              <span>to</span>
              <label><span className="sr-only">Maximum {name.toLowerCase()}</span>
                <input type="number" placeholder="Max" min="0" max="1" step="0.05"
                  value={draft[max]} onChange={event => change(max, event.target.value)} /></label>
            </div>
          </div>)}
          <div className="filter-actions"><button className="primary">{loading ? 'Running...' : 'Run report'}</button>
            <button type="button" onClick={() => { setDraft(emptyFilters); run(emptyFilters) }}>Reset</button></div>
        </fieldset>
      </form>
    </section>
    {dirty && <p className="draft-notice" role="status">Changes not applied. Run report to update the results.</p>}
    {error && <p className="error-message" role="alert">{error} <button onClick={() => run(draft)}>Retry</button></p>}
    {loading && <div className="load-state" role="status">Loading report...</div>}
    {!loading && summary && result && <>
      <div className="applied-filters" aria-label="Applied report filters">
        <strong>Showing results for</strong>
        <span>{displayedFilters.collection || 'All collections'}</span>
        <span>Energy: {displayedFilters.minEnergy === '' && displayedFilters.maxEnergy === ''
          ? 'Any' : `${displayedFilters.minEnergy || '0'}–${displayedFilters.maxEnergy || '1'}`}</span>
        <span>Danceability: {displayedFilters.minDanceability === '' && displayedFilters.maxDanceability === ''
          ? 'Any' : `${displayedFilters.minDanceability || '0'}–${displayedFilters.maxDanceability || '1'}`}</span>
      </div>
      <p className="sr-only" role="status">Report complete. {summary.count} matching tracks.</p>
      <div className="summary" aria-label="Report summary">
        {[
          ['Matching tracks', String(summary.count)],
          ['Avg. energy', decimal(summary.avg_energy)],
          ['Avg. danceability', decimal(summary.avg_danceability)],
          ['Avg. valence', decimal(summary.avg_valence)],
          ['Avg. tempo', summary.avg_tempo === null ? '—' : summary.avg_tempo.toFixed(2) + ' BPM'],
        ].map(([label, value]) => <div className="stat" key={label}><span>{label}</span><strong>{value}</strong></div>)}
      </div>
      <section className="table-panel" aria-label="Report results">
        <div className="panel-heading"><h2>Matching tracks <span className="count">{summary.count}</span></h2><span>{filters.collection || 'All collections'}</span></div>
        {result.rows.length > 0 ? <TrackTable tracks={result.rows} />
          : <div className="load-state"><p>No tracks match these filters. Adjust the bounds or reset to see your library.</p></div>}
        <div className="table-footer"><span>{summary.count} matching tracks</span></div>
      </section>
    </>}
  </>
}
