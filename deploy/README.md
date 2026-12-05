# Deploying FNET

Production runs as Docker Compose: the Django app (gunicorn), PostgreSQL 17, an SMS worker, a daily backup job, and Caddy for automatic HTTPS.

## First install

1. A Linux server with Docker, and a domain name (e.g. `app.fnetsusu.com`) pointing at the server's IP address.
2. `cp deploy/.env.example deploy/.env` and fill in every value. Generate the secret key with
   `python -c "import secrets; print(secrets.token_urlsafe(64))"`.
3. `docker compose -f deploy/compose.prod.yaml --env-file deploy/.env up -d --build`
4. `docker compose -f deploy/compose.prod.yaml exec web python manage.py setup_fnet --password '<initial password>'`
5. Sign in at `https://<your domain>` as a manager and import the S&L tracker under **Reports → S&L Daily Tracker**.
6. Every user changes their password from **My profile** on first sign-in. Add staff emails in the back office so "Forgot password?" works.

## Safety rules built in

- With `DJANGO_DEBUG=0` the app will not start without a 50+ character secret key and real host names.
- HTTPS only: secure cookies, HSTS for one year, sessions end after 10 hours.
- Passwords: at least 10 characters, not common, not all numbers, not like the username.

## Backups

- The `backup` service writes `fnet-<date>.dump` to the `backups` volume every 24 hours and keeps 30 (`FNET_BACKUP_KEEP`).
- **Copy backups off the server every day** (another disk or cloud storage).
- Manual backup: `docker compose -f deploy/compose.prod.yaml exec web python manage.py backup_db`
- Restore (test this monthly on a spare machine):
  `docker compose -f deploy/compose.prod.yaml exec -T db pg_restore -U fnet -d fnet --clean < fnet-<date>.dump`

## Updating

`docker compose -f deploy/compose.prod.yaml --env-file deploy/.env up -d --build` (migrations run on start). Take a manual backup first.

## Vercel (alternative to Docker)

The Vercel project uses `backend` as its root directory; `backend/vercel.json` holds the region and the SMS schedule.

- Database: Neon Postgres from the Vercel Marketplace (sets `DATABASE_URL`). Run migrations from a computer:
  `DATABASE_URL=<Neon direct URL> python manage.py migrate`, before each deploy that adds migrations.
- Environment variables: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` (your custom domain),
  `CRON_SECRET` (random, 16+ characters), and the Brevo keys. Vercel's own deployment URLs are trusted automatically.
- SMS: the `send-sms` schedule calls `/internal/send-sms/` every minute (needs the Pro plan; Hobby allows every 15 minutes).
- Backups: no `backup_db` job on Vercel. Rely on Neon's point-in-time restore and export a copy off-site regularly.
