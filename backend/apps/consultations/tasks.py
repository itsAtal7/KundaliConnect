from celery import shared_task


@shared_task(name="consultations.expire_pending_holds")
def expire_pending_holds_task() -> int:
    from .services import expire_pending_holds

    return expire_pending_holds()
