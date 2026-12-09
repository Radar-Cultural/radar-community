import os
import re
import sys
from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured

from radar_api.optional_apps import institutional_apps

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

env = environ.Env(DEBUG=(bool, False))
environment_file = Path(os.environ.get('DJANGO_ENV_FILE', BASE_DIR / '.env'))
if not environment_file.is_absolute():
    environment_file = BASE_DIR / environment_file
if os.environ.get('DJANGO_ENV_FILE') and not environment_file.is_file():
    raise ImproperlyConfigured('DJANGO_ENV_FILE no identifica un archivo de entorno existente.')
if environment_file.is_file():
    # Explicit process variables keep precedence over the selected private file.
    environ.Env.read_env(environment_file)

DEBUG = env.bool('DEBUG', default=False)
TESTING = 'test' in sys.argv

SECRET_KEY = env('DJANGO_SECRET_KEY', default='').strip()
if not SECRET_KEY:
    if DEBUG or TESTING:
        SECRET_KEY = 'development-only-not-for-production-change-before-deploying'
    else:
        raise ImproperlyConfigured('DJANGO_SECRET_KEY es obligatorio cuando DEBUG=False.')


def csv_env(name, default=''):
    return [item.strip() for item in env(name, default=default).split(',') if item.strip()]


ALLOWED_HOSTS = csv_env('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,100.100.111.51')
CSRF_TRUSTED_ORIGINS = csv_env('DJANGO_CSRF_TRUSTED_ORIGINS')
if '*' in ALLOWED_HOSTS:
    raise ImproperlyConfigured('DJANGO_ALLOWED_HOSTS no admite comodines.')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.sitemaps',
    'django.contrib.staticfiles',
    'rest_framework',
    'apps.accounts.apps.AccountsConfig',
    'apps.catalog.apps.CatalogConfig',
    'apps.events.apps.EventsConfig',
    'apps.moderation.apps.ModerationConfig',
    'apps.api.apps.ApiConfig',
    'apps.integrations.apps.IntegrationsConfig',
    'apps.proposals.apps.ProposalsConfig',
    'apps.harvesting.apps.HarvestingConfig',
    'apps.notifications',
]

# This extension never follows DEBUG; an ordinary Community installation is independent.
RADAR_INSTITUTIONAL_ENABLED = env.bool('RADAR_INSTITUTIONAL_ENABLED', default=False)
INSTALLED_APPS += institutional_apps(RADAR_INSTITUTIONAL_ENABLED)

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'radar_api.cache_control.PublicContentCacheControlMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

if RADAR_INSTITUTIONAL_ENABLED:
    MIDDLEWARE += ['radar_institutional.middleware.InstitutionalHeaders']

ROOT_URLCONF = 'radar_api.urls'
WSGI_APPLICATION = 'radar_api.wsgi.application'
ASGI_APPLICATION = 'radar_api.asgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.template.context_processors.i18n',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

database_url = env('DATABASE_URL', default='').strip()
if not database_url:
    if DEBUG or TESTING:
        database_url = f'sqlite:///{BASE_DIR / "db.sqlite3"}'
    else:
        raise ImproperlyConfigured('DATABASE_URL es obligatorio cuando DEBUG=False.')

DATABASES = {'default': environ.Env.db_url_config(database_url)}
DATABASES['default']['CONN_MAX_AGE'] = 60
if not DEBUG and not TESTING and DATABASES['default']['ENGINE'] != 'django.db.backends.postgresql':
    raise ImproperlyConfigured('Producción requiere PostgreSQL en DATABASE_URL.')

AUTH_USER_MODEL = 'accounts.User'
PUBLIC_ACCOUNTS_ENABLED = env.bool('PUBLIC_ACCOUNTS_ENABLED', default=DEBUG)
ORGANIZATION_REQUESTS_ENABLED = env.bool('ORGANIZATION_REQUESTS_ENABLED', default=DEBUG)
COMMUNITY_CONTRIBUTIONS_ENABLED = env.bool('COMMUNITY_CONTRIBUTIONS_ENABLED', default=DEBUG)
SITE_INTEGRATIONS_ENABLED = env.bool('SITE_INTEGRATIONS_ENABLED', default=DEBUG)
COMMUNITY_PROPOSALS_ENABLED = env.bool('COMMUNITY_PROPOSALS_ENABLED', default=DEBUG)
HARVESTING_ENABLED = env.bool('HARVESTING_ENABLED', default=False)
# Public notice details belong to the operator's protected environment, never Git.
LEGAL_CONTROLLER_NAME = env('LEGAL_CONTROLLER_NAME', default='')
LEGAL_CONTROLLER_ADDRESS = env('LEGAL_CONTROLLER_ADDRESS', default='')
LEGAL_CONTACT_EMAIL = env('LEGAL_CONTACT_EMAIL', default='')
PRIVACY_NOTICE_VERSION = env('PRIVACY_NOTICE_VERSION', default='2026-12-08-organizations')
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'es-mx'
TIME_ZONE = 'America/Mexico_City'
USE_I18N = True
USE_TZ = True

BACKEND_PATH_PREFIX = env('BACKEND_PATH_PREFIX', default='').rstrip('/')
if BACKEND_PATH_PREFIX and not re.fullmatch(r'/[a-zA-Z0-9_-]+', BACKEND_PATH_PREFIX):
    raise ImproperlyConfigured('BACKEND_PATH_PREFIX debe ser vacío o un segmento como /backend.')
