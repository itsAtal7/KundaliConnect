"""Base settings shared by dev, test and production."""
import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/


def env(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-secret-key")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1") or ["localhost"]

INSTALLED_APPS = [
    "daphne",
    "channels",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "apps.common",
    "apps.accounts",
    "apps.audit",
    "apps.catalogue",
    "apps.astrologers",
    "apps.consultations",
    "apps.payments",
    "apps.pooja",
    "apps.orders",
    "apps.chat",
    "apps.dashboards",
    "apps.notifications",
    "apps.content",
    "apps.panchang",
]

# ── Realtime (Django Channels) ───────────────────────────────────────────
CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
}
if env("CHANNEL_LAYER_BACKEND") == "redis":
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {
                "hosts": [env("CHANNEL_REDIS_URL", "redis://localhost:6379/0")]
            },
        }
    }

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.common.middleware.RequestIDMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

DB_ENGINE = env("DJANGO_DB_ENGINE", "sqlite")
if DB_ENGINE == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB", "astro"),
            "USER": env("POSTGRES_USER", "astro"),
            "PASSWORD": env("POSTGRES_PASSWORD", "astro"),
            "HOST": env("POSTGRES_HOST", "db"),
            "PORT": env("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": env("DJANGO_DB_NAME", str(BASE_DIR / "db.sqlite3")),
        }
    }

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "astro-platform-cache",
    }
}
if env("CACHE_REDIS_URL"):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": env("CACHE_REDIS_URL"),
            "TIMEOUT": 60 * 60 * 24 * 30,
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-in"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ── CORS / cookies ───────────────────────────────────────────────────────
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
CORS_ALLOW_CREDENTIALS = True
FRONTEND_URL = env("FRONTEND_URL", "http://localhost:5173").rstrip("/")
JWT_REFRESH_COOKIE = "refresh_token"
JWT_REFRESH_COOKIE_PATH = "/api/v1/auth/"
SESSION_COOKIE_HTTPONLY = True
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:5173")

# ── DRF: envelope, permissions, auth, throttles ──────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_RENDERER_CLASSES": (
        "apps.common.renderers.EnvelopeJSONRenderer",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.EnvelopePagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.common.exceptions.envelope_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
        "user": "300/min",
        "login": "5/min",
        "register": "3/hour",
        "password_reset": "3/hour",
        "contact": "5/hour",
    },
    "COERCE_DECIMAL_TO_STRING": True,
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("JWT_REFRESH_DAYS", 7)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "SIGNING_KEY": SECRET_KEY,
}

# ── Email ────────────────────────────────────────────────────────────────
# If EMAIL_HOST is set (for example Mailtrap), mail goes out over SMTP.
# If it is empty, mail prints to the console (dev default).
EMAIL_HOST = env("EMAIL_HOST", "")
_default_email_backend = (
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_HOST
    else "django.core.mail.backends.console.EmailBackend"
)
EMAIL_BACKEND = env("EMAIL_BACKEND", _default_email_backend)
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", EMAIL_PORT == 465)
# TLS and SSL cannot be on together; port 465 uses SSL, 587/2525 use TLS.
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", not EMAIL_USE_SSL)
EMAIL_TIMEOUT = env_int("EMAIL_TIMEOUT", 10)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "no-reply@ujjain.local")

# ── Celery ───────────────────────────────────────────────────────────────
CELERY_BROKER_URL = env("CELERY_BROKER_URL", "redis://localhost:6379/1")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TIMEZONE = "UTC"
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_BEAT_SCHEDULE = {
    # BR-030: unpaid slot holds expire automatically.
    "expire-consultation-holds": {
        "task": "consultations.expire_pending_holds",
        "schedule": 60.0,
    },
    # FR-NOTI-05: failed email/WhatsApp deliveries are retried with back-off.
    "retry-failed-notifications": {
        "task": "notifications.retry_failed",
        "schedule": 300.0,
    },
    # Keep the next few Panchang days warm for every city.
    "precompute-panchang": {
        "task": "panchang.precompute",
        "schedule": 86400.0,
    },
}

# ── Panchang ─────────────────────────────────────────────────────────────
# Swiss Ephemeris files ship with the app; calculations stay local.
PANCHANG_EARLIEST_YEAR = env_int("PANCHANG_EARLIEST_YEAR", 1900)
PANCHANG_LATEST_YEAR = env_int("PANCHANG_LATEST_YEAR", 2100)

# ── Encryption (Fernet, Phase 2+ kundali fields) ─────────────────────────
FERNET_KEYS = env_list("FERNET_KEYS")

