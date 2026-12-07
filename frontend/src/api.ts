import type {
  CatalogTrack, CollectionOption, ImportEvent, ImportProgress, ImportSummary, PlaylistResult, RecommendationOptions, RecommendationProfile,
  RecommendationResult, ReportFilters, ReportResult, SavedTrack,
} from './types'

export type SessionUser = {
  user_id: string
  display_name: string
  mode: 'demo' | 'spotify'
}

export const sessionExpiredEvent = 'vibegenie:session-expired'

async function checkedResponse(path: string, options?: RequestInit) {
  const response = await fetch(`/api${path}`, options)
  if (!response.ok) {
    if (response.status === 401 && path !== '/me') {
      window.dispatchEvent(new Event(sessionExpiredEvent))
    }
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
  return response
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await checkedResponse(path, options)
  return response.status === 204 ? undefined as T : response.json()
}

const json = (method: string, body: unknown): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

export const getMe = (signal?: AbortSignal) => request<SessionUser>('/me', { signal, cache: 'no-store' })
export const startDemo = () => request<SessionUser>('/auth/demo', { method: 'POST' })
export const logOut = () => request<void>('/auth/logout', { method: 'POST' })

export const getProfile = (signal: AbortSignal) =>
  request<RecommendationProfile>('/recommendations/profile', { signal })
export const getRecommendations = (options: RecommendationOptions) =>
  request<RecommendationResult>('/recommendations', json('POST', options))
export const createPlaylist = (name: string, is_public: boolean, track_ids: string[]) =>
  request<PlaylistResult>('/recommendations/playlist', json('POST', { name, is_public, track_ids }))

export const getLibrary = () => request<SavedTrack[]>('/library')
export const getCollections = () => request<CollectionOption[]>('/collections')

export class ImportRejected extends Error {}

export async function importLibrary(onEvent: (event: ImportProgress) => void, signal: AbortSignal): Promise<ImportSummary> {
  const response = await checkedResponse('/import', {
    method: 'POST', signal, headers: { Accept: 'application/x-ndjson' },
  })
  const reader = response.body?.getReader()
  if (!reader) throw new Error('The import response could not be read.')

  const decoder = new TextDecoder()
  let buffer = ''
  try {
    while (true) {
      const { value, done } = await reader.read()
      buffer += done ? decoder.decode() + '\n' : decoder.decode(value, { stream: true })
      let newline = buffer.indexOf('\n')
      while (newline !== -1) {
        const line = buffer.slice(0, newline).trim()
        buffer = buffer.slice(newline + 1)
        if (line) {
          const event = JSON.parse(line) as ImportEvent
          if (event.stage === 'error') throw new ImportRejected(event.message)
          if (event.stage === 'done') return event.summary
          onEvent(event)
        }
        newline = buffer.indexOf('\n')
      }
      if (done) throw new Error('The import ended without a result.')
    }
  } finally {
    await reader.cancel().catch(() => undefined)
    reader.releaseLock()
  }
}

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
