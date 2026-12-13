import os

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Create a SUPER_ADMIN account."

    def add_arguments(self, parser):
        parser.add_argument("--email", default=os.environ.get("SUPERADMIN_EMAIL"))
        parser.add_argument("--password", default=os.environ.get("SUPERADMIN_PASSWORD"))
        parser.add_argument("--name", default=os.environ.get("SUPERADMIN_NAME", "Platform Admin"))

    def handle(self, *args, **options):
        email = (options["email"] or "").lower()
        password = options["password"]
        if not email or not password:
            raise CommandError("Provide --email/--password or SUPERADMIN_EMAIL/SUPERADMIN_PASSWORD.")
        if User.objects.filter(email=email).exists():
            raise CommandError(f"An account with {email} already exists.")
        user = User.objects.create_superuser(
            email=email, password=password, full_name=options["name"]
        )
        self.stdout.write(self.style.SUCCESS(f"SUPER_ADMIN created: {user.email}"))
