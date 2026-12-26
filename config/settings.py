"""Django settings. Every deployment-specific value comes from the environment (.env)."""

from datetime import timedelta
from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

DEBUG = env.bool("DEBUG", default=False)
SECRET_KEY = env(
    "SECRET_KEY",
    default="insecure-dev-key-only-used-when-debug-is-on" if DEBUG else environ.Env.NOTSET,
)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "core",
    "accounts",
    "families",
    "medications",
    "finance",
    "notifications",
    "catalog",
    "pharmacies",
    "reservations",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # admin static files
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Browser origins of the web frontend, e.g. http://localhost:3000
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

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

DATABASES = {"default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_RATES": {"otp": "20/hour"},
    "EXCEPTION_HANDLER": "core.errors.exception_handler",
    # Behind a proxy the client address is the one the proxy appended, not what the client claims.
    "NUM_PROXIES": env.int("NUM_PROXIES", default=None),
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

# Swagger UI at /api/docs/. On by default only in development.
API_DOCS = env.bool("API_DOCS", default=DEBUG)

SPECTACULAR_SETTINGS = {
    "TITLE": "OilaOS API",
    "VERSION": "1.4.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "RoleEnum": "families.models.Member.Role",
        "DoseStatusEnum": "medications.models.DoseLog.Status",
        "StaffRoleEnum": "pharmacies.models.Staff.Role",
        "OrganizationStatusEnum": "pharmacies.models.Organization.Status",
        "ImportStatusEnum": "pharmacies.models.PriceImport.Status",
        "ImportRowStatusEnum": "pharmacies.models.ImportRow.Status",
        "ReservationStatusEnum": "reservations.models.Reservation.Status",
        "ImportSourceEnum": "pharmacies.models.PriceImport.Source",
    },
}

SMS_BACKEND = env("SMS_BACKEND", default="accounts.sms.ConsoleSMSBackend")
# A test server without an SMS provider may opt in: codes then appear in the server log.
ALLOW_CONSOLE_SMS = env.bool("ALLOW_CONSOLE_SMS", default=False)
if not (DEBUG or ALLOW_CONSOLE_SMS) and SMS_BACKEND == "accounts.sms.ConsoleSMSBackend":
    raise ImproperlyConfigured("ConsoleSMSBackend OTP kodlarini logga yozadi: faqat DEBUG uchun.")

# Temporary, while no SMS provider is connected: this code signs in to any non-staff phone number.
OTP_TEST_CODE = env("OTP_TEST_CODE", default="")
if OTP_TEST_CODE and not (len(OTP_TEST_CODE) == 6 and OTP_TEST_CODE.isdigit()):
    raise ImproperlyConfigured("OTP_TEST_CODE 6 ta raqam bo'lishi kerak.")
if OTP_TEST_CODE and SMS_BACKEND != "accounts.sms.ConsoleSMSBackend":
    raise ImproperlyConfigured("SMS ulangan: OTP_TEST_CODE ni o'chiring.")

# FCMPushBackend needs FCM_CREDENTIALS_FILE: the Firebase service account JSON.
PUSH_BACKEND = env("PUSH_BACKEND", default="notifications.push.ConsolePushBackend")
FCM_CREDENTIALS_FILE = env("FCM_CREDENTIALS_FILE", default="")
if PUSH_BACKEND.endswith("FCMPushBackend") and not FCM_CREDENTIALS_FILE:
    raise ImproperlyConfigured("FCMPushBackend uchun FCM_CREDENTIALS_FILE kerak.")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {
        name: {"handlers": ["console"], "level": "INFO"} for name in ("accounts", "notifications")
    },
}

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
