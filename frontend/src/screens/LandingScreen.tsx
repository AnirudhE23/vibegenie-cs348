type Props = {
  busy: boolean
  error: string
  onDemo: () => void
}

export function LandingScreen({ busy, error, onDemo }: Props) {
  return (
    <main className="landing">
      <section className="landing-panel" aria-labelledby="landing-title">
        <h1 id="landing-title" tabIndex={-1}>Open your music library</h1>
        <p>Connect Spotify to open your saved VibeGenie library, or explore the shared demo library.</p>
        {error && <p className="error-message" role="alert">{error}</p>}
        <div className="landing-actions">
          <a
            className="primary"
            href="/api/auth/login"
            aria-disabled={busy || undefined}
            onClick={event => { if (busy) event.preventDefault() }}
          >
            Connect with Spotify
          </a>
          <button type="button" disabled={busy} onClick={onDemo}>
            {busy ? 'Opening demo…' : 'Try the demo library'}
          </button>
        </div>
      </section>
    </main>
  )
}
