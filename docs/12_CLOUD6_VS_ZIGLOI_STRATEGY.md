# 12 — Cloud6 vs Zigloi: Strategy to Win FNET

*Prepared by Cloud6. Based on Zigloi's public website (zigloilimited.com, viewed 1 Dec 2026), FNET's daily tracker and the Retail Banking Manager's job description.*

---

## 1. Who Zigloi is

- A Ghanaian company offering **cloud-based core banking, API connections, USSD and mobile apps** for financial institutions.
- It was the **Micro Banking Enterprise Unit of Logiciel** and became its own company in **January 2023**, with about 10 years of experience behind it.
- The website lists about **179 clients**: 46 microfinance, 92 microcredit, 12 credit unions, **10 susu companies**, 2 universal/rural banks, 2 insurance companies, 1 FNGO and 14 others.
- It also sells web and mobile app development, business advisory, accounting and investment-readiness services.

## 2. What Zigloi offers (from its products page)

| Product | What it does |
|---|---|
| **Zigloi Micro Banking** (core) | Customer onboarding, deposits and withdrawals, loans (individual, corporate, group), loan interest, accounts, fixed deposits, real-time field monitoring, management reporting, **BoG ORASS reporting via API**, credit reference data, MoMo transactions, automated SMS alerts, offline sync with the agency app, approvals and user management |
| **eSpyon** | Real-time field collection with offline mode; plugs into another core system and uploads at end of day; dashboard (active customers, accounts, users, top 5 agents, branches, today's transactions) |
| **Branchless / Agency App** (Android + USSD) | Field officers onboard clients, take deposits, start withdrawals with customer OTP, take loan applications, record repayments |
| **Clients' USSD App** | Customers check their balance, deposit from MoMo, withdraw to MoMo, view a mini statement, repay loans, buy airtime |
| **ORASS API Reporting** | Generates and submits Bank of Ghana prudential returns: weekly WNB, monthly MAFI and MFNB, semi-annual SAFI, annual YAFI |

## 3. Honest assessment

**Zigloi is strong on paper.** It already has most of the "banking" features: USSD, offline agency app, MoMo, SMS, and especially **ORASS regulatory reporting**, which Lashibi Community Bank will need.

**But FNET still suffers:**

- The **Excel tracker is still used every day** alongside Zigloi: 28 tabs, about 638 columns, broken formulas.
- **Counting and balancing take hours.**
- The manager's KPI is "**100% daily Zigloi reconciliation, zero unexplained variances**", which shows reconciliation is a known struggle.
- **Zigloi's logo is what customers and staff see**, not FNET's.
- FNET has **no website, no social media and no online presence**. A web search for "FNET Susu" returns nothing about the business.

So either FNET isn't using several Zigloi modules, or those modules don't fit how FNET works. **Find out which** (staff interviews, doc 11). It changes the pitch.

## 4. Where Cloud6 can beat Zigloi

| # | Area | Zigloi (from its site) | Cloud6 for FNET |
|---|---|---|---|
| 1 | **Brand** | Generic; Zigloi's own brand shows through | **100% FNET-branded**: FNET logo, colours, app name, SMS sender ID, receipts, website. Ready to rebrand as Lashibi Community Bank |
| 2 | **Cash-up and counting** | Not mentioned | **Counting machine connected**, expected hand-in known before officers arrive, instant Balanced/Short, denomination capture |
| 3 | **Excel replacement** | FNET still uses Excel alongside it | Every section of FNET's tracker built in: lines 1–6, the six savings products, CAL PAY, registration, "deposit without funds", moved accounts, commission |
| 4 | **Controls FNET actually uses** | General approvals | **GH¢80,000 cash-cap alerts**, maker-checker with FNET's thresholds, day lock |
| 5 | **Manager KPIs** | Generic dashboard (active users, top 5 agents) | Dashboard built on **FNET's 90-day KPIs**: GH¢85,000 daily target, zero variances, arrears > 30 days, complaints |
| 6 | **Commission** | Not mentioned | Automatic officer commission (1.3% / 1.5% / 2%) |
| 7 | **Customer experience** | USSD menus | **Branded customer app (PWA) + WhatsApp balance bot + USSD**, plain-language SMS (Twi option), digital passbook |
| 8 | **Customer trust** | SMS alerts | SMS receipt with officer name + balance; **QR-code officer ID cards** customers can scan to verify an officer |
| 9 | **Growth tools** | None listed | Website, social media, Google Business Profile, referral rewards, savings goals, customer loyalty |
| 10 | **Service** | Serves about 179 institutions | **Dedicated local partner** focused on FNET: fast changes, on-site training in Lashibi |
| 11 | **Community Bank journey** | ORASS reporting | Upgrade-readiness tracker + clean data. **Weakness: we don't have ORASS yet**; we either integrate with Zigloi's or build it later |

## 5. Two offers for FNET

The CEO trusts Zigloi, and switching core banking is a big risk for any business that holds people's money. So give him a choice.

### Offer A: "FNET+ on Zigloi" (integrate; low risk, start fast)

Zigloi stays the **core ledger and BoG reporting**. Cloud6 adds what's missing on top:

- The FNET-branded staff app (field collection + cash-up + counting machine + dashboards)
- The FNET-branded customer app + website + social media
- KPI dashboards, commission, controls
- Data flows into Zigloi via API or end-of-day file (Zigloi markets "API Connection services", and eSpyon itself uploads to other cores at end of day, so integration is a normal part of how Zigloi works)

**Dependency:** we need Zigloi's cooperation (API access or import format). Ask FNET to request it as Zigloi's client; FNET owns its data.

### Offer B: "Full Cloud6 platform" (replace; bigger change, full control)

Cloud6 becomes the core (docs 03–11). Zigloi is retired after a parallel run.

**Gap to close first:** BoG ORASS reporting, credit reference data, USSD. Needed before or soon after the Community Bank licence.

### Recommended path: start with A, earn the right to B

1. **Month 1–3:** brand + website + social media + staff app with cash-up and counting machine, integrated with Zigloi. Quick, visible wins: no more Excel, cash-up in minutes, FNET's name everywhere.
2. **Month 4–6:** customer app, WhatsApp bot, referral programme, KPI dashboards.
3. **Month 6+:** once trust is earned and the data is clean, propose a full move off Zigloi, with ORASS built or partnered.

## 6. The FNET brand and digital plan

FNET today: Zigloi's logo, no website, no social media, Excel. Goal: **look like a bank before becoming one.**

### Brand identity

- [ ] Logo refresh, colours, typography: a **brand kit** usable now and adaptable to *Lashibi Community Bank*
- [ ] Tagline in English and Twi
- [ ] Branded receipts, passbooks, savings cards, officer **ID cards with QR verification**, uniforms/T-shirts, office signage, flyers
- [ ] SMS sender ID: `FNET SUSU`

### Online presence

- [ ] **Website** (fnetsusu.com or similar): about us, products (Susu + the six savings products, loans), locations, "become a customer", check your balance, careers, contact/WhatsApp
- [ ] **Google Business Profile** for each location (Lashibi office, Community 23, Solomon City) so people find FNET on Maps
- [ ] **Facebook, Instagram, TikTok, WhatsApp Business** (catalogue + auto-replies)
- [ ] Content plan: customer stories (with consent), savings tips, market-day promos, officer spotlights, Community Bank countdown

### Customer apps

- [ ] **FNET app (PWA, installable)**: balance, statement, savings goals, loan status, pay by MoMo, complaints
- [ ] **WhatsApp bot**: "BAL" → balance, "STMT" → mini statement
- [ ] **USSD** via an aggregator (only if FNET leaves Zigloi's USSD)

### Growth programmes

- [ ] **Referral rewards**: a customer brings a new saver and gets a bonus
- [ ] **Savings goals**: school fees, rent, Christmas, Ramadan, shop stock
- [ ] **Loyalty**: rewards for completing full susu cycles on time, which feeds loan eligibility
- [ ] **Market activations**: officer teams with branded tents at Lashibi, Klagon, Spintex, Ashaiman
- [ ] **Financial literacy sessions** for traders, which builds trust ahead of the Community Bank launch

## 7. The pitch to FNET's CEO (one page)

> **"Your business, your brand, your control."**
>
> Today your staff spend hours counting and balancing, your team still runs on Excel next to Zigloi, and customers see Zigloi's name, not yours. You have no website or social media, yet you're about to become **Lashibi Community Bank**.
>
> Cloud6 gives FNET:
> 1. **Cash-up in minutes**: counting machine + app that already knows what each officer should bring.
> 2. **No more Excel**: every part of your daily tracker in one system.
> 3. **Your own brand everywhere**: staff app, customer app, SMS, receipts, website, social media.
> 4. **Live dashboards** on your GH¢85,000 daily target, GH¢80,000 cash cap and zero-variance goal.
> 5. **Keep Zigloi if you trust it**: we integrate. Move fully to Cloud6 only when you're ready.

### Demo to build for the pitch (2–3 weeks)

1. FNET-branded login + dashboard with real numbers from the November tracker (anonymised)
2. Officer collection screen on a phone, with an SMS receipt
3. Cash-up screen: enter Diana's 24 November count → instant Short/Balanced
4. Website homepage mockup + social media sample posts with the new brand

## 8. Risks and how to handle them

| Risk | Response |
|---|---|
| The CEO is loyal to Zigloi | Offer A keeps Zigloi; we add value on top |
| Zigloi won't give API access | FNET requests its own data as the client; fall back to a daily file export/import |
| Zigloi responds by improving or white-labelling | Move fast; win on local service, brand and FNET-specific features |
| BoG ORASS reporting gap (Offer B) | Stay integrated until ORASS is built or partnered; confirm requirements with BoG or FNET's licensing consultant |
| Cloud6 capacity (small team) | Phase the work; demo first; get a deposit before full build |

## 9. Next actions for Cloud6

1. [ ] Interview FNET staff about Zigloi (template in doc 11): which modules are used, and what hurts
2. [ ] Ask FNET: do they use Zigloi's agency app, USSD, SMS or ORASS today? What do they pay?
3. [ ] Draft the FNET brand kit (logo concepts, colours)
4. [ ] Build the pitch demo (section 7)
5. [ ] Prepare a proposal with Offer A and Offer B + pricing
6. [ ] Book the meeting with FNET's CEO
