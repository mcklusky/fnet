"""Back up the database to BACKUP_DIR (FNET_BACKUP_DIR) and keep the newest --keep copies.

    python manage.py backup_db            # run daily (cron / Task Scheduler), after Day Close
Copy the backup folder off the server (another disk or cloud storage): a backup on the same machine is not a backup.
"""
import os
import sqlite3
import subprocess

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone


class Command(BaseCommand):
    help = "Back up the FNET database and prune old backups."

    def add_arguments(self, parser):
        parser.add_argument("--keep", type=int, default=int(os.environ.get("FNET_BACKUP_KEEP", "30")))

    def handle(self, *args, keep, **opts):
        folder = settings.BACKUP_DIR
        folder.mkdir(parents=True, exist_ok=True)
        stamp = timezone.localtime().strftime("%Y%m%d-%H%M%S")
        db = settings.DATABASES["default"]
        if connection.vendor == "sqlite":
            target = folder / f"fnet-{stamp}.sqlite3"
            connection.ensure_connection()
            with sqlite3.connect(target) as dest:
                connection.connection.backup(dest)  # consistent copy even while the app is writing
        elif connection.vendor == "postgresql":
            target = folder / f"fnet-{stamp}.dump"
            env = {**os.environ, "PGPASSWORD": db.get("PASSWORD") or ""}
            cmd = ["pg_dump", "-Fc", "-h", db.get("HOST") or "localhost", "-p", str(db.get("PORT") or 5432),
                   "-U", db["USER"], "-f", str(target), db["NAME"]]
            try:
                subprocess.run(cmd, env=env, check=True, capture_output=True, text=True)
            except FileNotFoundError:
                raise CommandError("pg_dump is not installed on this machine.")
            except subprocess.CalledProcessError as e:
                target.unlink(missing_ok=True)
                raise CommandError(f"pg_dump failed: {e.stderr.strip()[:300]}")
        else:
            raise CommandError(f"No backup method for {connection.vendor}.")
        if not target.exists() or target.stat().st_size == 0:
            raise CommandError("Backup file is empty. Check the database connection.")
        old = sorted(folder.glob("fnet-*.*"), reverse=True)[max(keep, 1):]
        for f in old:
            f.unlink()
        self.stdout.write(self.style.SUCCESS(f"Backup saved: {target} ({target.stat().st_size:,} bytes). "
                                             f"Removed {len(old)} old backup(s)."))
