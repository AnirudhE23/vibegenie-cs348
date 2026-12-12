import { useEffect, useRef, useState } from 'react'
import { getMe, logOut, sessionExpiredEvent, startDemo } from './api'
import type { SessionUser } from './api'
import { LandingScreen } from './screens/LandingScreen'
import { LibraryScreen } from './screens/LibraryScreen'
import { RecommendationsScreen } from './screens/RecommendationsScreen'
import { ReportScreen } from './screens/ReportScreen'
import { emptyFilters } from './types'
import type { RecommendationResult, ReportFilters } from './types'
import './App.css'

const authErrors = new Map([
  ['denied', 'Spotify access was declined. You can connect again or try the demo library.'],
  ['invalid_state', 'This Spotify sign-in attempt expired or could not be verified. Please connect again.'],
  ['spotify_failed', 'Spotify sign-in failed. Please connect again or try the demo library.'],
  ['unavailable', 'Spotify sign-in is temporarily unavailable. You can still try the demo library.'],
  ['library_unavailable', 'VibeGenie could not open your library. Please connect again in a moment.'],
])

function App() {
  const [user, setUser] = useState<SessionUser | null>(null)
  const [sessionStatus, setSessionStatus] = useState<'checking' | 'ready' | 'failed'>('checking')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(() => {
    const code = new URLSearchParams(window.location.search).get('auth_error')
    return code ? authErrors.get(code) ?? '' : ''
  })
  const [revision, setRevision] = useState(0)
  const focusAfterSessionChange = useRef(false)

  useEffect(() => {
    const controller = new AbortController()
    getMe(controller.signal).then(profile => {
      if (controller.signal.aborted) return
      setUser(profile)
      setSessionStatus('ready')
    }).catch((failure: Error & { status?: number }) => {
      if (controller.signal.aborted) return
      setSessionStatus(failure.status === 401 ? 'ready' : 'failed')
    })

    function expireSession() {
      focusAfterSessionChange.current = true
      setUser(null)
      setError('Your session ended. Sign in again to continue.')
    }
    window.addEventListener(sessionExpiredEvent, expireSession)
    return () => {
      controller.abort()
      window.removeEventListener(sessionExpiredEvent, expireSession)
    }
  }, [revision])

  useEffect(() => {
    if (sessionStatus === 'ready' && focusAfterSessionChange.current) {
      focusAfterSessionChange.current = false
      document.getElementById(user ? 'library-content' : 'landing-title')?.focus()
    }
  }, [user, sessionStatus])

  function clearAuthError() {
    setError('')
    const url = new URL(window.location.href)
    if (url.searchParams.has('auth_error')) {
      url.searchParams.delete('auth_error')
      window.history.replaceState(null, '', url)
    }
  }

  async function openDemo() {
    clearAuthError()
    setBusy(true)
    try {
      const profile = await startDemo()
      focusAfterSessionChange.current = true
      setUser(profile)
    } catch {
      setError('The demo library could not open. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  async function closeSession() {
    clearAuthError()
    setBusy(true)
    try {
      await logOut()
      focusAfterSessionChange.current = true
      setUser(null)
    } catch {
      setError('VibeGenie could not log you out. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-inner">
          <a className="brand" href="/" aria-label="VibeGenie home">
            <svg width="28" height="28" viewBox="0 0 28 28" fill="none" aria-hidden="true">
              <path d="M5 11v6m6-12v18m6-15v12m6-9v6" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
            </svg>
            VibeGenie
          </a>
          {user && (
            <div className="session-controls">
              <span className="session-name">{user.display_name}</span>
              <button type="button" disabled={busy} onClick={closeSession}>
                {busy ? 'Logging out…' : 'Log out'}
              </button>
            </div>
          )}
        </div>
      </header>
      {sessionStatus === 'checking' ? (
        <main className="workspace session-status"><p role="status">Checking your session…</p></main>
      ) : sessionStatus === 'failed' ? (
        <main className="workspace session-status">
          <p className="error-message" role="alert">VibeGenie could not check your session. Please retry.</p>
          <button type="button" onClick={() => { setSessionStatus('checking'); setRevision(value => value + 1) }}>
            Retry
          </button>
        </main>
      ) : user ? (
        <LibraryWorkspace key={user.user_id} error={error} mode={user.mode} />
      ) : (
        <LandingScreen busy={busy} error={error} onDemo={openDemo} />
      )}
    </div>
  )
}

function LibraryWorkspace({ error, mode }: { error: string; mode: SessionUser['mode'] }) {
  const [reportFilters, setReportFilters] = useState<ReportFilters>(emptyFilters)
  const [activeTab, setActiveTab] = useState<'library' | 'report' | 'recommendations'>('library')
  const [openedRecommendations, setOpenedRecommendations] = useState(false)
  const [recommendations, setRecommendations] = useState<RecommendationResult | null>(null)

  function openRecommendations() {
    setOpenedRecommendations(true)
    setActiveTab('recommendations')
  }

  return (
    <div className="workspace">
      <nav className="tabs" aria-label="Library views">
        <button aria-current={activeTab === 'library' ? 'page' : undefined} onClick={() => setActiveTab('library')}>My Library</button>
        <button aria-current={activeTab === 'report' ? 'page' : undefined} onClick={() => setActiveTab('report')}>Library Report</button>
        <button
          aria-current={activeTab === 'recommendations' ? 'page' : undefined}
          onClick={openRecommendations}
        >Recommendations</button>
      </nav>
      <main id="library-content" tabIndex={-1}>
        {error && <p className="error-message" role="alert">{error}</p>}
        <div hidden={activeTab !== 'library'}>
          <LibraryScreen mode={mode} onOpenRecommendations={() => {
            openRecommendations()
            document.getElementById('library-content')?.focus()
          }} />
        </div>
        {activeTab === 'report' && <ReportScreen filters={reportFilters} onApply={setReportFilters} />}
        {openedRecommendations && (
          <div hidden={activeTab !== 'recommendations'}>
            <RecommendationsScreen
              active={activeTab === 'recommendations'} mode={mode}
              results={recommendations} onResults={setRecommendations}
              onOpenLibrary={() => {
                setActiveTab('library')
                document.getElementById('library-content')?.focus()
              }}
            />
          </div>
        )}
      </main>
      <footer className="app-footer">VibeGenie <span>Music discovery starts with your library.</span></footer>
    </div>
  )
}

export default App
