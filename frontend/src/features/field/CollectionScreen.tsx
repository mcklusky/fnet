import React from 'react'

type Account = {
  id: number
  account_no: string
  customer_no: string
  customer_name: string
  phone: string
  area: string
  line: number
  product: string
  daily_amount: string
  balance: string
  paid_today: boolean
}

type Receipt = {
  customer_name: string
  account_no: string
  amount: string
  balance: string
  method: string
  business_date: string
  receipt_url: string
}

const money = (value: string) => `GH₵${Number(value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}`

export function CollectionScreen({ csrfToken }: { csrfToken: string }) {
  const [accounts, setAccounts] = React.useState<Account[]>([])
  const [query, setQuery] = React.useState('')
  const [selected, setSelected] = React.useState<Account | null>(null)
  const [amount, setAmount] = React.useState('')
  const [method, setMethod] = React.useState('CASH')
  const [receipt, setReceipt] = React.useState<Receipt | null>(null)
  const [loading, setLoading] = React.useState(true)
  const [submitting, setSubmitting] = React.useState(false)
  const [error, setError] = React.useState('')
  const clientRef = React.useRef(crypto.randomUUID())

  React.useEffect(() => {
    let active = true
    fetch('/api/v1/field/accounts/', { credentials: 'include' })
      .then(async (response) => {
        if (!response.ok) throw new Error(response.status === 401 || response.status === 403 ? 'Your session expired. Sign in again to continue.' : 'Could not load your route.')
        return response.json() as Promise<{ results: Account[] }>
      })
      .then((data) => active && setAccounts(data.results))
      .catch((cause: unknown) => active && setError(cause instanceof Error ? cause.message : 'Could not load your route.'))
      .finally(() => active && setLoading(false))
    return () => { active = false }
  }, [])

  const visibleAccounts = accounts.filter((account) => {
    const text = `${account.customer_name} ${account.customer_no} ${account.account_no} ${account.phone}`.toLowerCase()
    return text.includes(query.toLowerCase())
  })

  async function submitCollection(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected) return
    setSubmitting(true)
    setError('')
    try {
      const response = await fetch('/api/v1/field/collections/', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({ account_id: selected.id, amount, method, client_ref: clientRef.current }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? Object.values(data).flat().join(' ') ?? 'Could not record payment.')
      setReceipt(data as Receipt)
      clientRef.current = crypto.randomUUID()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not record payment. Retry when you have a connection.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="collection-page">
      <a className="back-link" href="/">← Back to workspace</a>
      <p className="eyebrow">FIELD COLLECTION</p>
      <h1>Record a payment</h1>
      <p className="intro">Choose a customer from your assigned route and record funds received.</p>
      {error && <p className="form-error" role="alert">{error}</p>}
      {receipt ? <section className="receipt-card" aria-live="polite">
        <span className="receipt-check">✓</span><p className="eyebrow">PAYMENT RECORDED</p>
        <h2>{money(receipt.amount)}</h2>
        <p>{receipt.customer_name} · {receipt.account_no}</p>
        <p className="receipt-meta">{receipt.method} · Balance {money(receipt.balance)}</p>
        <a className="button" href={receipt.receipt_url}>Open receipt</a>
        <button className="text-button" onClick={() => { setReceipt(null); setSelected(null); setAmount('') }}>Record another payment</button>
      </section> : <div className="collection-layout">
        <section className="customer-panel">
          <label htmlFor="customer-search">Find a customer</label>
          <input id="customer-search" type="search" placeholder="Name, account or phone" value={query} onChange={(event) => setQuery(event.target.value)} />
          <p className="result-count">{loading ? 'Loading your route…' : `${visibleAccounts.length} account${visibleAccounts.length === 1 ? '' : 's'}`}</p>
          <div className="customer-list">
            {visibleAccounts.map((account) => <button key={account.id} className={`customer-option ${selected?.id === account.id ? 'selected' : ''}`} onClick={() => { setSelected(account); setAmount(account.daily_amount); setError('') }}>
              <span className="customer-avatar">{account.customer_name.split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()}</span>
              <span className="customer-info"><strong>{account.customer_name}</strong><span>{account.account_no} · Line {account.line}</span></span>
              {account.paid_today && <span className="paid-badge">Paid</span>}
            </button>)}
            {!loading && visibleAccounts.length === 0 && <p className="empty-state">No customers found on your route.</p>}
          </div>
        </section>
        <section className="payment-panel">
          {selected ? <>
            <div className="selected-customer"><span className="label">SELECTED CUSTOMER</span><strong>{selected.customer_name}</strong><span>{selected.account_no} · {selected.product}</span><span>Current balance: {money(selected.balance)}</span></div>
            <form onSubmit={submitCollection}>
              <label htmlFor="payment-amount">Amount received (GH₵)</label>
              <input id="payment-amount" type="number" min="0.01" max="100000" step="0.01" required value={amount} onChange={(event) => setAmount(event.target.value)} />
              <label htmlFor="payment-method">Payment method</label>
              <select id="payment-method" value={method} onChange={(event) => setMethod(event.target.value)}>
                <option value="CASH">Cash</option><option value="MOMO">MoMo</option><option value="CALPAY">CAL PAY</option>
              </select>
              <button className="button submit-button" disabled={submitting}>{submitting ? 'Recording…' : 'Record payment'}</button>
            </form>
          </> : <div className="select-prompt"><span>＋</span><strong>Select a customer</strong><p>Choose an account from your route to enter a payment.</p></div>}
        </section>
      </div>}
    </section>
  )
}
