from celery import shared_task


@shared_task
def notification_dispatch_pending_task():
    from core.notifications.services.dispatch import notification_dispatch_pending

    return notification_dispatch_pending()


@shared_task
def notification_failure_report_task():
    from core.notifications.services.failure_report import notification_failure_report

    return notification_failure_report()
