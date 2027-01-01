import os

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
if not SECRET_KEY:
    raise ValueError("DJANGO_SECRET_KEY is required")
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "backend", "testserver"]
ROOT_URLCONF = "config.urls"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "accounts",
    "desk",
    "rest_framework",
]
AUTH_USER_MODEL = "accounts.User"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": os.getenv("POSTGRES_HOST", "postgres"),
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "OPTIONS": {"connect_timeout": 2},
    }
}
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

INSTALLED_APPS.append("django.contrib.sessions")
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = os.getenv("DESK_HTTPS", "1") == "1"
SESSION_COOKIE_HTTPONLY = True
REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"] = [
    "rest_framework.authentication.SessionAuthentication"
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + name}
    for name in (
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
        "UserAttributeSimilarityValidator",
    )
]
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"
EMAIL_TIMEOUT = 6
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "desk@localhost")
CSRF_TRUSTED_ORIGINS = (
    ["http://localhost:5173", "http://127.0.0.1:5173"]
    if not SESSION_COOKIE_SECURE
    else []
)
AUTHENTICATION_BACKENDS = ["desk.policy.DeskBackend"]
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [REDIS_URL]},
    }
}
CELERY_BROKER_URL = REDIS_URL.rsplit("/", 1)[0] + "/1"
CELERY_TASK_IGNORE_RESULT = True
EMAIL_FILE_PATH = "/tmp/desk-mail"
CELERY_BEAT_SCHEDULE = {"retry-mail": {"task": "desk.tasks.pending", "schedule": 60}}
ACK_SECONDS = int(os.getenv("ACK_SECONDS", "900"))
CELERY_BEAT_SCHEDULE["incident-check"] = {
    "task": "desk.tasks.check_incidents",
    "schedule": 10,
}
CELERY_BEAT_SCHEDULE["sync"] = {"task": "desk.tasks.sync_all", "schedule": 3600}
