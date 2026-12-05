import React from 'react'

type Account = { id: number; account_no: string; customer_no: string; customer_name: string; phone: string; officer: string; product: string; product_kind: string; balance: string }
type Txn = { id: number; kind: string; kind_label: string; amount: string; method_label: string; business_date: string; note: string; receipt_url: string | null; reversed: boolean; reversal_pending: boolean }
type Detail = Account & { approval_limit: string; day_closed: boolean; transactions: Txn[] }
type Result = { status: 'posted' | 'pending_approval'; amount?: string; message?: string; transaction?: { receipt_url: string }; balance?: string; over_cash_cap?: boolean }

const money = (value: string) => `GH₵${Number(value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}`

export function TellerScreen({ csrfToken }: { csrfToken: string }) {
  const [query, setQuery] = React.useState('')
  const [accounts, setAccounts] = React.useState<Account[]>([])
  const [detail, setDetail] = React.useState<Detail | null>(null)
  const [action, setAction] = React.useState<'deposit' | 'withdraw'>('deposit')
  const [amount, setAmount] = React.useState('')
  const [method, setMethod] = React.useState('CASH')
  const [note, setNote] = React.useState('')
  const [result, setResult] = React.useState<Result | null>(null)
  const [busy, setBusy] = React.useState(false)
  const [error, setError] = React.useState('')
  const clientRef = React.useRef(crypto.randomUUID())

  React.useEffect(() => {
    let active = true
    const q = query.trim()
    if (!q) { setAccounts([]); return () => { active = false } }
    const timer = window.setTimeout(() => {
      fetch(`/api/v1/teller/accounts/?q=${encodeURIComponent(q)}`, { credentials: 'include' })
        .then(async (response) => {
          if (!response.ok) throw new Error('Could not search customer accounts.')
          return response.json() as Promise<{ results: Account[] }>
        })
        .then((data) => active && setAccounts(data.results))
        .catch((cause: unknown) => active && setError(cause instanceof Error ? cause.message : 'Could not search accounts.'))
    }, 180)
    return () => { active = false; window.clearTimeout(timer) }
  }, [query])

  async function loadDetail(accountId: number) {
    setError('')
    try {
      const response = await fetch(`/api/v1/teller/accounts/${accountId}/`, { credentials: 'include' })
      if (!response.ok) throw new Error('Could not load this account.')
      setDetail(await response.json() as Detail)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not load this account.')
    }
  }

  async function post(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!detail) return
    setBusy(true)
    setError('')
    try {
      const endpoint = action === 'deposit' ? 'deposits' : 'withdrawals'
      const response = await fetch(`/api/v1/teller/accounts/${detail.id}/${endpoint}/`, {
        method: 'POST', credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({ amount, method, note, client_ref: clientRef.current }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not process this counter transaction.')
      setResult(data as Result)
      clientRef.current = crypto.randomUUID()
      if (data.status === 'posted') await loadDetail(detail.id)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not process this counter transaction.')
    } finally {
      setBusy(false)
    }
  }

  async function reverse(txn: Txn) {
    const reason = window.prompt('Why does this transaction need to be reversed?')?.trim()
    if (!reason) return
    setBusy(true)
    setError('')
    try {
      const response = await fetch(`/api/v1/teller/transactions/${txn.id}/reversals/`, {
        method: 'POST', credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({ reason }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not request a reversal.')
      setResult({ status: 'pending_approval', message: 'Reversal requested. A manager must approve it before the ledger changes.' })
      if (detail) await loadDetail(detail.id)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not request a reversal.')
    } finally {
      setBusy(false)
    }
  }

  return <section className="operations-page teller-page">
    <a className="back-link" href="/">← Back to workspace</a><p className="eyebrow">OFFICE COUNTER</p><h1>Teller</h1>
    <p className="intro">Search an account to record a deposit or request a withdrawal.</p>
    {error && <p className="form-error" role="alert">{error}</p>}
    <div className="teller-layout">
      <section className="operations-list teller-search"><label htmlFor="teller-search">Find a customer</label><input id="teller-search" type="search" placeholder="Name, account number or phone" value={query} onChange={(event) => { setQuery(event.target.value); setError('') }} />
        {!query.trim() && <p className="empty-state">Search by name, account number, customer number or phone.</p>}
        {accounts.map((account) => <button className={`officer-row ${detail?.id === account.id ? 'selected' : ''}`} key={account.id} onClick={() => { setDetail(null); setResult(null); void loadDetail(account.id) }}><span className="customer-info"><strong>{account.customer_name}</strong><span>{account.account_no} · {account.product}</span></span><span className="officer-total">{money(account.balance)}</span></button>)}
        {query.trim() && accounts.length === 0 && <p className="empty-state">No matching accounts found.</p>}
      </section>
      <section className="operations-form">
        {detail ? <>
          <div className="selected-customer"><span className="label">CUSTOMER ACCOUNT</span><strong>{detail.customer_name}</strong><span>{detail.account_no} · {detail.product} · Officer {detail.officer}</span><span>Balance: {money(detail.balance)}</span></div>
          {detail.day_closed && <p className="form-error">Today is closed. No more counter transactions can be posted.</p>}
          {result && <div className="success-banner" role="status">{result.message ?? `${result.status === 'pending_approval' ? 'Withdrawal approval requested' : 'Transaction posted'} for ${money(result.amount ?? '0')}.`}{result.over_cash_cap && <p>Office cash is above the configured cap.</p>}{result.transaction?.receipt_url && <p><a href={result.transaction.receipt_url}>Open receipt →</a></p>}</div>}
          <div className="action-tabs"><button className={action === 'deposit' ? 'active' : ''} onClick={() => { setAction('deposit'); setResult(null) }}>Deposit</button><button className={action === 'withdraw' ? 'active' : ''} onClick={() => { setAction('withdraw'); setResult(null) }}>Withdrawal</button></div>
          {action === 'withdraw' && detail.product_kind !== 'SAVINGS' ? <p className="empty-state">Susu accounts are paid out at month end and cannot be withdrawn at the counter.</p> : <form onSubmit={post}>
            <label htmlFor="teller-amount">Amount (GH₵)</label><input id="teller-amount" type="number" min="0.01" max="100000" step="0.01" required value={amount} onChange={(event) => setAmount(event.target.value)} />
            {action === 'deposit' ? <><label htmlFor="teller-method">Payment method</label><select id="teller-method" value={method} onChange={(event) => setMethod(event.target.value)}><option value="CASH">Cash</option><option value="MOMO">MoMo</option><option value="CALPAY">CAL PAY</option></select></> : <><label htmlFor="teller-note">Note (optional)</label><textarea id="teller-note" maxLength={200} value={note} onChange={(event) => setNote(event.target.value)} /><p className="field-hint">Requests above {money(detail.approval_limit)} need a separate manager approval. Do not pay out until it is approved.</p></>}
            <button className="button submit-button" disabled={busy || detail.day_closed}>{busy ? 'Processing…' : action === 'deposit' ? 'Record deposit' : 'Request withdrawal'}</button>
          </form>}
          <div className="transaction-history"><h2>Recent transactions</h2>{detail.transactions.map((txn) => <div className="transaction-row" key={txn.id}><div><strong>{txn.kind_label}</strong><span>{txn.business_date} · {txn.method_label}</span>{txn.note && <span>{txn.note}</span>}</div><div><strong className={Number(txn.amount) < 0 ? 'difference-text' : ''}>{money(txn.amount)}</strong>{['DEPOSIT', 'WITHDRAWAL'].includes(txn.kind) && !txn.reversed && !txn.reversal_pending && <button className="text-button" disabled={busy} onClick={() => void reverse(txn)}>Request reversal</button>}{txn.reversal_pending && <span className="field-hint">Reversal pending</span>}{txn.reversed && <span className="field-hint">Reversed</span>}</div></div>)}</div>
        </> : <div className="select-prompt"><span>⌕</span><strong>Select a customer</strong><p>Search for an account, then review its balance and recent activity.</p></div>}
      </section>
    </div>
  </section>
}
