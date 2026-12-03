from celery import shared_task


@shared_task(name="core.systems.tasks.celery_ping_task")
def celery_ping_task() -> str:
    """Broker smoke check. No domain logic."""
    return "pong"
