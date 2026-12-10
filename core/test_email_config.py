"""
Tests for the Django 6.1 MAILERS email configuration.

These tests verify the *configuration* only — they never send email.

Note: Django's test runner replaces settings.MAILERS with the locmem backend,
so the configured values are read from the settings module itself rather than
django.conf.settings.
"""

import os

import pytest
from django.core import mail
from django.utils.module_loading import import_string

from config import test_settings as configured


def _mailers_config():
    return configured.MAILERS["default"]


def test_mailers_default_backend_is_importable():
    backend_path = _mailers_config()["BACKEND"]
    assert backend_path, "MAILERS['default']['BACKEND'] must be set"
    import_string(backend_path)  # raises if the path is invalid


def test_active_mailer_is_not_console_when_sendgrid_key_present():
    """With SENDGRID_API_KEY set, production must not fall back to console."""
    if not os.getenv("SENDGRID_API_KEY", "").strip():
        pytest.skip("SENDGRID_API_KEY not set in this environment")

    backend_path = _mailers_config()["BACKEND"]
    assert "smtp" in backend_path
    assert "console" not in backend_path


def test_sendgrid_options_when_key_present():
    if not os.getenv("SENDGRID_API_KEY", "").strip():
        pytest.skip("SENDGRID_API_KEY not set in this environment")

    options = _mailers_config().get("OPTIONS", {})
    assert options["host"] == "smtp.sendgrid.net"
    assert options["port"] == 587
    assert options["username"] == "apikey"
    assert options["use_tls"] is True
    # The API key must come from the environment, never be hardcoded.
    assert options["password"] == os.getenv("SENDGRID_API_KEY", "").strip()


def test_mailer_options_contain_no_unknown_keys():
    """OPTIONS must only contain kwargs the SMTP backend accepts."""
    backend_path = _mailers_config()["BACKEND"]
    if "smtp" not in backend_path:
        pytest.skip("SMTP backend not active")
    allowed = {
        "host", "port", "username", "password", "use_tls", "use_ssl",
        "timeout", "fail_silently", "ssl_keyfile", "ssl_certfile",
    }
    options = _mailers_config().get("OPTIONS", {})
    assert set(options) <= allowed


def test_default_mailer_connection_instantiates():
    """The active mailer must produce a working backend instance."""
    connection = mail.mailers["default"]
    assert connection is not None
    assert hasattr(connection, "send_messages")


def test_from_email_is_configured():
    assert configured.DEFAULT_FROM_EMAIL
    # example.com is never a valid SendGrid sender identity.
    if os.getenv("SENDGRID_API_KEY", "").strip():
        assert "example.com" not in configured.DEFAULT_FROM_EMAIL
