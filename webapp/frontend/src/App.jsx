import { useEffect, useMemo, useState } from 'react'
import { apiGet, apiPost } from './api.js'

const DECISIONS = [
  { value: 'book_induction', label: 'Book induction' },
  { value: 'request_info', label: 'Request info' },
  { value: 'decline', label: 'Decline' },
]

function Badge({ kind, children }) {
  return <span className={`badge badge-${kind}`}>{children}</span>
}

function RuleSummary({ summary }) {
  if (!summary) return null
  return (
    <span className="rule-summary">
      <Badge kind="pass">pass {summary.pass}</Badge>
      <Badge kind="fail">fail {summary.fail}</Badge>
      <Badge kind="unclear">unclear {summary.unclear}</Badge>
    </span>
  )
}

export default function App() {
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

  const [decision, setDecision] = useState('request_info')
  const [reason, setReason] = useState('')
  const [reviewer, setReviewer] = useState('')
  const [saving, setSaving] = useState(false)
  const [saveMsg, setSaveMsg] = useState(null)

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
      setSaveMsg('Saved.')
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

  return (
    <div className="layout">
      <header className="topbar">
        <div>
          <p className="eyebrow">Brasswork Makerspace</p>
          <h1>Application review</h1>
          <p className="muted">AI drafts are advisory only. A human makes the final decision.</p>
        </div>
        <div className="topbar-right">
          <a className="button secondary" href="/api/export/decisions.csv">Export decisions CSV</a>
          {meta && <span className="muted small">Current: {meta.counts?.current ?? '?'} · Decisions: {meta.decision_count ?? 0}</span>}
        </div>
      </header>

      {error && <div className="banner error">{error}</div>}

      <div className="workspace">
        <aside className="panel list-panel">
          <div className="filters">
            <input placeholder="Search name / id / summary" value={q} onChange={(e) => setQ(e.target.value)} />
            <select value={decisionFilter} onChange={(e) => setDecisionFilter(e.target.value)}>
              <option value="">All decisions</option>
              <option value="none">No decision</option>
              <option value="book_induction">Book induction</option>
              <option value="request_info">Request info</option>
              <option value="decline">Decline</option>
            </select>
            <select value={needsReview} onChange={(e) => setNeedsReview(e.target.value)}>
              <option value="">Needs review: any</option>
              <option value="true">Needs review</option>
              <option value="false">No review flag</option>
            </select>
            <select value={ruleFilter} onChange={(e) => setRuleFilter(e.target.value)}>
              <option value="">Any rule result</option>
              <option value="fail">Has failures</option>
              <option value="unclear">Has unclear</option>
              <option value="pass">Has passes</option>
            </select>
          </div>
          <div className="list">
            {items.map((item) => (
              <button key={item.application_id} className={`list-item ${selectedId === item.application_id ? 'active' : ''}`} onClick={() => setSelectedId(item.application_id)}>
                <div className="list-item-top">
                  <strong>{item.name || item.application_id}</strong>
                  {item.needs_review && <Badge kind="warn">review</Badge>}
                </div>
                <div className="muted small">{item.application_id} · {(item.requested_areas || []).join(', ')}</div>
                <div className="muted small">{item.decision ? `Decision: ${item.decision}` : 'No decision'}</div>
                <RuleSummary summary={item.rule_summary} />
              </button>
            ))}
            {!items.length && <div className="muted" style={{ padding: 16 }}>No applications match.</div>}
          </div>
        </aside>

        <main className="panel detail-panel">
          {!detail && <div className="muted">Select an application.</div>}
          {detail && (
            <>
              <div className="detail-header">
                <div>
                  <h2>{applicant.name || selectedApp.application_id}</h2>
                  <div className="muted">{selectedApp.application_id} · submitted {selectedApp.submitted_at || 'unknown'}</div>
                </div>
                <RuleSummary summary={detail.rule_summary} />
              </div>

              <section className="card">
                <h3>Application</h3>
                <div className="grid2">
                  <div><span className="label">Email</span><div>{applicant.email || '—'}</div></div>
                  <div><span className="label">Phone</span><div>{applicant.phone || '—'}</div></div>
                  <div><span className="label">DOB / stated age</span><div>{applicant.date_of_birth || '—'} / {applicant.stated_age ?? '—'}</div></div>
                  <div><span className="label">Requested areas</span><div>{(selectedApp.requested_areas || []).join(', ') || '—'}</div></div>
                </div>
                <div className="mt"><span className="label">Experience</span><div className="prewrap">{selectedApp.experience || '—'}</div></div>
                <div className="mt"><span className="label">Project idea</span><div className="prewrap">{selectedApp.project_idea || '—'}</div></div>
                <div className="mt"><span className="label">Availability</span><div className="prewrap">{JSON.stringify(selectedApp.availability || {}, null, 2)}</div></div>
                <div className="mt"><span className="label">Inductions</span><div className="prewrap">{JSON.stringify(selectedApp.inductions || [], null, 2)}</div></div>
                <div className="mt"><span className="label">Guardian</span><div className="prewrap">{JSON.stringify(selectedApp.guardian || null, null, 2)}</div></div>
              </section>

              <section className="card">
                <h3>Rule checks (deterministic)</h3>
                <table className="checks">
                  <thead><tr><th>Area</th><th>Check</th><th>Result</th><th>Detail</th></tr></thead>
                  <tbody>
                    {checks.map((c, i) => (
                      <tr key={i}>
                        <td>{c.area_id}</td>
                        <td>{c.check}</td>
                        <td><Badge kind={c.result}>{c.result}</Badge></td>
                        <td>{c.detail}</td>
                      </tr>
                    ))}
                    {!checks.length && <tr><td colSpan="4" className="muted">No rule checks.</td></tr>}
                  </tbody>
                </table>
              </section>

              <section className="card draft-card">
                <div className="draft-banner">AI DRAFT — advisory only. Do not use as a decision.</div>
                <h3>Draft</h3>
                {!draft && <div className="muted">No draft available.</div>}
                {draft && (
                  <>
                    <div className="meta-row">
                      <Badge kind={draft.needs_review ? 'warn' : 'pass'}>{draft.needs_review ? 'needs review' : 'no review flag'}</Badge>
                      <span className="muted small">mode: {draft.draft_mode || '—'} {draft.model ? `· model: ${draft.model}` : ''}</span>
                    </div>
                    <p>{draft.summary}</p>
                    <div className="mt"><span className="label">Suggested tags</span><div>{(draft.suggested_tags || []).join(', ') || '—'}</div></div>
                    <div className="mt"><span className="label">Questions for staff</span>
                      <ul>{(draft.questions_for_staff || []).map((q, i) => <li key={i}>{q}</li>)}</ul>
                      {!(draft.questions_for_staff || []).length && <div>—</div>}
                    </div>
                    <div className="mt"><span className="label">Evidence</span>
                      <ul>{(draft.evidence || []).map((e, i) => <li key={i}><code>{e.field}</code>: “{e.quote}”</li>)}</ul>
                      {!(draft.evidence || []).length && <div>—</div>}
                    </div>
                  </>
                )}
              </section>

              <section className="card">
                <h3>Human decision</h3>
                <form onSubmit={submitDecision} className="decision-form">
                  <label>Decision
                    <select value={decision} onChange={(e) => setDecision(e.target.value)}>
                      {DECISIONS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
                    </select>
                  </label>
                  <label>Reason (required for decline)
                    <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={3} />
                  </label>
                  <label>Reviewer
                    <input value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="your name" />
                  </label>
                  <div className="actions">
                    <button type="submit" className="button" disabled={saving}>{saving ? 'Saving…' : 'Save decision'}</button>
                    {saveMsg && <span className={saveMsg.startsWith('Error') ? 'bad' : 'ok'}>{saveMsg}</span>}
                  </div>
                </form>
              </section>

              <section className="card">
                <h3>Decision history</h3>
                <ul className="history">
                  {(detail.history || []).map((h) => (
                    <li key={h.id}>
                      <strong>{h.decision}</strong> <span className="muted small">{h.created_at}</span>
                      {h.reviewer ? <span className="muted small"> · {h.reviewer}</span> : null}
                      {h.reason ? <div className="prewrap">{h.reason}</div> : null}
                    </li>
                  ))}
                  {!(detail.history || []).length && <li className="muted">No decisions yet.</li>}
                </ul>
              </section>
            </>
          )}
        </main>
      </div>
    </div>
  )
}