STATIC_URL = BACKEND_PATH_PREFIX + '/backend-static/'
STATIC_ROOT = Path(env('DJANGO_STATIC_ROOT', default=str(BASE_DIR / 'staticfiles')))
if not STATIC_ROOT.is_absolute():
    STATIC_ROOT = BASE_DIR / STATIC_ROOT
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}
if TESTING:
    # Las pruebas renderizan fichas y Admin sin ejecutar collectstatic.
    STORAGES['staticfiles'] = {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
    }

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
        'apps.api.renderers.RadarBrowsableRenderer',
    ],
    'DEFAULT_PAGINATION_CLASS': 'apps.api.pagination.RadarPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': env('API_ANON_RATE', default='120/hour'),
        'user': env('API_USER_RATE', default='1200/hour'),
        'auth': env('API_AUTH_RATE', default='20/hour'),
        'register': env('API_REGISTER_RATE', default='5/hour'),
    },
    'EXCEPTION_HANDLER': 'apps.api.exceptions.api_exception_handler',
    'NUM_PROXIES': env.int('API_NUM_PROXIES', default=1),
}

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = 'Lax'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
X_FRAME_OPTIONS = 'DENY'

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = env.int('DJANGO_SECURE_HSTS_SECONDS', default=3600)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool(
        'DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS', default=False
    )
    SECURE_HSTS_PRELOAD = env.bool('DJANGO_SECURE_HSTS_PRELOAD', default=False)
    SECURE_SSL_REDIRECT = env.bool('DJANGO_SECURE_SSL_REDIRECT', default=True)

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': '{asctime} {levelname} {name} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'standard',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': env('DJANGO_LOG_LEVEL', default='INFO'),
    },
}

# Vite debe consumir /api a través de un proxy local o del mismo origen. No se
# habilita CORS global ni se aceptan orígenes comodín por defecto.
FRONTEND_ORIGIN = env('FRONTEND_ORIGIN', default='http://127.0.0.1:5173').rstrip('/')

# Dedicated Radar credentials, never VITE_* or shared with another project.
TRANSACTIONAL_EMAIL_ENABLED = env.bool('TRANSACTIONAL_EMAIL_ENABLED', default=False)
RESEND_API_KEY = env('RESEND_API_KEY', default='')
TRANSACTIONAL_EMAIL_FROM = env('TRANSACTIONAL_EMAIL_FROM', default='')
TRANSACTIONAL_EMAIL_KEY = env('TRANSACTIONAL_EMAIL_KEY', default='')
TRANSACTIONAL_EMAIL_PREVIOUS_KEYS = csv_env('TRANSACTIONAL_EMAIL_PREVIOUS_KEYS')
TRANSACTIONAL_EMAIL_DAILY_LIMIT = env.int('TRANSACTIONAL_EMAIL_DAILY_LIMIT', default=10)
ACCOUNT_SECURITY_ENABLED = env.bool('ACCOUNT_SECURITY_ENABLED', default=False)
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'].update(
    {
        'account_recovery': env('API_ACCOUNT_RECOVERY_RATE', default='10/hour'),
        'account_confirmation': env('API_ACCOUNT_CONFIRMATION_RATE', default='20/hour'),
    }
)

# Host-only cookies isolate production and test; never share across *.radarcultural.mx.
SESSION_COOKIE_NAME = env('SESSION_COOKIE_NAME', default='radar_sessionid')
CSRF_COOKIE_NAME = env('CSRF_COOKIE_NAME', default='csrftoken')
SESSION_COOKIE_DOMAIN = None
CSRF_COOKIE_DOMAIN = None

WIKIDATA_USER_AGENT = env(
    'WIKIDATA_USER_AGENT', default='RadarCultural/0.4 (+https://radarcultural.mx)'
)
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']['reconciliation'] = env(
    'API_RECONCILIATION_RATE', default='30/hour'
)

REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']['organization'] = env(
    'API_ORGANIZATION_RATE', default='30/hour'
)
PUBLICATION_TERMS_VERSION = env('PUBLICATION_TERMS_VERSION', default='development-only')
PUBLICATION_CONDUCT_VERSION = env('PUBLICATION_CONDUCT_VERSION', default='development-only')

# Private cache, never part of the source/build snapshot. Download hosts are explicit.
REVIEWED_IMAGE_CACHE_ROOT = env(
    'REVIEWED_IMAGE_CACHE_ROOT', default=str(BASE_DIR / 'media' / 'reviewed-images')
)
REVIEWED_IMAGE_SOURCE_HOSTS = env.list('REVIEWED_IMAGE_SOURCE_HOSTS', default=['luna.alf4.org'])

# Separate VAPID key pairs per deployment; never expose private keys through VITE_*.
WEB_PUSH_ENABLED = env.bool('WEB_PUSH_ENABLED', default=False)
WEB_PUSH_PRIVATE_KEY = env('WEB_PUSH_PRIVATE_KEY', default='')
WEB_PUSH_PUBLIC_KEY = env('WEB_PUSH_PUBLIC_KEY', default='')
WEB_PUSH_CONTACT = env('WEB_PUSH_CONTACT', default='mailto:info@radarcultural.mx')

USE_I18N = True
LANGUAGES = [('es', 'Español'), ('en', 'English'), ('fr', 'Français'), ('pt', 'Português')]
LOCALE_PATHS = [BASE_DIR / 'locale']
LANGUAGE_COOKIE_SAMESITE = 'Lax'

REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']['organization_request'] = env(
    'ORGANIZATION_REQUEST_THROTTLE_RATE', default='60/hour'
)
