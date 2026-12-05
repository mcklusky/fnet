import React from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'
import { CollectionScreen } from './features/field/CollectionScreen'
import { CashUpScreen } from './features/cashup/CashUpScreen'
import { DayCloseScreen } from './features/cashup/DayCloseScreen'
import { OverviewScreen } from './features/dashboard/OverviewScreen'
import { ReportsScreen } from './features/dashboard/ReportsScreen'
import { TellerScreen } from './features/teller/TellerScreen'
import { ApprovalsScreen } from './features/approvals/ApprovalsScreen'
import { RegistrationsScreen } from './features/backoffice/RegistrationsScreen'
import { LoansScreen } from './features/backoffice/LoansScreen'
import { ComplaintsScreen } from './features/backoffice/ComplaintsScreen'

type Profile = {
  id: number
  csrf_token: string
  display_name: string
  role_label: string
  rank_label: string
  team: { name: string; areas: string } | null
  capabilities: { is_management: boolean; is_cashier: boolean; is_officer: boolean }
}

function App() {
  const [profile, setProfile] = React.useState<Profile | null>(null)
  const [state, setState] = React.useState<'loading' | 'signed-in' | 'signed-out' | 'unavailable'>('loading')

  React.useEffect(() => {
    let active = true
    fetch('/api/v1/auth/me/', { credentials: 'include' })
      .then((response) => {
        if (response.status === 401 || response.status === 403) return null
        if (!response.ok) throw new Error('API unavailable')
        return response.json() as Promise<Profile>
      })
      .then((user) => {
        if (!active) return
        setProfile(user)
        setState(user ? 'signed-in' : 'signed-out')
      })
      .catch(() => active && setState('unavailable'))
    return () => { active = false }
  }, [])

  const collectionRoute = window.location.pathname.startsWith('/collect')
  const cashupRoute = window.location.pathname.startsWith('/cashups')
  const dayCloseRoute = window.location.pathname.startsWith('/day-close')
  const overviewRoute = window.location.pathname.startsWith('/overview')
  const reportsRoute = window.location.pathname.startsWith('/reports')
  const tellerRoute = window.location.pathname.startsWith('/teller')
  const approvalsRoute = window.location.pathname.startsWith('/approvals')
  const registrationsRoute = window.location.pathname.startsWith('/registrations')
  const loansRoute = window.location.pathname.startsWith('/loans')
  const complaintsRoute = window.location.pathname.startsWith('/complaints')

  if (collectionRoute || cashupRoute || dayCloseRoute || overviewRoute || reportsRoute || tellerRoute || approvalsRoute || registrationsRoute || loansRoute || complaintsRoute) {
    return (
      <main>
        <header className="topbar">
          <a className="brand" href="/" aria-label="FNET home"><span className="brand-mark">F</span><span>FNET<span className="brand-sub">SUSU ENTERPRISE</span></span></a>
          {profile && <span className="user-chip">{profile.display_name} <span>·</span> {profile.role_label}</span>}
        </header>
        {state === 'loading' && <p className="message">Loading your profile…</p>}
        {state === 'unavailable' && <p className="message error" role="alert">The FNET service could not be reached. Refresh to try again.</p>}
        {state === 'signed-out' && <section className="signin-card"><div><h2>Sign in to continue</h2><p>Your staff session is required to access this workspace.</p></div><a className="button" href={`/login/?next=${encodeURIComponent(window.location.pathname)}`}>Sign in</a></section>}
        {profile && collectionRoute && (profile.capabilities.is_officer ? <CollectionScreen csrfToken={profile.csrf_token} /> : <p className="message error">Field collection is only available to assigned field bankers.</p>)}
        {profile && cashupRoute && (profile.capabilities.is_cashier ? <CashUpScreen csrfToken={profile.csrf_token} /> : <p className="message error">Cash-up is only available to cashiers and managers.</p>)}
        {profile && dayCloseRoute && (profile.capabilities.is_management ? <DayCloseScreen csrfToken={profile.csrf_token} /> : <p className="message error">Day close is only available to managers.</p>)}
        {profile && overviewRoute && (profile.capabilities.is_management ? <OverviewScreen /> : <p className="message error">The management overview is only available to managers.</p>)}
        {profile && reportsRoute && (profile.capabilities.is_management ? <ReportsScreen /> : <p className="message error">Reports are only available to managers.</p>)}
        {profile && tellerRoute && (profile.capabilities.is_cashier ? <TellerScreen csrfToken={profile.csrf_token} /> : <p className="message error">Teller is only available to cashiers and managers.</p>)}
        {profile && approvalsRoute && (profile.capabilities.is_management ? <ApprovalsScreen csrfToken={profile.csrf_token} currentUserId={profile.id} /> : <p className="message error">Approvals are only available to managers.</p>)}
        {profile && registrationsRoute && (profile.capabilities.is_officer || profile.capabilities.is_cashier ? <RegistrationsScreen csrfToken={profile.csrf_token} userId={profile.id} isOfficer={profile.capabilities.is_officer} isManager={profile.capabilities.is_management} /> : <p className="message error">Customer registrations are not available to this role.</p>)}
        {profile && loansRoute && (profile.capabilities.is_cashier ? <LoansScreen csrfToken={profile.csrf_token} userId={profile.id} isOfficer={profile.capabilities.is_officer} isManager={profile.capabilities.is_management} /> : <p className="message error">Loan applications are only available to cashiers and managers.</p>)}
        {profile && complaintsRoute && (profile.capabilities.is_officer || profile.capabilities.is_cashier ? <ComplaintsScreen csrfToken={profile.csrf_token} isCashier={profile.capabilities.is_cashier} /> : <p className="message error">Customer service is not available to this role.</p>)}
      </main>
    )
  }

  return (
    <main>
      <header className="topbar">
        <a className="brand" href="/" aria-label="FNET home"><span className="brand-mark">F</span><span>FNET<span className="brand-sub">SUSU ENTERPRISE</span></span></a>
        {profile && <span className="user-chip">{profile.display_name} <span>·</span> {profile.role_label}</span>}
      </header>
      <section className="welcome">
        <p className="eyebrow">STAFF WORKSPACE</p>
        <h1>{profile ? `Welcome, ${profile.display_name.split(' ')[0]}` : 'Your daily operations, together.'}</h1>
        <p className="intro">Field collections, teller services and cash-up tools for FNET teams.</p>
      </section>
      {state === 'loading' && <p className="message" aria-live="polite">Checking your sign-in…</p>}
      {state === 'unavailable' && <p className="message error" role="alert">The FNET service could not be reached. Check that the backend is running, then refresh.</p>}
      {state === 'signed-out' && <section className="signin-card"><div><h2>Sign in to your workspace</h2><p>Use your FNET staff account to access the tools available for your role.</p></div><a className="button" href="/login/?next=/">Sign in</a></section>}
      {profile && <>
        <section className="profile-card"><div><span className="label">YOUR ROLE</span><strong>{profile.role_label}</strong></div><div><span className="label">RANK</span><strong>{profile.rank_label}</strong></div><div><span className="label">TEAM</span><strong>{profile.team?.name ?? 'Not assigned'}</strong></div>{profile.team?.areas && <div><span className="label">TEAM AREAS</span><strong>{profile.team.areas}</strong></div>}</section>
        <h2 className="section-title">Your tools</h2>
        <section className="tool-grid">
          {profile.capabilities.is_officer && <a className="tool-card" href="/collect/"><span className="tool-icon">↗</span><strong>Field collection</strong><span>Record customer payments on your route</span></a>}
          {profile.capabilities.is_cashier && <a className="tool-card" href="/cashups/"><span className="tool-icon">▤</span><strong>Cash-up</strong><span>Reconcile field collections with counted notes and coins</span></a>}
          {profile.capabilities.is_cashier && <a className="tool-card" href="/teller/"><span className="tool-icon">＄</span><strong>Teller</strong><span>Search accounts, record deposits and request withdrawals</span></a>}
          {(profile.capabilities.is_officer || profile.capabilities.is_cashier) && <a className="tool-card" href="/registrations/"><span className="tool-icon">+</span><strong>Customer onboarding</strong><span>Submit customer registrations and review decisions</span></a>}
          {profile.capabilities.is_cashier && <a className="tool-card" href="/loans/"><span className="tool-icon">GH₵</span><strong>Loan applications</strong><span>Record requests and review manager decisions</span></a>}
          {(profile.capabilities.is_officer || profile.capabilities.is_cashier) && <a className="tool-card" href="/complaints/"><span className="tool-icon">!</span><strong>Customer complaints</strong><span>Log concerns and follow cases through resolution</span></a>}
          {profile.capabilities.is_management && <a className="tool-card" href="/overview/"><span className="tool-icon">▥</span><strong>Management overview</strong><span>Track collection totals, cash position and teams</span></a>}
          {profile.capabilities.is_management && <a className="tool-card" href="/reports/"><span className="tool-icon">▤</span><strong>Reports</strong><span>Review daily collections by payment method</span></a>}
          {profile.capabilities.is_management && <a className="tool-card" href="/approvals/"><span className="tool-icon">✓</span><strong>Approvals</strong><span>Review maker-checker requests with a second person</span></a>}
          {profile.capabilities.is_management && <a className="tool-card" href="/day-close/"><span className="tool-icon">✓</span><strong>Day close</strong><span>Review blockers and lock the business day</span></a>}
        </section>
      </>}
      <footer>FNET Susu Enterprise <span>·</span> Save small, grow big</footer>
    </main>
  )
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>)
