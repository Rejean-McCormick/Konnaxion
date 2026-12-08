"""Disposable PostgreSQL fixture only. Real Worlds scope/migrations, test auth model.

The production user model and full host middleware are deliberately not installed:
that integrated qualification belongs to GC3. No DATABASE_URL or .env is read.
"""
from konnaxion.ekoh.catalog.qualification_settings import *  # noqa: F403

INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes',
                  'konnaxion.worlds.apps.WorldsConfig', 'konnaxion.ekoh.apps.EkohConfig',
                  'konnaxion.ekoh.catalog.apps.EscoCatalogueConfig']
ROOT_URLCONF = 'konnaxion.ekoh.urls'
REST_FRAMEWORK = {'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework.authentication.SessionAuthentication'],
                  'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer']}
EKOH_DOSSIER_QUALIFICATION = True
