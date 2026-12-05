import React from 'react'

type CashUp = {
  expected_cash: string
  counted_cash: string
  difference: string
  status: string
  status_label: string
  reason: string
}

type Officer = {
  officer_id: number
  officer_name: string
  team: string
  cash_collected: string
  collection_count: number
  cashup: CashUp | null
}

type CashUpResult = CashUp & { officer_name: string; business_date: string }

const NOTES = ['200', '100', '50', '20', '10', '5', '2', '1']
const COINS = ['2', '1', '0.50', '0.20', '0.10', '0.05']
const money = (value: number | string) => `GH₵${Number(value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}`

export function CashUpScreen({ csrfToken }: { csrfToken: string }) {
  const [officers, setOfficers] = React.useState<Officer[]>([])
  const [selected, setSelected] = React.useState<Officer | null>(null)
  const [quantities, setQuantities] = React.useState<Record<string, string>>({})
  const [reason, setReason] = React.useState('')
  const [loading, setLoading] = React.useState(true)
  const [saving, setSaving] = React.useState(false)
  const [error, setError] = React.useState('')
  const [saved, setSaved] = React.useState<CashUpResult | null>(null)

  const load = React.useCallback(async () => {
    const response = await fetch('/api/v1/cashups/', { credentials: 'include' })
    if (!response.ok) throw new Error('Could not load today’s collection totals.')
    const data = await response.json() as { results: Officer[] }
    setOfficers(data.results)
  }, [])

  React.useEffect(() => {
    let active = true
    fetch('/api/v1/cashups/', { credentials: 'include' })
      .then(async (response) => {
        if (!response.ok) throw new Error('Could not load today’s collection totals.')
        return response.json() as Promise<{ results: Officer[] }>
      })
      .then((data) => active && setOfficers(data.results))
      .catch((cause: unknown) => active && setError(cause instanceof Error ? cause.message : 'Could not load cash-up data.'))
      .finally(() => active && setLoading(false))
    return () => { active = false }
  }, [])

  const countCents = [...NOTES.map((d) => ['NOTE', d] as const), ...COINS.map((d) => ['COIN', d] as const)]
    .reduce((sum, [kind, denomination]) => sum + Number(quantities[`${kind}-${denomination}`] || 0) * Math.round(Number(denomination) * 100), 0)
  const expectedCents = Math.round(Number(selected?.cash_collected ?? 0) * 100)
  const differenceCents = countCents - expectedCents
  const countTotal = countCents / 100

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected) return
    setSaving(true)
    setError('')
    try {
      const counts = [...NOTES.map((denomination) => ({ kind: 'NOTE', denomination, quantity: Number(quantities[`NOTE-${denomination}`] || 0) })),
        ...COINS.map((denomination) => ({ kind: 'COIN', denomination, quantity: Number(quantities[`COIN-${denomination}`] || 0) }))]
      const response = await fetch('/api/v1/cashups/', {
        method: 'POST', credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({ officer_id: selected.officer_id, counts, source: 'MANUAL', reason }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not save the cash-up.')
      setSaved(data as CashUpResult)
      await load()
      setSelected(null)
      setQuantities({})
      setReason('')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not save the cash-up.')
    } finally {
      setSaving(false)
    }
  }

  return <section className="operations-page">
    <a className="back-link" href="/">← Back to workspace</a>
    <p className="eyebrow">CASH-UP</p><h1>Count field cash</h1>
    <p className="intro">Compare counted notes and coins with each officer’s recorded cash collections.</p>
    {error && <p className="form-error" role="alert">{error}</p>}
    {saved && <p className="success-banner" role="status">{saved.officer_name}: {saved.status.toLowerCase()} — counted {money(saved.counted_cash)}.</p>}
    {loading ? <p className="message">Loading officers…</p> : officers.length === 0 ? <p className="empty-panel">No field cash collections are recorded for today.</p> : <div className="operations-layout">
      <section className="operations-list">
        <h2>Officers today</h2>
        {officers.map((officer) => <button key={officer.officer_id} disabled={Boolean(officer.cashup)} className={`officer-row ${selected?.officer_id === officer.officer_id ? 'selected' : ''}`} onClick={() => { setSelected(officer); setSaved(null); setReason(''); setQuantities({}) }}>
          <span className="customer-info"><strong>{officer.officer_name}</strong><span>{officer.team || 'No team'} · {officer.collection_count} cash collection{officer.collection_count === 1 ? '' : 's'}</span></span>
          <span className="officer-total">{officer.cashup ? <span className={`status-pill ${officer.cashup.status.toLowerCase()}`}>{officer.cashup.status_label}</span> : money(officer.cash_collected)}</span>
        </button>)}
      </section>
      <section className="operations-form">
        {selected ? <>
          <div className="selected-customer"><span className="label">OFFICER</span><strong>{selected.officer_name}</strong><span>Expected cash: {money(expected)}</span></div>
          {selected.cashup ? <p>Cash-up already recorded: {selected.cashup.status_label}.</p> : <form onSubmit={save}>
            <h3>Bank notes</h3><div className="denomination-grid">{NOTES.map((denom) => <label key={`NOTE-${denom}`} className="denomination"><span>GH₵{denom}</span><input aria-label={`Number of ${denom} cedi notes`} type="number" min="0" step="1" inputMode="numeric" value={quantities[`NOTE-${denom}`] ?? ''} onChange={(event) => setQuantities((values) => ({ ...values, [`NOTE-${denom}`]: event.target.value }))} /></label>)}</div>
            <h3>Coins</h3><div className="denomination-grid">{COINS.map((denom) => <label key={`COIN-${denom}`} className="denomination"><span>GH₵{denom}</span><input aria-label={`Number of ${denom} cedi coins`} type="number" min="0" step="1" inputMode="numeric" value={quantities[`COIN-${denom}`] ?? ''} onChange={(event) => setQuantities((values) => ({ ...values, [`COIN-${denom}`]: event.target.value }))} /></label>)}</div>
            <div className="reconciliation"><span>Counted <strong>{money(countTotal)}</strong></span><span>Difference <strong className={differenceCents === 0 ? 'balanced-text' : 'difference-text'}>{differenceCents > 0 ? '+' : ''}{money(differenceCents / 100)}</strong></span></div>
            {differenceCents !== 0 && <><label htmlFor="cashup-reason">Explain the difference</label><textarea id="cashup-reason" required maxLength={255} value={reason} onChange={(event) => setReason(event.target.value)} /></>}
            <button className="button submit-button" disabled={saving}>{saving ? 'Saving…' : 'Save cash-up'}</button>
          </form>}
        </> : <div className="select-prompt"><span>＋</span><strong>Select an officer</strong><p>Choose an officer to enter the cash count.</p></div>}
      </section>
    </div>}
  </section>
}
