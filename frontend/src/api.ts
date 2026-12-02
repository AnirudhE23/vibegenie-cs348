import type { CatalogTrack, CollectionOption, ReportFilters, ReportResult, SavedTrack } from './types'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, options)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const fallback = [502, 503, 504].includes(response.status)
      ? 'The library service is unavailable. Check that the backend is running, then retry.'
      : 'Request failed. Please try again.'
    const detail = body?.detail ?? fallback
    const message = typeof detail === 'string'
      ? detail
      : 'Please check the values you entered.'
    throw Object.assign(new Error(message), { detail, status: response.status })
  }
  return response.status === 204 ? undefined as T : response.json()
}

const json = (method: string, body: unknown): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

export const getLibrary = () => request<SavedTrack[]>('/library')
export const getCollections = () => request<CollectionOption[]>('/collections')
export const searchCatalog = (q: string, signal?: AbortSignal) =>
  request<CatalogTrack[]>(`/catalog/search?${new URLSearchParams({ q })}`, { signal })
export const addTrack = (spotify_track_id: string, collection: string) =>
  request<SavedTrack>('/library', json('POST', { spotify_track_id, collection }))
export const updateCollection = (id: number, collection: string) =>
  request<SavedTrack>(`/library/${id}`, json('PATCH', { collection }))
export const deleteTrack = (id: number) => request<void>(`/library/${id}`, { method: 'DELETE' })
export const getReport = (filters: ReportFilters) => {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries({
    collection: filters.collection, min_energy: filters.minEnergy,
    max_energy: filters.maxEnergy, min_danceability: filters.minDanceability,
    max_danceability: filters.maxDanceability,
  })) {
    if (value !== '') params.set(key, value)
  }
  return request<ReportResult>(`/report?${params}`)
}
