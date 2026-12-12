import modelArtwork from '../assets/model-neural-net.avif'

type Props = {
  busy: boolean
  error: string
  onDemo: () => void
}

export function LandingScreen({ busy, error, onDemo }: Props) {
  return (
    <main className="workspace landing">
      <section className="landing-hero" aria-labelledby="landing-title">
        <div className="landing-intro">
          <h1 id="landing-title" tabIndex={-1}>Find your next obsession</h1>
          <p>Turn the songs you love into new discoveries. VibeGenie uses your Spotify library and the mood you choose to recommend what to play next.</p>
          {error && <p className="error-message" role="alert">{error}</p>}
          <div className="landing-actions">
            <a
              className="spotify-connect"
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
        </div>
        <img className="landing-artwork" src={modelArtwork} alt="" width={1200} height={800} />
      </section>
      <div className="landing-features">
        <section aria-labelledby="landing-ai">
          <h2 id="landing-ai">AI-powered recommendations</h2>
          <p>A trained model uses patterns in audio features like energy, danceability, and tempo to find tracks that fit your taste.</p>
        </section>
        <section aria-labelledby="landing-discovery">
          <h2 id="landing-discovery">Personalized discovery</h2>
          <p>Start with your listening habits, then choose a mood or energy level. Save the tracks you discover to a Spotify playlist.</p>
        </section>
      </div>
      <section className="landing-workflow" aria-labelledby="landing-how">
        <h2 id="landing-how">How it works</h2>
        <ol>
          <li><h3>Connect</h3><p>Sign in with Spotify and import your playlists, Liked Songs, and top tracks.</p></li>
          <li><h3>Analyze</h3><p>See what your music says about your listening patterns and the moods you return to.</p></li>
          <li><h3>Discover</h3><p>Set your preferences and generate a list of songs to explore.</p></li>
        </ol>
      </section>
    </main>
  )
}
