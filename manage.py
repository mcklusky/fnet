"""Compatibility launcher for the Django project under backend/."""

from pathlib import Path
import runpy
import sys


BACKEND_DIR = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))
runpy.run_path(str(BACKEND_DIR / "manage.py"), run_name="__main__")
