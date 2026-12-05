import React from 'react'

type DayRow = {
  business_date: string
  total: string
  cash: string
  momo: string
  calpay: string
  customers: number
  collection_count: number
}
type Report = {
  from_date: string
  to_date: string
  reporting_currency: string
  totals: { total: string; cash: string; momo: string; calpay: string }
  results: DayRow[]
}

const money = (value: string) => `GH₵${Number(value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}`
const isoDate = (date: Date) => {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 10)
}

export function ReportsScreen() {
  const today = new Date()
  const monthAgo = new Date(today)
  monthAgo.setDate(today.getDate() - 29)
  const [fromDate, setFromDate] = React.useState(isoDate(monthAgo))
  const [toDate, setToDate] = React.useState(isoDate(today))
  const [appliedDates, setAppliedDates] = React.useState({ from: isoDate(monthAgo), to: isoDate(today) })
  const [report, setReport] = React.useState<Report | null>(null)
  const [loading, setLoading] = React.useState(true)
  const [error, setError] = React.useState('')

  const loadReport = React.useCallback(async (from: string, to: string) => {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams({ from_date: from, to_date: to })
      const response = await fetch(`/api/v1/reports/daily/?${params}`, { credentials: 'include' })
      const data = await response.json()
      if (!response.ok) throw new Error(data.from_date?.[0] ?? data.to_date?.[0] ?? data.non_field_errors?.[0] ?? 'Could not load the report.')
      setReport(data as Report)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not load the report.')
      setReport(null)
    } finally {
      setLoading(false)
    }
  }, [])

  React.useEffect(() => { void loadReport(appliedDates.from, appliedDates.to) }, [appliedDates, loadReport])

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAppliedDates({ from: fromDate, to: toDate })
  }

  return <section className="operations-page">
    <a className="back-link" href="/">← Back to workspace</a>
    <p className="eyebrow">MANAGEMENT REPORTS</p><h1>Daily collections</h1>
    <p className="intro">Ledger-backed collection totals by business date. Reversals are included in the net figures.</p>
    <form className="report-filters" onSubmit={submit}>
      <label>From<input type="date" value={fromDate} max={toDate} onChange={(event) => setFromDate(event.target.value)} required /></label>
      <label>To<input type="date" value={toDate} min={fromDate} max={isoDate(today)} onChange={(event) => setToDate(event.target.value)} required /></label>
      <button className="button" disabled={loading}>Apply dates</button>
    </form>
    {error && <p className="form-error" role="alert">{error}</p>}
    {loading && <p className="message">Loading report…</p>}
    {report && !loading && <>
      <div className="report-total-grid"><article><span className="label">TOTAL COLLECTED · {report.reporting_currency}</span><strong>{money(report.totals.total)}</strong></article><article><span className="label">CASH</span><strong>{money(report.totals.cash)}</strong></article><article><span className="label">MOMO</span><strong>{money(report.totals.momo)}</strong></article><article><span className="label">CAL PAY</span><strong>{money(report.totals.calpay)}</strong></article></div>
      <section className="daily-report-table"><div className="table-scroll"><table><thead><tr><th>Business date</th><th>Total</th><th>Cash</th><th>MoMo</th><th>CAL PAY</th><th>Customers</th><th>Payments</th></tr></thead><tbody>{report.results.map((row) => <tr key={row.business_date}><td>{new Date(`${row.business_date}T12:00:00`).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })}</td><td className="numeric">{money(row.total)}</td><td className="numeric">{money(row.cash)}</td><td className="numeric">{money(row.momo)}</td><td className="numeric">{money(row.calpay)}</td><td className="numeric">{row.customers}</td><td className="numeric">{row.collection_count}</td></tr>)}</tbody></table></div></section>
    </>}
  </section>
}
