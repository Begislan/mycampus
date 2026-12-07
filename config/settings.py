import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


DEBUG = True
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-change-me-in-production")
if not DEBUG and SECRET_KEY == "dev-only-change-me-in-production":
    raise RuntimeError("Задайте переменную окружения DJANGO_SECRET_KEY для работы без DEBUG.")

ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "*" if DEBUG else "").split(",") if h]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    'accounts.apps.AccountsConfig',
    "boards.apps.BoardsConfig",
    'core.apps.CoreConfig',
    'meetings.apps.MeetingsConfig',
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("DJANGO_DB_PATH", BASE_DIR / "db.sqlite3"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

LANGUAGE_CODE = "ru"
TIME_ZONE = "Asia/Bishkek"
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / "staticfiles"

# Public URL prefix used to access uploaded files in the browser
MEDIA_URL = "media/"

# Local directory where Django saves uploaded files
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

# Участник остаётся «тем же» на доске 30 дней, пока не очистит cookie
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# За nginx/Caddy/хостингом: чтобы QR-код и ссылки строились с https и правильным доменом
if os.environ.get("DJANGO_BEHIND_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True

# ngrok для разработки: в режиме DEBUG доверяем адресам ngrok и учитываем, что снаружи сайт открыт по https.
# В боевом режиме (DJANGO_DEBUG=0) этого нет: там задайте DJANGO_CSRF_TRUSTED_ORIGINS и DJANGO_BEHIND_PROXY=1.
if DEBUG:
    CSRF_TRUSTED_ORIGINS += [
        "https://*.ngrok-free.app",
        "https://*.ngrok-free.dev",
        "https://*.ngrok.app",
        "https://*.ngrok.io",
        'https://men-entertainment-pct-superb.trycloudflare.com/',
        "https://*.trycloudflare.com",
    ]
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https",)
    USE_X_FORWARDED_HOST = True

AUTH_USER_MODEL = "accounts.CustomUser"

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "/"          # Киргенден кийинки баракча
LOGOUT_REDIRECT_URL = "/"  # Чыккандан кийинки баракча

JITSI_DOMAIN = os.environ.get("JITSI_DOMAIN", "meet.jit.si")

# --- Видеосвязь -------------------------------------------------------------
# Свой Jitsi-сервер (рекомендуется) или публичный meet.jit.si для проверки.
JITSI_DOMAIN = os.environ.get("JITSI_DOMAIN", "meet.jit.si")
# Секрет для серверной записи (Jibri) — см. README.
RECORDING_UPLOAD_TOKEN = os.environ.get("RECORDING_UPLOAD_TOKEN", "")
# Сколько секунд без сигнала считать, что человек вышел.
PRESENCE_TIMEOUT = 75

EMAIL_BACKEND = os.environ.get("DJANGO_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "meetings@company.local")

# --- Запись -> MP4 ----------------------------------------------------------
# Путь к ffmpeg (нужен, чтобы превращать запись браузера в MP4: H.264 + AAC).
FFMPEG_BIN = os.environ.get("FFMPEG_BIN", "ffmpeg")
# Удалять ли исходный .webm после успешной конвертации.
RECORDING_DELETE_SOURCE = os.environ.get("RECORDING_DELETE_SOURCE", "1") == "1"

