from django.core.management.base import BaseCommand

from core.notifications.services import notification_templates_seed


class Command(BaseCommand):
    help = "Create the shipped notification templates that are missing. Never overwrites existing ones."

    def handle(self, *args, **options):
        created = notification_templates_seed()
        self.stdout.write(self.style.SUCCESS(f"{created} notification templates created."))
