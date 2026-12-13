"""Celery application for the Astro platform."""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("astro")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Beat entries live in settings.CELERY_BEAT_SCHEDULE (namespace "CELERY"), so
# this module must not overwrite app.conf.beat_schedule.
