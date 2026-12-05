import React from 'react'

type Product = { id: number; name: string; kind: string; kind_label: string }
type Registration = { id: number; full_name: string; phone: string; business: string; area: string; line: number; product: string; product_kind: string; daily_amount: string; status: string; status_label: string; officer_id: number; officer: string; submitted_at: string; decision_note: string; decided_by: string | null; customer_no: string | null }

const money = (value: string) => `GH₵${Number(value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}`

export function RegistrationsScreen({ csrfToken, userId, isOfficer, isManager }: { csrfToken: string; userId: number; isOfficer: boolean; isManager: boolean }) {
  const [items, setItems] = React.useState<Registration[]>([])
  const [products, setProducts] = React.useState<Product[]>([])
  const [productId, setProductId] = React.useState('')
  const [loading, setLoading] = React.useState(true)
  const [busy, setBusy] = React.useState<number | 'new' | null>(null)
  const [error, setError] = React.useState('')
  const [notice, setNotice] = React.useState('')

  const load = React.useCallback(async () => {
    const response = await fetch('/api/v1/registrations/', { credentials: 'include' })
    if (!response.ok) throw new Error('Could not load customer registrations.')
    const data = await response.json() as { results: Registration[]; products: Product[] }
    setItems(data.results); setProducts(data.products)
    if (!productId && data.products.length) setProductId(String(data.products[0].id))
  }, [productId])

  React.useEffect(() => {
    let active = true
    fetch('/api/v1/registrations/', { credentials: 'include' })
      .then(async (response) => { if (!response.ok) throw new Error('Could not load customer registrations.'); return response.json() as Promise<{ results: Registration[]; products: Product[] }> })
      .then((data) => { if (!active) return; setItems(data.results); setProducts(data.products); setProductId((current) => current || String(data.products[0]?.id ?? '')) })
      .catch((cause: unknown) => active && setError(cause instanceof Error ? cause.message : 'Could not load registrations.'))
      .finally(() => active && setLoading(false))
    return () => { active = false }
  }, [])

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy('new'); setError(''); setNotice('')
    const formElement = event.currentTarget
    const form = new FormData(formElement)
    const payload = Object.fromEntries(form.entries())
    payload.product_id = productId
    try {
      const response = await fetch('/api/v1/registrations/', { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken }, body: JSON.stringify(payload) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? Object.values(data).flat().join(' ') ?? 'Could not submit the registration.')
      setNotice('Registration submitted. The account will be created only after manager approval.')
      formElement.reset()
      await load()
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not submit the registration.') }
    finally { setBusy(null) }
  }

  async function decide(item: Registration, decision: 'approve' | 'decline') {
    if (item.officer_id === userId) return
    if (!window.confirm(decision === 'approve' ? 'Approve and create this customer account?' : 'Decline this customer registration?')) return
    const note = window.prompt('Decision note (optional)') ?? ''
    setBusy(item.id); setError(''); setNotice('')
    try {
      const response = await fetch(`/api/v1/registrations/${item.id}/decision/`, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken }, body: JSON.stringify({ decision, note }) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not record the decision.')
      setNotice(decision === 'approve' ? `Approved. Account created: ${data.customer_no}.` : 'Registration declined.')
      await load()
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not record the decision.') }
    finally { setBusy(null) }
  }

  const selectedProduct = products.find((product) => String(product.id) === productId)
  return <section className="operations-page">
    <a className="back-link" href="/">← Back to workspace</a><p className="eyebrow">CUSTOMER ONBOARDING</p><h1>Customer registrations</h1>
    <p className="intro">Officer-submitted applications become accounts only after a separate manager approves them.</p>
    {error && <p className="form-error" role="alert">{error}</p>}{notice && <p className="success-banner" role="status">{notice}</p>}
    {isOfficer && <section className="report-panel onboarding-form"><h2>Register a customer</h2><form onSubmit={submit}>
      <label>Full name<input name="full_name" maxLength={120} required /></label><label>Phone<input name="phone" maxLength={20} inputMode="tel" required /></label>
      <label>Ghana Card (optional)<input name="ghana_card" maxLength={20} /></label><label>Business (optional)<input name="business" maxLength={120} /></label>
      <label>Area<input name="area" maxLength={120} /></label><label>Collection line<select name="line" defaultValue="1">{[1,2,3,4,5,6].map((line) => <option key={line} value={line}>Line {line}</option>)}</select></label>
      <label>Product<select value={productId} onChange={(event) => setProductId(event.target.value)} required>{products.map((product) => <option key={product.id} value={product.id}>{product.name} · {product.kind_label}</option>)}</select></label>
      {selectedProduct?.kind === 'SUSU' && <label>Daily susu amount (GH₵)<input name="daily_amount" type="number" min="0.01" step="0.01" defaultValue="20.00" required /></label>}
      <p className="form-note">No account is created or charged a registration fee until the manager approves.</p><button className="button" disabled={busy === 'new'}>{busy === 'new' ? 'Submitting…' : 'Submit for approval'}</button>
    </form></section>}
    <section className="approval-list"><div className="panel-heading"><div><span className="label">APPLICATIONS</span><h2>Recent registrations</h2></div></div>
      {loading ? <p className="message">Loading registrations…</p> : items.length === 0 ? <p className="empty-state">No registrations yet.</p> : items.map((item) => <article className="approval-card" key={item.id}>
        <div className="approval-header"><span className={`status-pill ${item.status.toLowerCase()}`}>{item.status_label}</span><span>{new Date(item.submitted_at).toLocaleString()}</span></div>
        <h3>{item.full_name} · {item.phone}</h3><p className="approval-reason">{item.product}{item.product_kind === 'SUSU' ? ` · ${money(item.daily_amount)}/day` : ''} · Line {item.line} · {item.officer}</p>
        {(item.business || item.area) && <p className="approval-meta">{item.business}{item.business && item.area ? ' · ' : ''}{item.area}</p>}
        {item.customer_no && <p className="balanced-text">Account created: {item.customer_no}</p>}{item.decision_note && <p className="approval-meta">{item.decision_note}</p>}
        {item.status === 'PENDING' && isManager && item.officer_id !== userId && <div className="approval-actions"><button disabled={busy === item.id} onClick={() => void decide(item, 'decline')}>Decline</button><button className="approve" disabled={busy === item.id} onClick={() => void decide(item, 'approve')}>{busy === item.id ? 'Saving…' : 'Approve and create account'}</button></div>}
        {item.status === 'PENDING' && isManager && item.officer_id === userId && <p className="maker-warning">You submitted this application. Another manager must review it.</p>}
      </article>)}
    </section>
  </section>
}
