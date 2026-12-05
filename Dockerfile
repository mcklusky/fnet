FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=Africa/Accra
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client tzdata \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home fnet

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
RUN rm -f backend/db*.sqlite3 backend/*.log \
    && cd backend && DJANGO_DEBUG=0 DJANGO_ALLOWED_HOSTS=build.local \
       DJANGO_SECRET_KEY=build-only-not-used-at-runtime-0123456789abcdefghijklmnop \
       python manage.py collectstatic --noinput \
    && chown -R fnet /app

USER fnet
WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/')"
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi --bind 0.0.0.0:8000 --workers 3 --timeout 60 --access-logfile -"]
