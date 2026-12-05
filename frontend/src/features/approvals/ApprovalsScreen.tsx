import React from 'react'

type Approval = {
  id: number
  kind: string
  kind_label: string
  status: string
  summary: string
  reason: string
  amount: string | null
  business_date: string
  maker_id: number
  maker: string
  checker: string | null
  account_no: string | null
  customer_name: string | null
  decision_note: string
}
type ApprovalLists = { pending: Approval[]; recent: Approval[] }

export function ApprovalsScreen({ csrfToken, currentUserId }: { csrfToken: string; currentUserId: number }) {
  const [items, setItems] = React.useState<ApprovalLists>({ pending: [], recent: [] })
  const [notes, setNotes] = React.useState<Record<number, string>>({})
  const [busyId, setBusyId] = React.useState<number | null>(null)
  const [loading, setLoading] = React.useState(true)
  const [error, setError] = React.useState('')
  const [notice, setNotice] = React.useState('')

  const load = React.useCallback(async () => {
    const response = await fetch('/api/v1/approvals/', { credentials: 'include' })
    if (!response.ok) throw new Error(response.status === 403 ? 'Approval review is only available to managers.' : 'Could not load approval requests.')
    setItems(await response.json() as ApprovalLists)
  }, [])

  React.useEffect(() => {
    let active = true
    fetch('/api/v1/approvals/', { credentials: 'include' })
      .then(async (response) => {
        if (!response.ok) throw new Error(response.status === 403 ? 'Approval review is only available to managers.' : 'Could not load approval requests.')
        return response.json() as Promise<ApprovalLists>
      })
      .then((data) => active && setItems(data))
      .catch((cause: unknown) => active && setError(cause instanceof Error ? cause.message : 'Could not load approval requests.'))
      .finally(() => active && setLoading(false))
    return () => { active = false }
  }, [])

  async function decide(item: Approval, decision: 'approve' | 'reject') {
    if (item.maker_id === currentUserId) return
    const label = decision === 'approve' ? 'Approve' : 'Reject'
    if (!window.confirm(`${label} this ${item.kind_label.toLowerCase()} request?`)) return
    setBusyId(item.id)
    setError('')
    setNotice('')
    try {
      const response = await fetch(`/api/v1/approvals/${item.id}/decision/`, {
        method: 'POST', credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({ decision, note: notes[item.id] ?? '' }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not record this decision.')
      setNotice(`${decision === 'approve' ? 'Approved' : 'Rejected'}: ${item.summary}`)
      await load()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not record this decision.')
    } finally {
      setBusyId(null)
    }
  }

  return <section className="operations-page">
    <a className="back-link" href="/">← Back to workspace</a><p className="eyebrow">MAKER-CHECKER</p><h1>Approval requests</h1>
    <p className="intro">Review cash differences, large withdrawals, and transaction reversals.</p>
    {error && <p className="form-error" role="alert">{error}</p>}{notice && <p className="success-banner" role="status">{notice}</p>}
    {loading ? <p className="message">Loading approvals…</p> : <>
      <section className="approval-list"><div className="panel-heading"><div><span className="label">NEEDS YOUR REVIEW</span><h2>Pending · {items.pending.length}</h2></div></div>
        {items.pending.length === 0 && <p className="empty-state">No approval requests are waiting.</p>}
        {items.pending.map((item) => <article className="approval-card" key={item.id}>
          <div className="approval-header"><span className="approval-kind">{item.kind_label}</span><span>{item.business_date}</span></div>
          <h3>{item.summary}</h3><p className="approval-reason">{item.reason}</p>
          <div className="approval-meta"><span>Requested by <strong>{item.maker}</strong></span>{item.customer_name && <span>{item.customer_name}{item.account_no ? ` · ${item.account_no}` : ''}</span>}</div>
          {item.maker_id === currentUserId ? <p className="maker-warning">You made this request. A different manager must review it.</p> : <>
            <label className="approval-note-label" htmlFor={`approval-note-${item.id}`}>Decision note (optional)</label>
            <textarea id={`approval-note-${item.id}`} maxLength={255} value={notes[item.id] ?? ''} onChange={(event) => setNotes((current) => ({ ...current, [item.id]: event.target.value }))} />
            <div className="approval-actions"><button disabled={busyId === item.id} onClick={() => void decide(item, 'reject')}>Reject</button><button className="approve" disabled={busyId === item.id} onClick={() => void decide(item, 'approve')}>{busyId === item.id ? 'Saving…' : 'Approve'}</button></div>
          </>}
        </article>)}
      </section>
      <section className="approval-list recent-approvals"><div className="panel-heading"><div><span className="label">AUDIT TRAIL</span><h2>Recent decisions</h2></div></div>{items.recent.map((item) => <div className="recent-row" key={item.id}><div><strong>{item.summary}</strong><span>{item.kind_label} · {item.business_date} · requested by {item.maker}</span></div><div><span className={`status-pill ${item.status.toLowerCase()}`}>{item.status.toLowerCase()}</span>{item.checker && <small>by {item.checker}</small>}</div></div>)}</section>
    </>}
  </section>
}
