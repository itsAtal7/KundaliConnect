"""Settings used by the automated test suite."""
from .base import *  # noqa: F401,F403

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Tests must not reach the real payment gateway or SMTP server.
RAZORPAY_KEY_ID = ""
RAZORPAY_KEY_SECRET = ""
RAZORPAY_WEBHOOK_SECRET = ""
EMAIL_HOST = ""
CELERY_TASK_ALWAYS_EAGER = True
CELERY_BROKER_URL = "memory://"
CELERY_RESULT_BACKEND = "cache+memory://"

# Throttles are exercised explicitly where needed; keep the rest out of tests.
REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {
    "anon": "100000/min",
    "user": "100000/min",
    "login": "100000/min",
    "register": "100000/min",
    "password_reset": "100000/min",
    "contact": "100000/min",
}}

LOGGING = {"version": 1, "disable_existing_loggers": True, "root": {"level": "CRITICAL"}}
