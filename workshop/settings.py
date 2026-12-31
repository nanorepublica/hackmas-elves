import os
from pathlib import Path

from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)


def read_env_file(path):
    """Load KEY=value lines, without overriding the real environment."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        key, separator, value = line.partition("=")
        if separator and not key.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def local_secret_key(path):
    """Generated on first start, so it never goes in the repo."""
    try:
        with path.open("x") as key_file:
            path.chmod(0o600)
            key_file.write(get_random_secret_key())
    except FileExistsError:
        pass
    return path.read_text()


read_env_file(BASE_DIR / ".env")

SECRET_KEY = local_secret_key(DATA_DIR / "secret_key")
DEBUG = False
ALLOWED_HOSTS = [".sprites.app", "localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = ["https://*.sprites.app"]

INSTALLED_APPS = [
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "workshop",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"
ROOT_URLCONF = "workshop.urls"
WSGI_APPLICATION = "workshop.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "workshop.sqlite3",
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 20},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Europe/London"
USE_TZ = True

STATIC_URL = "static/"
# Serves CSS straight from the app, so there is no collectstatic step.
WHITENOISE_USE_FINDERS = True


def gateway_url(name, default=""):
    return (os.environ.get(name) or default).rstrip("/")


MODEL_BASE_URL = gateway_url("MODEL_BASE_URL")
MODEL_NAME = os.environ.get("MODEL_NAME", "")
# Box and email stay switched off until these are set.
BOX_BASE_URL = gateway_url("BOX_BASE_URL")
BOX_UPLOAD_URL = gateway_url("BOX_UPLOAD_URL", f"{BOX_BASE_URL}/files/content")
MAIL_BASE_URL = gateway_url("MAIL_BASE_URL")
MAIL_INBOX = os.environ.get("MAIL_INBOX", "")
ELVES_FILE = BASE_DIR / "elves.toml"
SEED_FILE = BASE_DIR / "seed" / "gifts.json"
