import sqlite3
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase, override_settings

from apps.staff.models import User


class BackupTests(TransactionTestCase):
    def test_sqlite_backup_contains_data_and_prunes(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-only check")
        folder = Path(tempfile.mkdtemp())
        User.objects.create(username="ama")
        for name in ("fnet-20200101-000000.sqlite3", "fnet-20200102-000000.sqlite3"):
            (folder / name).write_bytes(b"old")
        with override_settings(BACKUP_DIR=folder):
            call_command("backup_db", keep=2, stdout=StringIO())
        files = sorted(folder.glob("fnet-*"))
        self.assertEqual(len(files), 2)
        self.assertNotIn("fnet-20200101-000000.sqlite3", [f.name for f in files])
        with sqlite3.connect(files[-1]) as db:
            self.assertEqual(db.execute("select username from staff_user").fetchall(), [("ama",)])
