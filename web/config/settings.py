import os
from pathlib import Path, PureWindowsPath
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parent.parent
# Never load the repository .env: it belongs to the running trading process.
load_dotenv(BASE_DIR / ".env")
BACKGROUND_BROKER_URL = os.environ.get("WEB_CELERY_BROKER_URL", "")
# Management subprocesses inherit the web environment. The interpreter uses
# its Django setting directly so account workers do not inherit this credential.
SIGNAL_FALLBACK_API_KEY = os.environ.pop("OPENAI_API_KEY", "")
SIGNAL_FALLBACK_MODE = os.environ.get("WEB_SIGNAL_FALLBACK_MODE", "off")
SIGNAL_FALLBACK_MODEL = os.environ.get("WEB_SIGNAL_FALLBACK_MODEL", "gpt-6-luna")
SIGNAL_FALLBACK_DEMO_ACCOUNTS = frozenset(os.environ.get("WEB_SIGNAL_FALLBACK_DEMO_ACCOUNTS", "").split(",")) - {""}
SIGNAL_FALLBACK_ACCOUNTS = frozenset(
    account.strip() for account in os.environ.get("WEB_SIGNAL_FALLBACK_ACCOUNTS", "").split(",") if account.strip()
)
if SIGNAL_FALLBACK_MODE in {"execute", "demo"}:
    import sys
    sys.path.insert(0, str(BASE_DIR.parent / "src"))
EXN_API_BASE_URL = os.environ.get('EXN_API_BASE_URL', '')
EXN_API_KEY = os.environ.get('EXN_API_KEY', '')
EXN_PRIVATE_KEY = os.environ.get('EXN_PRIVATE_KEY', '')
SECRET_KEY = os.environ.get("WEB_SECRET_KEY", "")
if len(SECRET_KEY) < 32 or SECRET_KEY.startswith("replace-"):
    raise ImproperlyConfigured("Set WEB_SECRET_KEY (at least 32 random characters) in web/.env")
DEBUG = os.environ.get("WEB_DEBUG", "0") == "1"
META_PIXEL_ID = os.environ.get("WEB_META_PIXEL_ID", "").strip()
# The local Compose installer selects the Windows development checkout only.
# Never use a recent test-worker heartbeat to change a production scheduler.
if os.environ.get("WEB_LOCAL_COMPOSE") == "1" and not DEBUG:
    raise ImproperlyConfigured("Local Compose requires a development web/.env with WEB_DEBUG=1.")
LOCAL_COMPOSE = os.environ.get("WEB_LOCAL_COMPOSE") == "1" or (
    DEBUG and os.name == "nt" and os.environ.get("WEB_DB_NAME") == "product_platform"
    and os.environ.get("WEB_DB_HOST") in ("localhost", "127.0.0.1", "::1")
    and (BASE_DIR.parent / "deploy/local/broker.env").is_file()
)
LOCAL_COMPOSE_CONTAINER = LOCAL_COMPOSE and os.name != "nt"
ALLOWED_HOSTS = os.environ.get("WEB_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
# Display-only references for the owner guide. These never set a network endpoint.
GUIDE_LINUX_IP = os.environ.get("WEB_GUIDE_LINUX_IP", "").strip()
GUIDE_LINUX_HOST = os.environ.get("WEB_GUIDE_LINUX_HOST", "").strip()
GUIDE_LINUX_HOST_KEY = os.environ.get("WEB_GUIDE_LINUX_HOST_KEY", "").strip()
GUIDE_WINDOWS_IP = os.environ.get("WEB_GUIDE_WINDOWS_IP", "").strip()
GUIDE_WINDOWS_HOST = os.environ.get("WEB_GUIDE_WINDOWS_HOST", "").strip()
GUIDE_WINDOWS_THUMBPRINT = os.environ.get("WEB_GUIDE_WINDOWS_THUMBPRINT", "").strip()
LOCAL_NGROK_HOST = os.environ.get("WEB_LOCAL_NGROK_HOST", "").strip().lower()
# Private request metadata set by our local-agent middleware. HTTP request
# headers enter Django with an HTTP_ prefix and cannot set this key.
SECURE_PROXY_SSL_HEADER = ("tradehum.ngrok_proto", "https")
INSTALLED_APPS = [
    "config.apps.RootAdminConfig", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "accounts", "trading", "billing", "reporting", "operations", "portal", "worker_gateway", "team", "marketing",
]
MIDDLEWARE = [
    "config.local_tunnel.LocalTunnelMiddleware",
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware",
    "team.access.TeamBoundary",
    "marketing.tracking.Attribution",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request", "portal.navigation.panel_navigation",
              "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages",
              "marketing.pixel.preferences"]}}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ['accounts.backends.EmailBackend','django.contrib.auth.backends.ModelBackend']
