from django.core.management.base import BaseCommand

from core.security.services.canonical_roles import ensure_canonical_roles


class Command(BaseCommand):
    help = "Seed or sync the canonical platform role catalog idempotently."

    def handle(self, *args, **options):
        self.stdout.write("Seeding canonical roles...")
        roles = ensure_canonical_roles()
        for code, role in roles.items():
            count = role.permissions.count()
            protected_flag = " [PROTECTED]" if role.is_protected else ""
            self.stdout.write(
                self.style.SUCCESS(f"Role '{code}' ({role.name}){protected_flag} synced with {count} permissions."),
            )
        self.stdout.write(self.style.SUCCESS("All canonical roles seeded successfully."))
