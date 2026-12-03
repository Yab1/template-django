from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone

from core.notifications.constants import (
    CHANNEL_IN_APP,
    CHANNEL_SMS,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_SENDING,
    STATUS_SENT,
)
from core.notifications.models import NotificationAttempt, NotificationDelivery
from core.notifications.services import dispatch as dispatch_module
from core.notifications.services.dispatch import notification_dispatch_pending
from core.users.models import User


class RecordingSender:
    def __init__(self, *, fail_for: set[str] | None = None, ref: str = "msg-1"):
        self.sent: list[str] = []
        self.in_transaction: list[bool] = []
        self.fail_for = fail_for or set()
        self.ref = ref

    def send(self, *, outbound):
        self.in_transaction.append(connection.in_atomic_block)
        if outbound.body in self.fail_for:
            raise RuntimeError("provider down")
        self.sent.append(outbound.body)
        return self.ref


def _user(n: int) -> User:
    return User.objects.create_user(
        username=f"dispatch_user_{n}",
        email=f"dispatch{n}@example.com",
        password="NotAWeakPassw0rd!",
        phone_number=251911100000 + n,
    )


def _row(user, *, channel=CHANNEL_SMS, body="hello", **extra) -> NotificationDelivery:
    fields = {
        "user": user,
        "channel": channel,
        "category": "transactional",
        "destination": str(user.phone_number),
        "subject": "",
        "body": body,
        "status": STATUS_PENDING,
        "next_attempt_at": timezone.now() - timedelta(seconds=1),
    }
    fields.update(extra)
    return NotificationDelivery.objects.create(**fields)


@pytest.fixture
def senders(settings, monkeypatch):
    settings.NOTIFICATION_DISPATCH_ENABLED = True
    sms = RecordingSender()
    in_app = RecordingSender(ref="")
    monkeypatch.setattr(dispatch_module, "channel_senders", lambda: {CHANNEL_SMS: sms, CHANNEL_IN_APP: in_app})
    return sms


@pytest.mark.django_db
class DispatchTests:
    def test_sends_and_records_provider_ref(self, senders):
        row = _row(_user(1))

        assert notification_dispatch_pending() == 1

        row.refresh_from_db()
        assert row.status == STATUS_SENT
        assert row.provider_ref == "msg-1"
        assert row.attempts == 1
        assert row.locked_until is None
        assert NotificationAttempt.objects.filter(delivery=row, status=STATUS_SENT).count() == 1

    def test_failure_after_send_does_not_resend_earlier_rows(self, senders, monkeypatch):
        """A crash after one row (here the realtime push) must not undo rows already sent."""
        user = _user(2)
        sms_a = _row(user, body="sms-a")
        _row(user, channel=CHANNEL_IN_APP, body="inbox", destination="")
        sms_b = _row(user, body="sms-b")

        def boom(_row):
            raise RuntimeError("realtime down")

        monkeypatch.setattr(dispatch_module, "_push_in_app", boom)

        notification_dispatch_pending()
        notification_dispatch_pending()

        assert sorted(senders.sent) == ["sms-a", "sms-b"]
        sms_a.refresh_from_db()
        sms_b.refresh_from_db()
        assert sms_a.status == STATUS_SENT
        assert sms_b.status == STATUS_SENT

    def test_provider_error_schedules_retry(self, senders):
        senders.fail_for = {"bad"}
        row = _row(_user(3), body="bad")

        notification_dispatch_pending()

        row.refresh_from_db()
        assert row.status == STATUS_PENDING
        assert row.attempts == 1
        assert "provider down" in row.last_error
        assert row.next_attempt_at > timezone.now()
        assert row.locked_until is None

    def test_provider_error_on_last_attempt_fails(self, senders):
        senders.fail_for = {"bad"}
        row = _row(_user(4), body="bad", attempts=4, max_attempts=5)

        notification_dispatch_pending()

        row.refresh_from_db()
        assert row.status == STATUS_FAILED
        assert row.next_attempt_at is None

    def test_disabled_channel_fails_without_retry(self, settings, monkeypatch):
        settings.NOTIFICATION_DISPATCH_ENABLED = True
        monkeypatch.setattr(dispatch_module, "channel_senders", dict)
        row = _row(_user(5))

        notification_dispatch_pending()

        row.refresh_from_db()
        assert row.status == STATUS_FAILED
        assert row.last_error == "channel disabled"

    def test_reclaims_stale_sending_row_only(self, senders):
        user = _user(6)
        stale = _row(
            user,
            body="stale",
            status=STATUS_SENDING,
            locked_until=timezone.now() - timedelta(seconds=5),
        )
        fresh = _row(
            user,
            body="fresh",
            status=STATUS_SENDING,
            locked_until=timezone.now() + timedelta(minutes=5),
        )
        unlocked = _row(user, body="unlocked", status=STATUS_SENDING, locked_until=None)
        NotificationDelivery.objects.filter(pk=unlocked.pk).update(updated_at=timezone.now() - timedelta(hours=1))

        notification_dispatch_pending()

        assert sorted(senders.sent) == ["stale", "unlocked"]
        stale.refresh_from_db()
        fresh.refresh_from_db()
        unlocked.refresh_from_db()
        assert stale.status == STATUS_SENT
        assert unlocked.status == STATUS_SENT
        assert fresh.status == STATUS_SENDING

    def test_disabled_dispatch_does_nothing(self, settings, senders):
        settings.NOTIFICATION_DISPATCH_ENABLED = False
        row = _row(_user(7))

        assert notification_dispatch_pending() == 0
        row.refresh_from_db()
        assert row.status == STATUS_PENDING


@pytest.mark.django_db(transaction=True)
def test_provider_is_called_outside_a_transaction(senders):
    _row(_user(8))

    notification_dispatch_pending()

    assert senders.in_transaction == [False]
