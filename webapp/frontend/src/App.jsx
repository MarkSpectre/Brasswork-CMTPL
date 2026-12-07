import { useEffect, useMemo, useState } from 'react'
import { apiGet, apiPost } from './api.js'

const DECISIONS = [
  { value: 'book_induction', label: 'Book induction' },
  { value: 'request_info', label: 'Request info' },
  { value: 'decline', label: 'Decline' },
]

function getInitialTheme() {
  const saved = localStorage.getItem('bw-theme')
  if (saved === 'light' || saved === 'dark') return saved
  return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function Badge({ kind, children }) {
  return <span className={`badge badge-${kind}`}>{children}</span>
}

function RuleSummary({ summary }) {
  if (!summary) return null
  return (
    <span className="rule-summary">
      <Badge kind="pass">Pass {summary.pass}</Badge>
      <Badge kind="fail">Fail {summary.fail}</Badge>
      <Badge kind="unclear">Unclear {summary.unclear}</Badge>
    </span>
  )
}

function Field({ label, value }) {
  const empty = value === null || value === undefined || value === ''
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <div className={`field-value ${empty ? 'muted' : ''}`}>{empty ? 'Not provided' : value}</div>
    </div>
  )
}

function formatDateTime(value) {
  if (!value) return 'Not provided'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return String(value)
  return d.toLocaleString()
}

function formatTimeWindow(window) {
  if (!window || typeof window !== 'object') return 'Invalid time window'
  const day = window.day || 'Day not set'
  const from = window.from || '--:--'
  const to = window.to || '--:--'
  return `${day} ${from}–${to}`
}

function AvailabilityView({ availability }) {
  if (!availability || typeof availability !== 'object') {
    return <p className="muted">No availability information provided.</p>
  }
  const tz = availability.timezone
  const windows = Array.isArray(availability.windows) ? availability.windows : []
  const notes = typeof availability.notes === 'string' ? availability.notes.trim() : ''

  return (
    <div className="stack-sm">
      <div className="info-row">
        <span className="field-label">Timezone</span>
        <span className={tz ? 'pill pill-neutral' : 'muted'}>{tz || 'Not provided'}</span>
      </div>
      <div>
        <div className="field-label mb-6">Available windows</div>
        {windows.length ? (
          <div className="pill-wrap">
            {windows.map((w, i) => (
              <span className="pill pill-accent" key={i}>{formatTimeWindow(w)}</span>
            ))}
          </div>
        ) : (
          <p className="muted">No availability windows provided.</p>
        )}
      </div>
      <div>
        <div className="field-label">Notes</div>
        <p className={notes ? 'field-value' : 'muted'}>{notes || 'No notes'}</p>
      </div>
    </div>
  )
}

