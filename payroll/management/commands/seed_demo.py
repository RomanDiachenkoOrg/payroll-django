from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import transaction

from payroll.seed import load_demo_data


class Command(BaseCommand):
    help = "Load demo departments, employees, timesheets and pay runs into an empty database."

    def handle(self, *args, **options):
        with transaction.atomic():
            loaded = load_demo_data(apps)
        if loaded:
            self.stdout.write(self.style.SUCCESS("Demo data loaded."))
        else:
            self.stdout.write("Database already contains data - nothing to do.")
