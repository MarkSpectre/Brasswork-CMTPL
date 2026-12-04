import { useEffect, useState } from 'react'

/**
 * Phase 0 landing page. The list/detail review UI is Phase 6.
 * It talks to the same Flask API the production build will use.
 */
export default function App() {
  const [health, setHealth] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetch('/api/health')
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        return response.json()
      })
      .then(setHealth)
      .catch((err) => setError(err.message))
  }, [])

  return (
    <main className="page">
      <header className="hero">
        <p className="eyebrow">Brasswork Makerspace</p>
        <h1>Application review</h1>
        <p className="lede">
          AI drafts. A person decides. This is the Phase 0 scaffold; the review
          list, rule checks, and decision form arrive in later phases.
        </p>
      </header>

      <section className="card">
        <h2>API status</h2>
        {error && <p className="bad">Could not reach the API: {error}</p>}
        {!error && !health && <p>Checking…</p>}
        {health && (
          <p className="ok">
            Connected to Flask {health.version} — status {health.status}
          </p>
        )}
      </section>
    </main>
  )
}