ACCOUNT_FINGERPRINT_KEY = os.environ.get("WEB_ACCOUNT_FINGERPRINT_KEY", "")
# Private local-node executable snapshots; no customer credentials are accepted.
_mt5_root = PureWindowsPath(os.environ.get('WEB_MT5_INSTALL_ROOT', r'E:\Software\MetaTrader5 Apps'))
if not _mt5_root.is_absolute() or not _mt5_root.drive.endswith(':') or not _mt5_root.name or '..' in _mt5_root.parts:
    raise ImproperlyConfigured('WEB_MT5_INSTALL_ROOT must be an absolute folder on a local Windows drive.')
MT5_INSTALL_ROOT = Path(str(_mt5_root))
MT5_AUTO_UPDATE_ACCOUNTS = frozenset(entry.strip().lower() for entry in
    os.environ.get('WEB_MT5_AUTO_UPDATE_ACCOUNTS', '').split(',') if entry.strip())
PROVISIONING_ROOT = MT5_INSTALL_ROOT / 'SignalDesk'
LOCAL_MT5_NODE = os.environ.get('WEB_LOCAL_MT5_NODE', 'local-pc')
ACCOUNT_RUNTIME_ROOT = Path(os.environ.get('WEB_ACCOUNT_RUNTIME_ROOT', BASE_DIR.parent/'data/product_platform/account_runtime'))
MFA_ENCRYPTION_KEY = os.environ.get("WEB_MFA_ENCRYPTION_KEY", "")
# Legacy setting name retained for deployment compatibility. MFA now protects
# both owner and customer sessions; production cannot disable it.
REQUIRE_ROOT_MFA = not DEBUG or os.environ.get("WEB_REQUIRE_ROOT_MFA", "1") == "1"
REQUIRE_VERIFIED_EMAIL = not DEBUG or os.environ.get("WEB_REQUIRE_VERIFIED_EMAIL", "1") == "1"
IDENTITY_EMAIL_ENABLED = os.environ.get("WEB_IDENTITY_EMAIL_ENABLED", "0") == "1"
IDENTITY_PUBLIC_URL = os.environ.get("WEB_IDENTITY_PUBLIC_URL", "").strip()
PUBLIC_WEB_URL = os.environ.get("WEB_PUBLIC_URL", "http://127.0.0.1:8000")
CRYPTO_PROVIDER = os.environ.get('WEB_CRYPTO_PROVIDER', 'nowpayments')
NOWPAYMENTS_ENABLED = os.environ.get('WEB_NOWPAYMENTS_ENABLED', '0') == '1'
NOWPAYMENTS_ENVIRONMENT = os.environ.get('WEB_NOWPAYMENTS_ENVIRONMENT', 'sandbox')
NOWPAYMENTS_PUBLIC_URL = os.environ.get('WEB_NOWPAYMENTS_PUBLIC_URL', '').strip()
NOWPAYMENTS_API_KEY = os.environ.get('WEB_NOWPAYMENTS_API_KEY', '')
NOWPAYMENTS_IPN_SECRET = os.environ.get('WEB_NOWPAYMENTS_IPN_SECRET', '')
BILLING_EMAIL_ENABLED = os.environ.get('WEB_BILLING_EMAIL_ENABLED', '0') == '1'
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": os.environ.get("WEB_EMAIL_HOST", ""),
            "port": int(os.environ.get("WEB_EMAIL_PORT", "587")),
            "username": os.environ.get("WEB_EMAIL_USER", ""),
            "password": os.environ.get("WEB_EMAIL_PASSWORD", ""),
            "use_tls": os.environ.get("WEB_EMAIL_USE_TLS", "1") == "1",
            "timeout": 5,
        },
    }
}
CAPACITY_TELEGRAM_BOT_TOKEN = os.environ.get('WEB_CAPACITY_TELEGRAM_BOT_TOKEN', '').strip()
TELEGRAM_CHANNEL_BOT_TOKEN = os.environ.pop('WEB_TELEGRAM_CHANNEL_BOT_TOKEN', '').strip()
DEFAULT_FROM_EMAIL = os.environ.get("WEB_FROM_EMAIL", "noreply@example.invalid")
PASSWORD_RESET_TIMEOUT = 1800
# Django admin uses HTML form posts: suppressing same-origin referrers can
# produce Origin:null and fail CSRF. Identity links redirect to a clean URL
# before any HTML is rendered; their tokens stay in the server-side session.
SECURE_REFERRER_POLICY = "same-origin"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.environ.get("WEB_DB_NAME", "product_platform"),
    "USER": os.environ.get("WEB_DB_USER", "product_app"),
    "PASSWORD": os.environ.get("WEB_DB_PASSWORD", ""),
    "HOST": os.environ.get("WEB_DB_HOST", "127.0.0.1"),
    "PORT": os.environ.get("WEB_DB_PORT", "5432"),
    "CONN_MAX_AGE": 0,
    "OPTIONS": {"connect_timeout": 5},
    "TEST": {"NAME": os.environ.get("WEB_TEST_DB_NAME", "test_product_platform")},
}}
if not DATABASES["default"]["TEST"]["NAME"].startswith("test_") or DATABASES["default"]["TEST"]["NAME"] == DATABASES["default"]["NAME"]:
    raise ImproperlyConfigured("WEB_TEST_DB_NAME must start with test_ and differ from the application database")
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# The Linux service can write to data/ and Docker persists it across rebuilds.
# Never mount private uploads as public static files.
MEDIA_ROOT = BASE_DIR.parent / "data" / "media"
MEDIA_URL = "/media/"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"file_permissions_mode": 0o600, "directory_permissions_mode": 0o700},
    },
    # Keep collectstatic readable by the service when deployments run as root.
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_TRUSTED_ORIGINS = [v for v in os.environ.get("WEB_CSRF_TRUSTED_ORIGINS", "").split(",") if v]
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 0 if DEBUG else 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_AGE = 28800
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
LOGIN_URL = "/admin/login/"
DATA_UPLOAD_MAX_MEMORY_SIZE = 65536
WORKER_GATEWAY_ENABLED = os.environ.get("WEB_WORKER_GATEWAY_ENABLED", "0") == "1"
NATIVE_GRANTS_ENABLED = os.environ.get("WEB_NATIVE_GRANTS_ENABLED", "0") == "1"
LIVE_SIGNALS_ENABLED = os.environ.get("WEB_LIVE_SIGNALS_ENABLED", "0") == "1"
WORKER_ENCRYPTION_KEY = os.environ.get("WEB_WORKER_ENCRYPTION_KEY", "")
REMOTE_WORKER_ORIGIN = os.environ.get("WEB_REMOTE_WORKER_ORIGIN", "").rstrip("/")
WORKER_RELEASE_DIR = os.environ.get("WEB_WORKER_RELEASE_DIR", "")
WORKER_REFERENCE_HOST = os.environ.get("WEB_WORKER_REFERENCE_HOST", "").strip()
WORKER_RELEASE_CA = os.environ.get("WEB_WORKER_RELEASE_CA", "")
WORKER_CA_FILE = os.environ.get("WEB_WORKER_CA_FILE", "")
WORKER_ALLOWED_HOSTS = os.environ.get("WEB_WORKER_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
WORKER_ALLOW_LOOPBACK_HTTP = DEBUG and os.environ.get("WEB_WORKER_ALLOW_LOOPBACK_HTTP", "0") == "1"

# Optional host setting; never accept a terminal path from a browser request.
OWNER_DEMO_TERMINAL = os.environ.get('WEB_OWNER_DEMO_TERMINAL', '')
