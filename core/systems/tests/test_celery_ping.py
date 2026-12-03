from core.systems.tasks import celery_ping_task


def test_celery_ping_task_returns_pong():
    assert celery_ping_task() == "pong"
    assert celery_ping_task.apply().result == "pong"
