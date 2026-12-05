import time

from django.core.management.base import BaseCommand

from apps.notifications.services import send_pending


class Command(BaseCommand):
    help = "Send queued SMS through Brevo. Use --loop to keep running as a worker."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="Keep running; check every 15 seconds")

    def handle(self, *args, **opts):
        # shortcut: a simple polling worker for one office; move to Celery/Redis when there are several servers
        while True:
            sent, failed = send_pending()
            if sent or failed:
                self.stdout.write(f"SMS sent: {sent}, failed: {failed}")
            if not opts["loop"]:
                break
            time.sleep(15)
