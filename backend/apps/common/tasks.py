from celery import shared_task


@shared_task(name="common.ping")
def ping() -> str:
    """Smoke task used by the worker health check."""
    return "pong"