function InductionsView({ inductions }) {
  const items = Array.isArray(inductions) ? inductions : []
  if (!items.length) return <p className="muted">No induction records provided.</p>
  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead>
          <tr>
            <th>Induction</th>
            <th>Completed on</th>
          </tr>
        </thead>
        <tbody>
          {items.map((ind, i) => (
            <tr key={i}>
              <td>{ind?.induction || 'Not specified'}</td>
              <td>{ind?.completed_on || 'Not provided'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function GuardianView({ guardian }) {
  if (!guardian || typeof guardian !== 'object') {
    return <p className="muted">No guardian details provided.</p>
  }
  const hasAny = guardian.name || guardian.relationship || guardian.email || guardian.phone
  if (!hasAny) return <p className="muted">No guardian details provided.</p>
  return (
    <div className="grid2">
      <Field label="Name" value={guardian.name} />
      <Field label="Relationship" value={guardian.relationship} />
      <Field label="Email" value={guardian.email} />
      <Field label="Phone" value={guardian.phone} />
    </div>
  )
}

function EvidenceList({ evidence }) {
  const items = Array.isArray(evidence) ? evidence : []
  if (!items.length) return <p className="muted">No evidence quotes provided.</p>
  const labelFor = (field) => field === 'project_idea' ? 'Project idea' : field === 'experience' ? 'Experience' : (field || 'Source')
  return (
    <div className="evidence-list">
      {items.map((e, i) => (
        <div className="evidence-item" key={i}>
          <div className="evidence-source">{labelFor(e?.field)}</div>
          <div className="evidence-quote">“{e?.quote || ''}”</div>
        </div>
      ))}
    </div>
  )
}

export default function App() {
  const [theme, setTheme] = useState(getInitialTheme)
  const [meta, setMeta] = useState(null)
  const [items, setItems] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [q, setQ] = useState('')
  const [decisionFilter, setDecisionFilter] = useState('')
  const [needsReview, setNeedsReview] = useState('')
  const [ruleFilter, setRuleFilter] = useState('')
  const [showFilters, setShowFilters] = useState(true)

  const [decision, setDecision] = useState('request_info')
  const [reason, setReason] = useState('')
  const [reviewer, setReviewer] = useState('')
  const [saving, setSaving] = useState(false)
  const [saveMsg, setSaveMsg] = useState(null)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('bw-theme', theme)
  }, [theme])

  async function loadList() {
    const params = new URLSearchParams()
    if (q) params.set('q', q)
    if (decisionFilter) params.set('decision', decisionFilter)
    if (needsReview) params.set('needs_review', needsReview)
    if (ruleFilter) params.set('rule', ruleFilter)
    const data = await apiGet(`/api/applications?${params.toString()}`)
    setItems(data.items || [])
    if (!selectedId && data.items?.length) setSelectedId(data.items[0].application_id)
  }

  async function loadMeta() {
    setMeta(await apiGet('/api/meta'))
  }

  async function loadDetail(id) {
    if (!id) return
    setLoading(true)
    setError(null)
    try {
      const data = await apiGet(`/api/applications/${encodeURIComponent(id)}`)
      setDetail(data)
      setSaveMsg(null)
      if (data.decision?.decision) setDecision(data.decision.decision)
      if (data.decision?.reason) setReason(data.decision.reason)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadMeta().catch((e) => setError(e.message)) }, [])
  useEffect(() => { loadList().catch((e) => setError(e.message)) }, [q, decisionFilter, needsReview, ruleFilter])
  useEffect(() => { if (selectedId) loadDetail(selectedId).catch((e) => setError(e.message)) }, [selectedId])

  async function submitDecision(e) {
    e.preventDefault()
    if (!selectedId) return
    setSaving(true)
    setSaveMsg(null)
    try {
      await apiPost(`/api/applications/${encodeURIComponent(selectedId)}/decision`, { decision, reason, reviewer })
      setSaveMsg('Decision saved.')
      await Promise.all([loadDetail(selectedId), loadList(), loadMeta()])
    } catch (e2) {
      setSaveMsg(`Error: ${e2.message}`)
    } finally {
      setSaving(false)
    }
  }

  const selectedApp = detail?.application
  const applicant = selectedApp?.applicant || {}
  const draft = detail?.draft
  const checks = detail?.rule_checks || []
  const requestedAreas = Array.isArray(selectedApp?.requested_areas) ? selectedApp.requested_areas : []
  const activeFilterCount = [q, decisionFilter, needsReview, ruleFilter].filter(Boolean).length

  function clearFilters() {
    setQ('')
    setDecisionFilter('')
    setNeedsReview('')
    setRuleFilter('')
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <p className="eyebrow">Brasswork Makerspace</p>
          <h1>Application Review</h1>
          <p className="subhead">AI drafts are advisory only. A person makes the final decision.</p>
        </div>
        <div className="topbar-actions">
          <button className="btn btn-secondary" type="button" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label="Toggle theme">
            <span className="theme-dot" aria-hidden="true"></span>
            {theme === 'dark' ? 'Light mode' : 'Dark mode'}
          </button>
          <a className="btn btn-secondary" href="/api/export/decisions.csv">Export decisions</a>
          {meta && (
            <div className="meta-stats">
              <span className="stat-pill">Current: {meta.counts?.current ?? '—'}</span>
              <span className="stat-pill">Decisions: {meta.decision_count ?? 0}</span>
            </div>
          )}
        </div>
      </header>

      {error && <div className="banner banner-error" role="alert">{error}</div>}

      <section className="panel filter-bar">
        <div className="filter-bar-header">
          <div className="filter-bar-title">
            <h2>Filters</h2>
            <span className="muted small">{items.length} applications shown</span>
            {activeFilterCount > 0 && <span className="pill pill-accent">{activeFilterCount} active</span>}
          </div>
          <div className="filter-bar-actions">
            {activeFilterCount > 0 && <button type="button" className="btn btn-secondary btn-sm" onClick={clearFilters}>Clear filters</button>}
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowFilters((v) => !v)}>
              {showFilters ? 'Hide filters' : 'Show filters'}
            </button>
          </div>
        </div>
        {showFilters && (
          <div className="filters filters-horizontal">
            <label className="input-label">Search
              <input className="input" placeholder="Name, ID, summary..." value={q} onChange={(e) => setQ(e.target.value)} />
            </label>
            <label className="input-label">Decision
              <select className="input" value={decisionFilter} onChange={(e) => setDecisionFilter(e.target.value)}>
                <option value="">All decisions</option>
                <option value="none">No decision yet</option>
                <option value="book_induction">Book induction</option>
                <option value="request_info">Request info</option>
                <option value="decline">Decline</option>
              </select>
            </label>
            <label className="input-label">Review flag
              <select className="input" value={needsReview} onChange={(e) => setNeedsReview(e.target.value)}>
                <option value="">Any</option>
                <option value="true">Needs review</option>
                <option value="false">No review flag</option>
              </select>
            </label>
            <label className="input-label">Rule result
              <select className="input" value={ruleFilter} onChange={(e) => setRuleFilter(e.target.value)}>
                <option value="">Any result</option>
                <option value="fail">Has failures</option>
                <option value="unclear">Has unclear</option>
                <option value="pass">Has passes</option>
              </select>
            </label>
          </div>
        )}
      </section>

      <div className="workspace">
        <aside className="panel list-panel">
          <div className="panel-header list-panel-header">
            <div>
              <h2>Applications</h2>
              <p className="muted small">Select an application to review</p>
            </div>
          </div>

          <div className="list">
            {items.map((item) => (
              <button
                key={item.application_id}
                className={`list-item ${selectedId === item.application_id ? 'active' : ''}`}
                onClick={() => setSelectedId(item.application_id)}
              >
                <div className="list-item-top">
                  <strong className="list-name">{item.name || item.application_id}</strong>
                  {item.needs_review && <Badge kind="warn">Review</Badge>}
                </div>
                <div className="muted small">{item.application_id} · {(item.requested_areas || []).join(', ') || 'No area'}</div>
                <div className="list-item-meta">
                  <span className={`status-text ${item.decision ? 'has-decision' : ''}`}>{item.decision ? `Decision: ${DECISIONS.find(d=>d.value===item.decision)?.label || item.decision}` : 'No decision yet'}</span>
                </div>
                <RuleSummary summary={item.rule_summary} />
              </button>
            ))}
            {!items.length && <div className="empty-state">No applications match these filters.</div>}
          </div>
        </aside>

        <main className="panel detail-panel">
          {loading && <div className="loading-state"><div className="spinner"></div><span>Loading application...</span></div>}
          {!loading && !detail && <div className="empty-state large">Select an application to review.</div>}

          {!loading && detail && (
            <div className="detail-content fade-in" key={selectedId}>
              <div className="detail-header">
                <div>
                  <p className="eyebrow">Applicant</p>
                  <h2>{applicant.name || selectedApp?.application_id}</h2>
                  <div className="muted">{selectedApp?.application_id} · Submitted {formatDateTime(selectedApp?.submitted_at)}</div>
                </div>
                <RuleSummary summary={detail.rule_summary} />
              </div>

              <section className="card">
                <div className="card-header">
                  <h3>Application details</h3>
                  <p className="muted small">Information provided by the applicant</p>
                </div>
                <div className="grid2">
                  <Field label="Email" value={applicant.email} />
                  <Field label="Phone" value={applicant.phone} />
                  <Field label="Date of birth" value={applicant.date_of_birth} />
                  <Field label="Stated age" value={applicant.stated_age ?? null} />
                  <Field label="Requested areas" value={requestedAreas.length ? requestedAreas.join(', ') : null} />
                  <Field label="Submitted at" value={selectedApp?.submitted_at} />
                </div>
                <div className="divider"></div>
                <div className="stack-sm">
                  <div>
                    <div className="field-label">Experience</div>
                    <p className="text-block">{selectedApp?.experience || 'No experience description provided.'}</p>
                  </div>
                  <div>
                    <div className="field-label">Project idea</div>
                    <p className="text-block">{selectedApp?.project_idea || 'No project idea provided.'}</p>
                  </div>
                </div>
              </section>

              <section className="card">
                <div className="card-header">
                  <h3>Availability & preparation</h3>
                  <p className="muted small">Shown in a readable format (not raw data)</p>
                </div>
                <div className="subsection">
                  <h4>Availability</h4>
                  <AvailabilityView availability={selectedApp?.availability} />
                </div>
                <div className="subsection">
                  <h4>Inductions</h4>
                  <InductionsView inductions={selectedApp?.inductions} />
                </div>
                <div className="subsection">
                  <h4>Guardian</h4>
                  <GuardianView guardian={selectedApp?.guardian} />
                </div>
              </section>

              <section className="card">
                <div className="card-header">
                  <h3>Rule checks</h3>
                  <p className="muted small">Deterministic checks from the pipeline (not AI)</p>
                </div>
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Area</th>
                        <th>Check</th>
                        <th>Result</th>
                        <th>Details</th>
                      </tr>
                    </thead>
                    <tbody>
                      {checks.map((c, i) => (
                        <tr key={i}>
                          <td><span className="area-name">{c.area_id || '—'}</span></td>
                          <td>{c.check ? c.check.replace('_', ' ') : '—'}</td>
                          <td><Badge kind={c.result || 'unclear'}>{(c.result || 'unclear').toUpperCase()}</Badge></td>
                          <td className="detail-cell">{c.detail || 'No details'}</td>
                        </tr>
                      ))}
                      {!checks.length && (
                        <tr><td colSpan="4" className="muted">No rule checks available for this application.</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="card draft-card">
                <div className="draft-banner">
                  <strong>AI draft — advisory only.</strong>
                  <span> Review it carefully. Do not use it as the final decision.</span>
                </div>
                <div className="card-header">
                  <h3>Draft summary</h3>
                  <p className="muted small">
                    {draft ? `Mode: ${draft.draft_mode || 'unknown'}${draft.model ? ` · Model: ${draft.model}` : ''}` : 'No draft available'}
                  </p>
                </div>

                {!draft && <p className="muted">No draft was generated for this application.</p>}
                {draft && (
                  <div className="stack-sm">
                    <div className="draft-status-row">
                      <Badge kind={draft.needs_review ? 'warn' : 'pass'}>{draft.needs_review ? 'Needs human review' : 'No review flag'}</Badge>
                      {Array.isArray(draft.suggested_tags) && draft.suggested_tags.length > 0 && (
                        <div className="pill-wrap inline-pills">
                          {draft.suggested_tags.map((tag) => <span key={tag} className="pill pill-tag">{tag}</span>)}
                        </div>
                      )}
                    </div>

                    <div>
                      <div className="field-label">Summary</div>
                      <p className="text-block">{draft.summary || 'No summary provided.'}</p>
                    </div>

                    <div className="grid2">
                      <div>
                        <div className="field-label mb-6">Suggested tags</div>
                        {Array.isArray(draft.suggested_tags) && draft.suggested_tags.length ? (
                          <div className="pill-wrap">{draft.suggested_tags.map((tag) => <span key={tag} className="pill pill-tag">{tag}</span>)}</div>
                        ) : <p className="muted">No tags suggested.</p>}
                      </div>
                      <div>
                        <div className="field-label mb-6">Questions for staff</div>
                        {Array.isArray(draft.questions_for_staff) && draft.questions_for_staff.length ? (
                          <ul className="clean-list">
                            {draft.questions_for_staff.map((q, i) => <li key={i}>{q}</li>)}
                          </ul>
                        ) : <p className="muted">No follow-up questions.</p>}
                      </div>
                    </div>

                    <div>
                      <div className="field-label mb-6">Evidence (from applicant text)</div>
                      <EvidenceList evidence={draft.evidence} />
                    </div>
                  </div>
                )}
              </section>

              <section className="card">
                <div className="card-header">
                  <h3>Human decision</h3>
                  <p className="muted small">This is the final decision record.</p>
                </div>
                <form onSubmit={submitDecision} className="decision-form">
                  <div className="grid2">
                    <label className="input-label">Decision
                      <select className="input" value={decision} onChange={(e) => setDecision(e.target.value)}>
                        {DECISIONS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
                      </select>
                    </label>
                    <label className="input-label">Reviewer name
                      <input className="input" value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="Your name" />
                    </label>
                  </div>
                  <label className="input-label">Reason {decision === 'decline' ? <span className="required">(required for decline)</span> : <span className="muted">(optional)</span>}
                    <textarea className="input textarea" value={reason} onChange={(e) => setReason(e.target.value)} rows={4} placeholder="Add a clear reason or note for the applicant/staff record..." />
                  </label>
                  <div className="actions">
                    <button type="submit" className="btn btn-primary" disabled={saving}>{saving ? 'Saving decision...' : 'Save decision'}</button>
                    {saveMsg && <span className={`save-msg ${saveMsg.startsWith('Error') ? 'bad' : 'ok'}`}>{saveMsg}</span>}
                  </div>
                </form>
              </section>

              <section className="card">
                <div className="card-header">
                  <h3>Decision history</h3>
                  <p className="muted small">Most recent first</p>
                </div>
                <div className="history-list">
                  {(detail.history || []).map((h) => (
                    <div className="history-item" key={h.id}>
                      <div className="history-top">
                        <div>
                          <span className="history-decision">{DECISIONS.find(d=>d.value===h.decision)?.label || h.decision}</span>
                          {h.reviewer && <span className="muted small"> · {h.reviewer}</span>}
                        </div>
                        <span className="muted small">{formatDateTime(h.created_at)}</span>
                      </div>
                      <p className={`history-reason ${h.reason ? '' : 'muted'}`}>{h.reason || 'No reason provided.'}</p>
                    </div>
                  ))}
                  {!(detail.history || []).length && <p className="muted">No decisions saved yet.</p>}
                </div>
              </section>
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
