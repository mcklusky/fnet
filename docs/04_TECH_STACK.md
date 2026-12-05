# 04 — Tech Stack

The developer is comfortable with **Django**, so the system is built on Django.

| Layer | Choice | Why |
|---|---|---|
| Language / framework | **Python 3.12+, Django 5.x** | The team knows it; mature; strong admin; good for business rules |
| Database | **PostgreSQL 16** | Reliable for money, with transactions, constraints and row locking |
| Office back end | **Django Admin** (customised, e.g. django-unfold) | Customers, officers, products and approvals with little extra work |
| Screens | **Django templates + HTMX** (+ Alpine.js where needed) | Fast pages on cheap phones, no heavy JavaScript framework |
| Offline | **PWA**: service worker + IndexedDB queue | Officers record collections with no network; sync later |
| API | **Django REST Framework** | Used by offline sync and the counting-machine reader; ready for a mobile app later |
| Auth and roles | Django auth + **Groups / permissions**, queryset scoping | Officers see only their customers |
| Audit trail | Append-only ledger + **django-simple-history** | Who changed what, and when |
| Background jobs | **Celery + Redis** (or django-q2 / Huey to start) | Sending SMS, nightly reports, dormancy checks |
| SMS | **Hubtel** (alternatives: Arkesel, mNotify) | Ghanaian, all networks |
| Payments (later) | **Hubtel / Paystack Ghana / ExpressPay** | MoMo collections with automatic confirmation |
| Counting machine | **Web Serial API** (Chrome/Edge); fallback: Python helper with **pyserial** | Reads note counts straight into the cash-up screen |
| Exports | **openpyxl** / django-import-export | Excel reports for the accountant |
| Money type | `DecimalField(max_digits=14, decimal_places=2)`; never float | No rounding errors |
| Hosting | **Railway**, **Render** or a **DigitalOcean** droplet + managed PostgreSQL | Cheap, with backups |
| Static files | WhiteNoise (or a CDN) | Simple |
| Monitoring | **Sentry** (errors) + uptime check | Know when something breaks |
| Tests | pytest + pytest-django + factory_boy | Money logic must be tested |
| Code quality | ruff, black, pre-commit | Consistent code |
| Deployment | Docker + docker-compose; GitHub Actions CI | Repeatable deployments |

## Suggested project layout

```
fnet/
├── backend/
│   ├── apps/
│   │   ├── banking/
│   │   ├── cashup/
│   │   ├── dashboard/
│   │   ├── field/
│   │   ├── notifications/
│   │   └── staff/
│   ├── config/            # Django settings, URLs and WSGI
│   ├── templates/
│   ├── static/             # CSS, JavaScript and PWA assets
│   ├── tools/              # CSS build configuration
│   ├── db.sqlite3          # local demo database; ignored by Git
│   ├── manage.py
│   └── requirements.txt
├── frontend/               # React + TypeScript (Vite)
├── deploy/                 # FNET deployment notes/configuration
├── docs/
├── studio_app/             # separate reference project and TRD
├── compose.yaml            # local PostgreSQL
├── manage.py               # compatibility launcher into backend/
└── requirements.txt        # compatibility include for backend requirements
```

## Running costs (estimate)

| Stage | Monthly |
|---|---|
| Start, about 1,000 customers | about GH¢0–500, mostly SMS |
| Growing | about GH¢1,000–2,500 |

Plus a one-off cost for the counting machine.
