"""Scheduled Panchang work, so visitors never wait for a cold calculation."""
from celery import shared_task
from datetime import timedelta

from django.utils import timezone


@shared_task(name="panchang.precompute")
def precompute(days: int = 3, city_slugs: list[str] | None = None):
    from .models import PanchangCity, PanchangTradition
    from .services import core_day

    tradition = (
        PanchangTradition.objects.filter(is_active=True, is_default=True).first()
    )
    ayanamsa = tradition.ayanamsa if tradition else "LAHIRI"
    month_system = tradition.month_system if tradition else "PURNIMANTA"
    cities = PanchangCity.objects.filter(is_active=True)
    if city_slugs:
        cities = cities.filter(slug__in=city_slugs)
    today = timezone.localdate()
    computed = 0
    for city in cities:
        for offset in range(days + 1):
            core_day(city, today + timedelta(days=offset), ayanamsa, month_system)
            computed += 1
    return computed