# ── Consultation booking rules (BUSINESS_RULES BR-030..BR-038) ───────────
BOOKING_HOLD_MINUTES = env_int("BOOKING_HOLD_MINUTES", 15)
CONSULTATION_CANCEL_HOURS = env_int("CONSULTATION_CANCEL_HOURS", 24)
BOOKING_MIN_NOTICE_HOURS = env_int("BOOKING_MIN_NOTICE_HOURS", 2)
BOOKING_HORIZON_DAYS = env_int("BOOKING_HORIZON_DAYS", 60)
MAX_RESCHEDULES = env_int("MAX_RESCHEDULES", 2)
CONSULTATION_RESCHEDULE_HOURS = env_int("CONSULTATION_RESCHEDULE_HOURS", 24)

# ── Chat (FR-CHAT-04) ────────────────────────────────────────────────────
CHAT_MEDIA_ROOT = Path(
    env("CHAT_MEDIA_ROOT", str(BASE_DIR / "media" / "private" / "chat"))
)
CHAT_ATTACHMENT_MAX_BYTES = env_int("CHAT_ATTACHMENT_MAX_BYTES", 10 * 1024 * 1024)
CHAT_WS_TICKET_SECONDS = env_int("CHAT_WS_TICKET_SECONDS", 30)

# ── WhatsApp adapter (FR-NOTI-03; disabled until a provider is configured) ─
WHATSAPP_API_URL = env("WHATSAPP_API_URL", "https://graph.facebook.com/v20.0")
WHATSAPP_PHONE_ID = env("WHATSAPP_PHONE_ID", "")
WHATSAPP_TOKEN = env("WHATSAPP_TOKEN", "")

# ── Pooja booking rules (BR-045, BR-050) ────────────────────────────────
POOJA_CANCEL_HOURS = env_int("POOJA_CANCEL_HOURS", 48)
POOJA_PROOF_MAX_BYTES = env_int("POOJA_PROOF_MAX_BYTES", 25 * 1024 * 1024)
POOJA_PROOF_TOKEN_TTL_SECONDS = env_int("POOJA_PROOF_TOKEN_TTL_SECONDS", 3600)

# ── Shop rules (BR-053, BR-060..BR-068) ─────────────────────────────────
SHIPPING_FLAT_RATE = env("SHIPPING_FLAT_RATE", "79.00")
FREE_SHIPPING_THRESHOLD = env("FREE_SHIPPING_THRESHOLD", "1499.00")
SERVICEABLE_PINCODES = env_list("SERVICEABLE_PINCODES")  # empty = all India pincodes
ORDER_CANCEL_HOURS = env_int("ORDER_CANCEL_HOURS", 24)
RETURN_WINDOW_DAYS = env_int("RETURN_WINDOW_DAYS", 7)

# ── Public media (product images) and private media ────────────────────
MEDIA_URL = env("MEDIA_URL", "/media/")
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media" / "public")))
PRODUCT_IMAGE_MAX_BYTES = env_int("PRODUCT_IMAGE_MAX_BYTES", 5 * 1024 * 1024)
AVATAR_MAX_BYTES = env_int("AVATAR_MAX_BYTES", 2 * 1024 * 1024)
INVOICE_PREFIX = env("INVOICE_PREFIX", "INV")
GSTIN = env("GSTIN", "")

# ── Private media (report PDFs, proof uploads in later phases) ───────────
PRIVATE_MEDIA_ROOT = Path(
    env("PRIVATE_MEDIA_ROOT", str(BASE_DIR / "media" / "private"))
)
REPORT_MAX_BYTES = env_int("REPORT_MAX_BYTES", 10 * 1024 * 1024)
REPORT_TOKEN_TTL_SECONDS = env_int("REPORT_TOKEN_TTL_SECONDS", 3600)
DEFAULT_PLATFORM_FEE_PERCENT = env("DEFAULT_PLATFORM_FEE_PERCENT", "10")

# ── Razorpay (test-mode keys for development) ────────────────────────────
RAZORPAY_KEY_ID = env("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = env("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = env("RAZORPAY_WEBHOOK_SECRET", "")
RAZORPAY_API_BASE = env("RAZORPAY_API_BASE", "https://api.razorpay.com/v1")

SENTRY_DSN = env("SENTRY_DSN", "")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "format": '{"level": "%(levelname)s", "logger": "%(name)s", "message": %(message)s}',
        }
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "json"},
    },
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", "INFO")},
}
