import React from 'react'

type Complaint = { id: number; customer_name: string; customer_no: string; category: string; category_label: string; details: string; status: string; status_label: string; opened_by: string; assigned_to_id: number | null; assigned_to: string | null; opened_at: string; resolution_note: string; resolved_at: string | null }
type CustomerOption = { customer_id: number; customer_name: string; customer_no: string; account_no: string }
type StaffOption = { id: number; name: string }
const CATEGORIES = [{ id: 'ACCOUNT', name: 'Account or balance' }, { id: 'COLLECTION', name: 'Field collection' }, { id: 'STAFF', name: 'Staff service' }, { id: 'SMS', name: 'Receipt or SMS' }, { id: 'OTHER', name: 'Other' }]
const STATUSES = [{ id: 'OPEN', name: 'Open' }, { id: 'IN_PROGRESS', name: 'In progress' }, { id: 'RESOLVED', name: 'Resolved' }]

export function ComplaintsScreen({ csrfToken, isCashier }: { csrfToken: string; isCashier: boolean }) {
  const [items, setItems] = React.useState<Complaint[]>([])
  const [staff, setStaff] = React.useState<StaffOption[]>([])
  const [query, setQuery] = React.useState('')
  const [customers, setCustomers] = React.useState<CustomerOption[]>([])
  const [customerId, setCustomerId] = React.useState('')
  const [statusFilter, setStatusFilter] = React.useState('')
  const [drafts, setDrafts] = React.useState<Record<number, { status: string; assigned_to_id: string; resolution_note: string }>>({})
  const [loading, setLoading] = React.useState(true)
  const [busy, setBusy] = React.useState<number | 'new' | null>(null)
  const [error, setError] = React.useState('')
  const [notice, setNotice] = React.useState('')

  const load = React.useCallback(async (filter: string) => {
    const response = await fetch(`/api/v1/complaints/${filter ? `?status=${filter}` : ''}`, { credentials: 'include' })
    if (!response.ok) throw new Error('Could not load complaints.')
    const data = await response.json() as { results: Complaint[]; staff: StaffOption[] }
    setItems(data.results); setStaff(data.staff)
    setDrafts(Object.fromEntries(data.results.map((item) => [item.id, { status: item.status, assigned_to_id: item.assigned_to_id ? String(item.assigned_to_id) : '', resolution_note: item.resolution_note }])))
  }, [])

  React.useEffect(() => { let active = true; fetch('/api/v1/complaints/', { credentials: 'include' }).then(async (r) => { if (!r.ok) throw new Error('Could not load complaints.'); return r.json() as Promise<{ results: Complaint[]; staff: StaffOption[] }> }).then((data) => { if (!active) return; setItems(data.results); setStaff(data.staff); setDrafts(Object.fromEntries(data.results.map((item) => [item.id, { status: item.status, assigned_to_id: item.assigned_to_id ? String(item.assigned_to_id) : '', resolution_note: item.resolution_note }]))); }).catch((e: unknown) => active && setError(e instanceof Error ? e.message : 'Could not load complaints.')).finally(() => active && setLoading(false)); return () => { active = false } }, [])

  React.useEffect(() => {
    let active = true
    if (query.trim().length < 2) { setCustomers([]); return () => { active = false } }
    const api = isCashier ? '/api/v1/teller/accounts/' : '/api/v1/field/accounts/'
    const timer = window.setTimeout(() => {
      fetch(`${api}?q=${encodeURIComponent(query.trim())}`, { credentials: 'include' })
        .then(async (r) => { if (!r.ok) throw new Error('Could not search your customers.'); return r.json() as Promise<{ results: CustomerOption[] }> })
        .then((data) => { if (!active) return; const unique = new Map(data.results.map((customer) => [customer.customer_id, customer])); setCustomers([...unique.values()]) })
        .catch((e: unknown) => active && setError(e instanceof Error ? e.message : 'Could not search customers.'))
    }, 180)
    return () => { active = false; window.clearTimeout(timer) }
  }, [query, isCashier])

  async function openComplaint(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy('new'); setError(''); setNotice('')
    const formElement = event.currentTarget
    const form = new FormData(formElement)
    const payload = Object.fromEntries(form.entries()); payload.customer_id = customerId
    try {
      const response = await fetch('/api/v1/complaints/', { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken }, body: JSON.stringify(payload) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not save the complaint.')
      setNotice('Complaint logged for follow-up.'); setCustomerId(''); setQuery(''); formElement.reset(); await load(statusFilter)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not save the complaint.') }
    finally { setBusy(null) }
  }

  async function update(item: Complaint) {
    const draft = drafts[item.id]
    if (!draft) return
    setBusy(item.id); setError(''); setNotice('')
    try {
      const response = await fetch(`/api/v1/complaints/${item.id}/`, { method: 'PATCH', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken }, body: JSON.stringify({ status: draft.status, assigned_to_id: draft.assigned_to_id ? Number(draft.assigned_to_id) : null, resolution_note: draft.resolution_note }) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not update the complaint.')
      setNotice('Complaint updated.'); await load(statusFilter)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not update the complaint.') }
    finally { setBusy(null) }
  }

  return <section className="operations-page">
    <a className="back-link" href="/">← Back to workspace</a><p className="eyebrow">CUSTOMER SERVICE</p><h1>Complaints</h1><p className="intro">Log a customer concern and track it through resolution.</p>
    {error && <p className="form-error" role="alert">{error}</p>}{notice && <p className="success-banner" role="status">{notice}</p>}
    <section className="report-panel onboarding-form"><h2>Log a complaint</h2><form onSubmit={openComplaint}>
      <label>Find customer<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search customer name or number" minLength={2} required /></label>
      {customers.length > 0 && <label>Customer account<select value={customerId} onChange={(event) => setCustomerId(event.target.value)} required><option value="">Choose customer</option>{customers.map((customer) => <option key={`${customer.customer_id}-${customer.account_no}`} value={customer.customer_id}>{customer.customer_name} · {customer.customer_no} · {customer.account_no}</option>)}</select></label>}
      <label>Type<select name="category">{CATEGORIES.map((category) => <option value={category.id} key={category.id}>{category.name}</option>)}</select></label>
      <label className="wide-field">What happened?<textarea name="details" rows={3} maxLength={2000} required placeholder="Describe the customer's concern and any action already taken." /></label>
      <button className="button" disabled={busy === 'new' || !customerId}>{busy === 'new' ? 'Saving…' : 'Save complaint'}</button>
    </form></section>
    <section className="approval-list"><div className="panel-heading"><div><span className="label">CUSTOMER CASES</span><h2>Recent complaints</h2></div><select aria-label="Filter by status" value={statusFilter} onChange={(event) => { setStatusFilter(event.target.value); void load(event.target.value) }}><option value="">All statuses</option>{STATUSES.map((status) => <option key={status.id} value={status.id}>{status.name}</option>)}</select></div>
      {loading ? <p className="message">Loading complaints…</p> : items.length === 0 ? <p className="empty-state">No complaints found.</p> : items.map((item) => { const draft = drafts[item.id] ?? { status: item.status, assigned_to_id: '', resolution_note: item.resolution_note }; return <article className="approval-card" key={item.id}>
        <div className="approval-header"><span className={`status-pill ${item.status.toLowerCase()}`}>{item.status_label}</span><span>{new Date(item.opened_at).toLocaleString()}</span></div><h3>{item.customer_name} · {item.category_label}</h3><p className="approval-meta">{item.customer_no} · Logged by {item.opened_by}{item.assigned_to ? ` · Assigned to ${item.assigned_to}` : ''}</p><p className="approval-reason complaint-details">{item.details}</p>
        {item.resolution_note && <p className="success-banner">Resolution: {item.resolution_note}</p>}
        {isCashier && <div className="complaint-update"><label>Status<select value={draft.status} onChange={(event) => setDrafts((all) => ({ ...all, [item.id]: { ...draft, status: event.target.value } }))}>{STATUSES.map((status) => <option key={status.id} value={status.id}>{status.name}</option>)}</select></label><label>Assign to<select value={draft.assigned_to_id} onChange={(event) => setDrafts((all) => ({ ...all, [item.id]: { ...draft, assigned_to_id: event.target.value } }))}><option value="">Unassigned</option>{staff.map((person) => <option value={person.id} key={person.id}>{person.name}</option>)}</select></label><label className="wide-field">Resolution / follow-up note<input value={draft.resolution_note} maxLength={500} onChange={(event) => setDrafts((all) => ({ ...all, [item.id]: { ...draft, resolution_note: event.target.value } }))} /></label><button className="button" disabled={busy === item.id} onClick={() => void update(item)}>{busy === item.id ? 'Saving…' : 'Update case'}</button></div>}
      </article>})}
    </section>
  </section>
}
