import os
from urllib.parse import urlsplit
from pathlib import Path

from sqlalchemy.engine import make_url


SECRET_KEY = os.environ.get("SECRET_KEY", "")
if len(SECRET_KEY) < 32 or SECRET_KEY.startswith("REPLACE_"):
    raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters.")

LOCAL = os.environ.get("APP_ENV") == "local"
database_url = os.environ.get("MYSQL_URL", "")
if not database_url:
    raise RuntimeError("Set MYSQL_URL before starting the application.")
url = make_url(database_url)
if url.drivername not in {"mysql", "mysql+pymysql"}:
    raise RuntimeError("MYSQL_URL must use MySQL.")
SQLALCHEMY_DATABASE_URI = url.set(drivername="mysql+pymysql")
SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280}
MYSQL_TLS_MODE = os.environ.get("MYSQL_TLS_MODE", "verify")
RAILWAY_PRIVATE = not LOCAL and MYSQL_TLS_MODE == "railway-private"
if RAILWAY_PRIVATE:
    if not (url.host or "").lower().endswith(".railway.internal"):
        raise RuntimeError("railway-private requires a private Railway MySQL hostname.")
elif not LOCAL:
    if MYSQL_TLS_MODE != "verify":
        raise RuntimeError("MYSQL_TLS_MODE must be verify or railway-private.")
    ca_file = os.environ.get("MYSQL_SSL_CA")
    if not ca_file:
        raise RuntimeError("Set MYSQL_SSL_CA to the MySQL CA certificate path.")
    SQLALCHEMY_ENGINE_OPTIONS["connect_args"] = {
        "ssl_ca": ca_file, "ssl_verify_cert": True, "ssl_verify_identity": True
    }

SESSION_COOKIE_SECURE = not LOCAL
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
PERMANENT_SESSION_LIFETIME = 3600
MAX_CONTENT_LENGTH = 12 * 1024 * 1024
MAX_FORM_MEMORY_SIZE = 256 * 1024
MAX_FORM_PARTS = 30
TRUSTED_HOSTS = os.environ.get("TRUSTED_HOSTS", "localhost,127.0.0.1").split(",")
UPLOAD_ROOT = Path(os.environ.get("UPLOAD_ROOT", Path(__file__).parent / "uploads")).resolve()
if UPLOAD_ROOT.is_relative_to(Path(__file__).resolve().parents[1] / "elec" / "static"):
    raise RuntimeError("UPLOAD_ROOT must be outside the static directory.")
RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://" if LOCAL else "")
if not LOCAL and not RATELIMIT_STORAGE_URI.startswith(("redis://", "rediss://")):
    raise RuntimeError("Set RATELIMIT_STORAGE_URI to a shared Redis URL.")
if RAILWAY_PRIVATE:
    if not (urlsplit(RATELIMIT_STORAGE_URI).hostname or "").endswith(".railway.internal"):
        raise RuntimeError("railway-private requires a private Railway Redis hostname.")
if not LOCAL:
    RATELIMIT_STORAGE_OPTIONS = {"socket_connect_timeout": 2, "socket_timeout": 2}
