from django.conf import settings
from django.core.mail import send_mail


def _send(subject: str, body: str, recipient: str) -> None:
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [recipient], fail_silently=False)


def send_verification_email(user, raw_token: str) -> None:
    link = f"{settings.FRONTEND_URL}/verify-email?token={raw_token}"
    _send(
        "Verify your Ujjain account",
        f"Namaste {user.full_name},\n\n"
        f"Please verify your email address within 24 hours:\n{link}\n\n"
        "If you did not create this account you can ignore this email.",
        user.email,
    )


def send_password_reset_email(user, raw_token: str) -> None:
    link = f"{settings.FRONTEND_URL}/reset-password?token={raw_token}"
    _send(
        "Reset your Ujjain password",
        f"Namaste {user.full_name},\n\n"
        f"Set a new password within 2 hours:\n{link}\n\n"
        "If you did not request this, no action is needed.",
        user.email,
    )


def send_astrologer_invite(user, raw_token: str) -> None:
    link = f"{settings.FRONTEND_URL}/reset-password?token={raw_token}"
    _send(
        "You have been invited to Ujjain",
        f"Namaste {user.full_name},\n\n"
        "The platform administrator created an astrologer account for you. "
        f"Set your password within 2 hours to activate it:\n{link}\n",
        user.email,
    )
