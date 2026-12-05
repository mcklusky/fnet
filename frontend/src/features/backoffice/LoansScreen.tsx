import React from 'react'

type Application = { id: number; customer_name: string; customer_no: string; requested_amount: string; term_months: number; purpose: string; status: string; status_label: string; submitted_by_id: number; submitted_by: string; submitted_at: string; approved_amount: string | null; decision_note: string; decided_by: string | null }
type CustomerOption = { customer_id: number; customer_name: string; customer_no: string; account_no: string }
const money = (value: string) => `GH₵${Number(value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}`

export function LoansScreen({ csrfToken, userId, isOfficer, isManager }: { csrfToken: string; userId: number; isOfficer: boolean; isManager: boolean }) {
  const [items, setItems] = React.useState<Application[]>([])
  const [query, setQuery] = React.useState('')
  const [customers, setCustomers] = React.useState<CustomerOption[]>([])
  const [customerId, setCustomerId] = React.useState('')
  const [loading, setLoading] = React.useState(true)
  const [busy, setBusy] = React.useState<number | 'new' | null>(null)
  const [error, setError] = React.useState('')
  const [notice, setNotice] = React.useState('')

  const load = React.useCallback(async () => {
    const response = await fetch('/api/v1/loan-applications/', { credentials: 'include' })
    if (!response.ok) throw new Error('Could not load loan applications.')
    setItems((await response.json() as { results: Application[] }).results)
  }, [])

  React.useEffect(() => { let active = true; fetch('/api/v1/loan-applications/', { credentials: 'include' }).then(async (r) => { if (!r.ok) throw new Error('Could not load loan applications.'); return r.json() as Promise<{ results: Application[] }> }).then((data) => active && setItems(data.results)).catch((e: unknown) => active && setError(e instanceof Error ? e.message : 'Could not load applications.')).finally(() => active && setLoading(false)); return () => { active = false } }, [])

  React.useEffect(() => {
    let active = true
    if (query.trim().length < 2) { setCustomers([]); return () => { active = false } }
    const timer = window.setTimeout(() => {
      fetch(`/api/v1/teller/accounts/?q=${encodeURIComponent(query.trim())}`, { credentials: 'include' })
        .then(async (r) => { if (!r.ok) throw new Error('Could not search customers.'); return r.json() as Promise<{ results: CustomerOption[] }> })
        .then((data) => { if (!active) return; const unique = new Map(data.results.map((customer) => [customer.customer_id, customer])); setCustomers([...unique.values()]) })
        .catch((e: unknown) => active && setError(e instanceof Error ? e.message : 'Could not search customers.'))
    }, 180)
    return () => { active = false; window.clearTimeout(timer) }
  }, [query])

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy('new'); setError(''); setNotice('')
    const formElement = event.currentTarget
    const form = new FormData(formElement)
    const payload = Object.fromEntries(form.entries())
    payload.customer_id = customerId
    try {
      const response = await fetch('/api/v1/loan-applications/', { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken }, body: JSON.stringify(payload) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not submit the loan application.')
      setNotice('Loan application submitted for a separate manager decision. It has not been disbursed.')
      formElement.reset(); setCustomerId(''); setQuery(''); await load()
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not submit the application.') }
    finally { setBusy(null) }
  }

  async function decide(item: Application, decision: 'approve' | 'decline') {
    if (item.submitted_by_id === userId) return
    if (!window.confirm(`${decision === 'approve' ? 'Approve' : 'Decline'} this loan application?`)) return
    const approvedAmount = decision === 'approve' ? window.prompt('Approved amount (GHS)', item.requested_amount) : null
    if (decision === 'approve' && approvedAmount === null) return
    const note = window.prompt('Decision note (optional)') ?? ''
    setBusy(item.id); setError(''); setNotice('')
    try {
      const response = await fetch(`/api/v1/loan-applications/${item.id}/decision/`, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken }, body: JSON.stringify({ decision, approved_amount: approvedAmount, note }) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not record the loan decision.')
      setNotice(`${decision === 'approve' ? 'Approved' : 'Declined'} ${item.customer_name}’s application.`); await load()
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not record the decision.') }
    finally { setBusy(null) }
  }

  return <section className="operations-page">
    <a className="back-link" href="/">← Back to workspace</a><p className="eyebrow">CREDIT WORKFLOW</p><h1>Loan applications</h1>
    <p className="intro">Record a request, then have a different manager make the decision.</p>
    {error && <p className="form-error" role="alert">{error}</p>}{notice && <p className="success-banner" role="status">{notice}</p>}
    {!isOfficer && <section className="report-panel onboarding-form"><h2>New application</h2><form onSubmit={submit}>
      <label>Find customer<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search customer name or number" minLength={2} required /></label>
      {customers.length > 0 && <label>Customer account<select value={customerId} onChange={(event) => setCustomerId(event.target.value)} required><option value="">Choose customer</option>{customers.map((customer) => <option key={`${customer.customer_id}-${customer.account_no}`} value={customer.customer_id}>{customer.customer_name} · {customer.customer_no} · {customer.account_no}</option>)}</select></label>}
      <label>Amount requested (GH₵)<input name="requested_amount" type="number" min="0.01" max="100000" step="0.01" required /></label><label>Requested term (months)<input name="term_months" type="number" min="1" max="60" defaultValue="1" required /></label><label>Purpose<input name="purpose" maxLength={500} required /></label>
      <button className="button" disabled={busy === 'new' || !customerId}>{busy === 'new' ? 'Submitting…' : 'Submit for review'}</button>
    </form></section>}
    <section className="approval-list"><div className="panel-heading"><div><span className="label">APPLICATIONS</span><h2>Recent applications</h2></div></div>
      {loading ? <p className="message">Loading applications…</p> : items.length === 0 ? <p className="empty-state">No loan applications yet.</p> : items.map((item) => <article className="approval-card" key={item.id}>
        <div className="approval-header"><span className={`status-pill ${item.status.toLowerCase()}`}>{item.status_label}</span><span>{new Date(item.submitted_at).toLocaleString()}</span></div><h3>{item.customer_name} · {money(item.requested_amount)}</h3><p className="approval-reason">{item.term_months} month{item.term_months === 1 ? '' : 's'} · by {item.submitted_by}</p><p>{item.purpose}</p>
        {item.approved_amount && <p className="balanced-text">Approved amount: {money(item.approved_amount)}</p>}{item.decision_note && <p className="approval-meta">{item.decision_note}</p>}
        {isManager && item.status === 'PENDING' && item.submitted_by_id !== userId && <div className="approval-actions"><button disabled={busy === item.id} onClick={() => void decide(item, 'decline')}>Decline</button><button className="approve" disabled={busy === item.id} onClick={() => void decide(item, 'approve')}>{busy === item.id ? 'Saving…' : 'Approve'}</button></div>}
        {isManager && item.status === 'PENDING' && item.submitted_by_id === userId && <p className="maker-warning">You submitted this application. Another manager must review it.</p>}
      </article>)}
    </section>
    <p className="form-note">Approved applications are not disbursed here. Loan rates, fees, repayment schedules, and accounting rules still need FNET approval before disbursement or repayments.</p>
  </section>
}
