from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.dashboard.tracker_import import import_tracker


class Command(BaseCommand):
    help = "Import officer daily collection totals from the S&L Daily Tracker workbook (.xlsx). Safe to re-run."

    def add_arguments(self, parser):
        parser.add_argument("path")

    def handle(self, *args, path, **opts):
        if not Path(path).is_file():
            raise CommandError(f"File not found: {path}")
        result = import_tracker(path)
        self.stdout.write(self.style.SUCCESS(f"Imported {result['created']} new and {result['updated']} updated daily totals."))
        if result["unmatched"]:
            self.stdout.write(self.style.WARNING("Not linked to a staff login: " + ", ".join(result["unmatched"])))
