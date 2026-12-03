from django.dispatch import Signal

# Sent once a delivery reaches a final state: sent, failed (no retries left) or
# skipped at enqueue, and again when a delivery report marks a sent SMS
# delivered or undelivered. Keyword argument: ``delivery`` (NotificationDelivery).
# Receivers must not raise; errors are logged and ignored.
delivery_finalized = Signal()
