"""
FNET Susu Platform settings.

Defaults to SQLite for local development; set DATABASE_URL for PostgreSQL in production.
"""
import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# Production = DJANGO_DEBUG=0. It refuses to start without a real secret key and explicit host names.
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-set-DJANGO_SECRET_KEY-in-production" if DEBUG else "")
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "*" if DEBUG else "").split(",") if h.strip()]
ON_VERCEL = bool(os.environ.get("VERCEL"))
# Vercel sets these per deployment (preview and production URLs); trust them so every deployment works.
ALLOWED_HOSTS += [h for h in (os.environ.get(k) for k in ("VERCEL_URL", "VERCEL_BRANCH_URL",
                                                          "VERCEL_PROJECT_PRODUCTION_URL")) if h]
if not DEBUG:
    if len(SECRET_KEY) < 50:
        raise ImproperlyConfigured("Set DJANGO_SECRET_KEY to a random value of 50+ characters.")
    if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
        raise ImproperlyConfigured("Set DJANGO_ALLOWED_HOSTS to the real domain name(s), comma-separated.")
    CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in ALLOWED_HOSTS]
    ALLOWED_HOSTS += ["127.0.0.1", "localhost"]  # container health check calls the app directly
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SSL_REDIRECT", "1") == "1"
    SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/$"]
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_AGE = 60 * 60 * 10  # one working day; money app
SESSION_COOKIE_HTTPONLY = True

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "rest_framework",
    "apps.staff",
    "apps.banking",
    "apps.cashup",
    "apps.field",
    "apps.dashboard",
    "apps.notifications",
    "apps.management",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.management.middleware.PasswordChangeRequired",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.dashboard.context_processors.brand",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=60,
        conn_health_checks=True,
    )
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
}

AUTH_USER_MODEL = "staff.User"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "login"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Africa/Accra"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG or ON_VERCEL
                    else "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
# shortcut: on Vercel WhiteNoise serves static files straight from the app folders (no collectstatic step,
# so no hashed file names); add a collectstatic build step if browsers cache stale CSS after a deploy.
WHITENOISE_USE_FINDERS = ON_VERCEL
# Vercel Schedule calls /internal/send-sms/ with "Authorization: Bearer <CRON_SECRET>".
CRON_SECRET = os.environ.get("CRON_SECRET", "")
BACKUP_DIR = Path(os.environ.get("FNET_BACKUP_DIR", BASE_DIR / "backups"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO" if not DEBUG else "WARNING")},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- FNET business settings (will move to the database later) ----
FNET = {
    "NAME": "FNET Susu Enterprise",
    "SHORT": "FNET",
    "TAGLINE": "Save small, grow big",
    "SMS_SENDER": "FNET SUSU",
    "PHONE": os.environ.get("FNET_PHONE", ""),  # customer helpline printed on receipts
    "IDLE_MINUTES": int(os.environ.get("FNET_IDLE_MINUTES", "15")),  # office screens sign out when left alone
    "DAILY_TARGET": 85000,
    "CASH_CAP": 80000,
    # shortcut: placeholder limit until FNET answers open question 11 (limits per role); move to the DB then
    "APPROVAL_LIMIT": 1000,
}

# ---- Brevo: SMS receipts (API) and email (SMTP relay). Messages wait in the outbox until BREVO_API_KEY is set;
# run `manage.py send_sms --loop` next to the server.
BREVO = {
    "API_KEY": os.environ.get("BREVO_API_KEY", ""),
    "SMS_URL": os.environ.get("BREVO_SMS_URL", "https://api.brevo.com/v3/transactionalSMS/sms"),
    "SMS_SENDER": os.environ.get("BREVO_SMS_SENDER", "FNET SUSU")[:11],
}
EMAIL_BACKEND = ("django.core.mail.backends.smtp.EmailBackend" if os.environ.get("BREVO_SMTP_LOGIN")
                 else "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("BREVO_SMTP_HOST", "smtp-relay.brevo.com")
EMAIL_PORT = int(os.environ.get("BREVO_SMTP_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("BREVO_SMTP_LOGIN", "")
EMAIL_HOST_PASSWORD = os.environ.get("BREVO_SMTP_KEY", "")
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = os.environ.get("FNET_FROM_EMAIL", "FNET Susu Enterprise <no-reply@fnetsusu.com>")
