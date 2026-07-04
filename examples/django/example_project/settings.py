from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-human-gate-example")
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
ROOT_URLCONF = "example_project.urls"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "example_app",
]

MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

HUMANGATE_API_BASE_URL = os.getenv("HUMANGATE_API_BASE_URL", "http://localhost:8000")
HUMANGATE_SITE_KEY = os.getenv("HUMANGATE_SITE_KEY", "site_xxx")
HUMANGATE_SECRET_KEY = os.getenv("HUMANGATE_SECRET_KEY", "secret_xxx")
HUMANGATE_DOMAIN = os.getenv("HUMANGATE_DOMAIN", "localhost")
HUMANGATE_FAIL_OPEN = False
