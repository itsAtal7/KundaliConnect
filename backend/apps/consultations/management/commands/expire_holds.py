from django.core.management.base import BaseCommand

from apps.consultations.services import expire_pending_holds


class Command(BaseCommand):
    help = "Cancel unpaid consultation bookings whose hold window has passed."

    def handle(self, *args, **options):
        count = expire_pending_holds()
        self.stdout.write(self.style.SUCCESS(f"Released {count} expired hold(s)."))
