"""
Inspect the active Django mailer and optionally send a test email.

Safe by default: reports configuration without sending anything and never
prints secrets (API keys, passwords). Pass --recipient to send a real test
message through the configured provider.
"""

import os
import smtplib

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils.module_loading import import_string


def _sanitize(text, *secrets):
    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    return text


class Command(BaseCommand):
    help = "Show the active email backend configuration and optionally send a test email."

    def add_arguments(self, parser):
        parser.add_argument(
            "--recipient",
            help="Email address to send a test message to (real send via the active provider).",
        )
        parser.add_argument(
            "--subject",
            default="TicketFlow email configuration test",
            help="Subject line for the test email.",
        )

    def handle(self, *args, **options):
        config = settings.MAILERS.get("default", {})
        backend_path = config.get("BACKEND", "")
        options_cfg = config.get("OPTIONS", {})

        self.stdout.write("Email configuration check")
        self.stdout.write("-" * 40)
        self.stdout.write(f"MAILERS['default']['BACKEND']: {backend_path}")

        try:
            backend_class = import_string(backend_path)
            self.stdout.write(f"Backend class: {backend_class.__module__}.{backend_class.__name__}")
        except (ImportError, AttributeError) as exc:
            raise CommandError(f"Cannot import mail backend {backend_path!r}: {exc}")

        is_console = "console" in backend_path
        is_smtp = "smtp" in backend_path

        if is_smtp:
            self.stdout.write(f"SMTP host: {options_cfg.get('host')}")
            self.stdout.write(f"SMTP port: {options_cfg.get('port')}")
            self.stdout.write(f"SMTP username: {options_cfg.get('username')}")
            self.stdout.write(f"SMTP use_tls: {options_cfg.get('use_tls')}")
            self.stdout.write(f"SMTP timeout: {options_cfg.get('timeout')}")
            self.stdout.write(
                f"SENDGRID_API_KEY present: {'yes' if os.getenv('SENDGRID_API_KEY', '').strip() else 'no'}"
            )
        elif is_console:
            self.stdout.write(self.style.WARNING("Console backend active: emails are printed, not delivered."))
        else:
            self.stdout.write(self.style.WARNING(f"Unrecognized backend: {backend_path}"))

        self.stdout.write(f"DEFAULT_FROM_EMAIL: {settings.DEFAULT_FROM_EMAIL}")
        if "example.com" in settings.DEFAULT_FROM_EMAIL:
            self.stdout.write(
                self.style.WARNING(
                    "WARNING: DEFAULT_FROM_EMAIL uses example.com — SendGrid will reject "
                    "unverified sender identities. Set a verified sender."
                )
            )

        # Instantiate the real connection to prove the config loads (no send).
        from django.core import mail

        connection = mail.mailers["default"]
        self.stdout.write(f"Active mailer connection: {type(connection).__module__}.{type(connection).__name__}")
        self.stdout.write("-" * 40)

        recipient = options["recipient"]
        if not recipient:
            self.stdout.write("No --recipient given; configuration check only (nothing sent).")
            return

        self._send_test(recipient, options["subject"])

    def _send_test(self, recipient, subject):
        from django.core import mail
        from django.core.mail import EmailMessage

        secrets = [
            os.getenv("SENDGRID_API_KEY", ""),
            os.getenv("EMAIL_HOST_PASSWORD", ""),
        ]
        body = (
            "This is a configuration test from TicketFlow.\n\n"
            "Provider acceptance of this message does not guarantee inbox delivery; "
            "check the recipient's spam folder and your SendGrid activity feed."
        )
        msg = EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [recipient])
        self.stdout.write(f"Sending test email to {recipient} via {type(mail.mailers['default']).__name__}...")
        try:
            sent = msg.send()
        except smtplib.SMTPResponseException as exc:
            detail = _sanitize(str(exc.smtp_error or exc), *secrets)
            raise CommandError(
                f"Provider rejected the message (SMTP {exc.smtp_code}): {detail}. "
                "Check DEFAULT_FROM_EMAIL is a SendGrid-verified sender."
            )
        except Exception as exc:
            raise CommandError(f"Send failed: {_sanitize(str(exc), *secrets)}")

        if sent == 1:
            self.stdout.write(
                self.style.SUCCESS(
                    "SendGrid/SMTP accepted the message (provider returned success). "
                    "This confirms acceptance only — not inbox delivery."
                )
            )
        else:
            raise CommandError(f"Mailer reported {sent} sent message(s); expected 1.")
