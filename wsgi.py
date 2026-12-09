"""
Entry point for web hosting (alwaysdata, PythonAnywhere, etc.).

Hosting services look for a WSGI object named "application".
For local use, keep running: python app.py
"""

import os
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_DIR)
os.chdir(PROJECT_DIR)  # so .env is found

from dotenv import load_dotenv

load_dotenv(os.path.join(PROJECT_DIR, ".env"))

from app import app as application  # noqa: E402

app = application  # some hosts look for "app" instead
