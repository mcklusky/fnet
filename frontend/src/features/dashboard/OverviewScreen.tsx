import React from 'react'

type Overview = {
  business_date: string
  daily_target: string
  collections: { total: string; cash: string; momo: string; calpay: string; customers: number; target_progress_percent: number }
  office_cash: { expected: string; cap: string; cap_percent: number; over_cap: boolean }
  cashups: { balanced: number; completed: number; officers_with_collections: number }
  pending_approvals: number
  active_customers: number
  day_closed: boolean
  imported_tracker_history: { total: string; active_days: number; days_at_target: number }
  officers: { name: string; team: string; collections: string; cash: string; momo_and_calpay: string; customers: number; cashup_status: string | null }[]
}

const money = (value: string) => `GH₵${Number(value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}`

export function OverviewScreen() {
  const [data, setData] = React.useState<Overview | null>(null)
  const [error, setError] = React.useState('')

  React.useEffect(() => {
    let active = true
    fetch('/api/v1/dashboard/overview/', { credentials: 'include' })
      .then(async (response) => {
        if (!response.ok) throw new Error(response.status === 403 ? 'The management dashboard is not available for this role.' : 'Could not load the dashboard.')
        return response.json() as Promise<Overview>
      })
      .then((result) => active && setData(result))
      .catch((cause: unknown) => active && setError(cause instanceof Error ? cause.message : 'Could not load the dashboard.'))
    return () => { active = false }
  }, [])

  return <section className="operations-page">
    <p className="eyebrow">MANAGEMENT OVERVIEW</p><h1>Today at FNET</h1>
    <p className="intro">{data ? new Date(`${data.business_date}T12:00:00`).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' }) : 'Collections, cash position and team progress.'}</p>
    {error && <p className="form-error" role="alert">{error}</p>}
    {!data && !error && <p className="message">Loading today’s figures…</p>}
    {data && <>
      <div className="overview-cards">
        <article className="metric-card primary"><span className="label">COLLECTED TODAY</span><strong>{money(data.collections.total)}</strong><span>{data.collections.customers} customers · target {money(data.daily_target)}</span><div className="progress-track"><span style={{ width: `${data.collections.target_progress_percent}%` }} /></div><small>{data.collections.target_progress_percent}% of daily target</small></article>
        <article className="metric-card"><span className="label">CASH IN OFFICE</span><strong>{money(data.office_cash.expected)}</strong><span>Cash cap {money(data.office_cash.cap)}</span><div className="progress-track"><span className={data.office_cash.over_cap ? 'over' : ''} style={{ width: `${data.office_cash.cap_percent}%` }} /></div><small>{data.office_cash.over_cap ? 'Above the configured cap' : `${data.office_cash.cap_percent}% of cash cap`}</small></article>
        <article className="metric-card"><span className="label">CASH-UPS</span><strong>{data.cashups.balanced} / {data.cashups.completed}</strong><span>{data.cashups.officers_with_collections} officers with collections</span><a href="/cashups/">Review cash-up →</a></article>
        <article className="metric-card"><span className="label">PENDING APPROVALS</span><strong>{data.pending_approvals}</strong><span>Manager review required</span><a href="/dashboard/">Open approvals →</a></article>
      </div>
      <div className="overview-columns">
        <section className="report-panel"><div className="panel-heading"><div><span className="label">COLLECTION MIX</span><h2>Today’s receipts</h2></div><a href="/reports/">Open reports →</a></div><div className="payment-mix"><div><span>Cash</span><strong>{money(data.collections.cash)}</strong></div><div><span>MoMo</span><strong>{money(data.collections.momo)}</strong></div><div><span>CAL PAY</span><strong>{money(data.collections.calpay)}</strong></div></div><div className="small-stat"><span>Active customers</span><strong>{data.active_customers.toLocaleString()}</strong></div><div className="small-stat"><span>Imported tracker history</span><strong>{money(data.imported_tracker_history.total)}</strong></div></section>
        <section className="report-panel"><div className="panel-heading"><div><span className="label">TEAM PERFORMANCE</span><h2>Field officers</h2></div><span className="day-state">{data.day_closed ? 'Day locked' : 'Day open'}</span></div>{data.officers.length ? <div className="officer-table">{data.officers.map((officer) => <div className="overview-officer" key={officer.name}><div><strong>{officer.name}</strong><span>{officer.team || 'No team'} · {officer.customers} customers</span></div><div><strong>{money(officer.collections)}</strong><span>{officer.cashup_status ? officer.cashup_status.toLowerCase() : 'Cash-up pending'}</span></div></div>)}</div> : <p className="empty-state">No collections recorded yet today.</p>}<a className="day-close-link" href="/day-close/">{data.day_closed ? 'Review day close' : 'Review day close →'}</a></section>
      </div>
    </>}
  </section>
}
