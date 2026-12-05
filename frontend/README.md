# FNET React client

React + TypeScript single-page client built with Vite. The development server proxies `/api`, `/admin`, `/login`, `/logout`, `/field`, `/cashup`, `/dashboard`, and `/static` to Django at `http://127.0.0.1:8000` by default.

From this folder, run `npm install` and `npm run dev`. Set `VITE_API_PROXY_TARGET` when Django runs on another address. The workspace includes React flows for field collection, teller, cash-up, day close, management overview, daily reports, approvals, customer onboarding, loan applications, and customer complaints. Staff management and remaining back-office screens remain on Django while their APIs and React replacements are completed.
