"""Disposable HTTP integration settings, using actual host auth and Worlds.

No production settings, .env, external identity provider, or DATABASE_URL.
Kreative is installed because users.User has a real FK to its artwork model.
Smart Vote migrations are installed to exercise actual schema readiness and
check the legacy weight boundary. The incident recovery regression uses the
real ethiKos topic, argument and typed demo-import ledger, so ethiKos and its
existing kollective_intelligence migration dependency must be installed here.
The rest of the host remains outside this focused HTTP integration; the full
browser/server deployment is a later gate.
"""
from konnaxion.ekoh.catalog.qualification_settings import *  # noqa: F403

INSTALLED_APPS = [
    'django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions',
    'konnaxion.users.apps.UsersConfig', 'konnaxion.kreative',
    'konnaxion.worlds.apps.WorldsConfig', 'konnaxion.ekoh.apps.EkohConfig',
    'konnaxion.ekoh.catalog.apps.EscoCatalogueConfig',
    'konnaxion.smart_vote.apps.SmartVoteConfig',
    # Owner models and migrations required by the physical recovery fixture.
    'konnaxion.kollective_intelligence.apps.KollectiveIntelligenceConfig',
    'konnaxion.ethikos.apps.EthikosConfig',
]
AUTH_USER_MODEL = 'users.User'
AUTHENTICATION_BACKENDS = ['django.contrib.auth.backends.ModelBackend']
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
ALLOWED_HOSTS = ['testserver']
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'konnaxion.worlds.middleware.WorldRouteMiddleware',
]
ROOT_URLCONF = 'konnaxion.ekoh.tests.http_qualification_urls'
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework.authentication.SessionAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
}
KONNAXION_WORLDS_ENFORCE_SCOPED_API = True
KONNAXION_WORLDS_UNIVERSE_HOST_ROUTING_ENABLED = False
KONNAXION_UNIVERSE_HOST_ROUTING_ENABLED = False
EKOH_HTTP_QUALIFICATION = True
# Explicitly disable the special auth fixture exception from GC2.
EKOH_DOSSIER_QUALIFICATION = False
