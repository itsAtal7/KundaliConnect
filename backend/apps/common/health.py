from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse


def healthz(request):
    """Liveness: the process is up."""
    return JsonResponse({"status": "ok"})


def readyz(request):
    """Readiness: database and cache are reachable."""
    checks = {"database": False, "cache": False}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        checks["database"] = True
    except Exception:  # noqa: BLE001 - probe must not raise
        pass
    try:
        cache.set("readyz", "1", timeout=5)
        checks["cache"] = cache.get("readyz") == "1"
    except Exception:  # noqa: BLE001
        pass
    status = 200 if all(checks.values()) else 503
    return JsonResponse({"status": "ok" if status == 200 else "degraded", **checks}, status=status)
