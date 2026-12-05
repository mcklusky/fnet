import React from 'react'

type DayCloseInfo = {
  business_date: string
  closed: boolean
  expected_cash: string
  counted_cash: string | null
  difference: string | null
  cash_cap: string
  over_cash_cap: boolean
  blockers: string[]
  closed_by: string | null
  note: string
}

const money = (value: number | string) => `GH₵${Number(value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}`

export function DayCloseScreen({ csrfToken }: { csrfToken: string }) {
  const [info, setInfo] = React.useState<DayCloseInfo | null>(null)
  const [counted, setCounted] = React.useState('')
  const [note, setNote] = React.useState('')
  const [loading, setLoading] = React.useState(true)
  const [saving, setSaving] = React.useState(false)
  const [error, setError] = React.useState('')

  React.useEffect(() => {
    let active = true
    fetch('/api/v1/day-close/', { credentials: 'include' })
      .then(async (response) => {
        if (!response.ok) throw new Error('Could not load day-close readiness.')
        return response.json() as Promise<DayCloseInfo>
      })
      .then((data) => {
        if (!active) return
        setInfo(data)
        setCounted(data.counted_cash ?? data.expected_cash)
        setNote(data.note)
      })
      .catch((cause: unknown) => active && setError(cause instanceof Error ? cause.message : 'Could not load day-close data.'))
      .finally(() => active && setLoading(false))
    return () => { active = false }
  }, [])

  const difference = Number(counted || 0) - Number(info?.expected_cash ?? 0)

  async function closeDay(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!window.confirm('Close and lock this business day? No more transactions can be posted to this date.')) return
    setSaving(true)
    setError('')
    try {
      const response = await fetch('/api/v1/day-close/', {
        method: 'POST', credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({ counted_cash: counted, note }),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail ?? 'Could not close the business day.')
      setInfo(data as DayCloseInfo)
      setCounted(data.counted_cash)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not close the business day.')
    } finally {
      setSaving(false)
    }
  }

  return <section className="operations-page">
    <a className="back-link" href="/">← Back to workspace</a>
    <p className="eyebrow">MANAGER CONTROL</p><h1>Close the business day</h1>
    <p className="intro">Review cash-up and approvals before locking today’s ledger.</p>
    {error && <p className="form-error" role="alert">{error}</p>}
    {loading ? <p className="message">Loading close readiness…</p> : info && <>
      <section className="close-summary">
        <span className="label">BUSINESS DATE</span><strong>{new Date(`${info.business_date}T12:00:00`).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</strong>
        <div className="close-metrics"><div><span className="label">EXPECTED OFFICE CASH</span><strong>{money(info.expected_cash)}</strong></div><div><span className="label">CASH CAP</span><strong>{money(info.cash_cap)}</strong></div></div>
        {info.over_cash_cap && <p className="form-error">Office cash is above the configured cash cap.</p>}
        {info.closed ? <div className="success-banner">Day locked by {info.closed_by}. Counted {money(info.counted_cash ?? '0')}. {info.note}</div> : <>
          <div className="blocker-panel"><h2>Readiness</h2>{info.blockers.length ? <ul>{info.blockers.map((blocker) => <li key={blocker}>{blocker}</li>)}</ul> : <p className="balanced-text">No outstanding cash-ups or approvals. Ready to close.</p>}</div>
          <form className="day-close-form" onSubmit={closeDay}>
            <label htmlFor="safe-count">Cash counted in the safe (GH₵)</label>
            <input id="safe-count" type="number" min="0" step="0.01" required value={counted} onChange={(event) => setCounted(event.target.value)} />
            {difference !== 0 && <><label htmlFor="close-note">Explain the difference</label><textarea id="close-note" maxLength={255} required value={note} onChange={(event) => setNote(event.target.value)} /></>}
            <p className="close-difference">Difference from expected: <strong className={difference === 0 ? 'balanced-text' : 'difference-text'}>{difference > 0 ? '+' : ''}{money(difference)}</strong></p>
            <button className="button submit-button" disabled={saving || info.blockers.length > 0}>{saving ? 'Closing…' : 'Close and lock day'}</button>
          </form>
        </>}
      </section>
    </>}
  </section>
}
