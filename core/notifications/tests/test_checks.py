from django.core.checks import ERROR

from core.notifications.checks import (
    CHECK_ID_DISPATCH,
    CHECK_ID_DISPATCH_ERROR,
    CHECK_ID_EMAIL_CONFIG,
    CHECK_ID_EMAIL_OFF,
    CHECK_ID_REPORT_SECRET,
    CHECK_ID_SMS_CONFIG,
    CHECK_ID_SMS_OFF,
    check_notification_switches,
)


def _ids(messages):
    return {m.id for m in messages}


def _production(settings):
    settings.ENVIRONMENT = "production"
    settings.NOTIFICATION_DISPATCH_ENABLED = True
    settings.NOTIFICATION_EMAIL_ENABLED = True
    settings.MAIL_ENABLED = True
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST = "smtp.example.com"
    settings.DEFAULT_FROM_EMAIL = "App <noreply@example.com>"
    settings.NOTIFICATION_SMS_ENABLED = True
    settings.AFRO_MESSAGE_ACCESS_TOKEN = "token"
    settings.AFRO_MESSAGE_CALLBACK_SECRET = "secret"
    settings.SMS_PROVIDER_URL = ""


def test_silent_outside_deployed_environments(settings):
    settings.ENVIRONMENT = "development"
    settings.NOTIFICATION_DISPATCH_ENABLED = False

    assert check_notification_switches() == []


def test_fully_configured_production_is_silent(settings):
    _production(settings)

    assert check_notification_switches() == []


def test_warns_when_everything_is_off(settings):
    _production(settings)
    settings.ENVIRONMENT = "staging"
    settings.NOTIFICATION_DISPATCH_ENABLED = False
    settings.NOTIFICATION_EMAIL_ENABLED = False
    settings.NOTIFICATION_SMS_ENABLED = False

    assert _ids(check_notification_switches()) == {CHECK_ID_DISPATCH, CHECK_ID_EMAIL_OFF, CHECK_ID_SMS_OFF}


def test_warns_on_localhost_email_defaults(settings):
    _production(settings)
    settings.EMAIL_HOST = "localhost"
    settings.DEFAULT_FROM_EMAIL = "django-template <noreply@localhost>"

    messages = check_notification_switches()

    assert _ids(messages) == {CHECK_ID_EMAIL_CONFIG}
    assert "DEFAULT_FROM_EMAIL" in messages[0].msg
    assert "DJANGO_EMAIL_HOST" in messages[0].msg


def test_warns_when_sms_on_without_provider(settings):
    _production(settings)
    settings.AFRO_MESSAGE_ACCESS_TOKEN = ""

    assert _ids(check_notification_switches()) == {CHECK_ID_SMS_CONFIG}


def test_dispatch_off_is_an_error_in_production(settings):
    _production(settings)
    settings.NOTIFICATION_DISPATCH_ENABLED = False

    [error] = check_notification_switches()

    assert (error.id, error.level) == (CHECK_ID_DISPATCH_ERROR, ERROR)


def test_warns_when_delivery_reports_have_no_secret(settings):
    _production(settings)
    settings.AFRO_MESSAGE_CALLBACK_SECRET = ""

    assert _ids(check_notification_switches()) == {CHECK_ID_REPORT_SECRET}
