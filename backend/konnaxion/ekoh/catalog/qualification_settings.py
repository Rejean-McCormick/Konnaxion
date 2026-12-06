"""Disposable PostgreSQL qualification only, never reads DATABASE_URL or .env."""
import os

SECRET_KEY = 'esco-local-test-only'
INSTALLED_APPS = ['konnaxion.ekoh.catalog.apps.EscoCatalogueConfig']
USE_TZ = True
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
KONNAXION_CONTROL_SCHEMA = 'public'
EKOH_DISPOSABLE_QUALIFICATION = True
DATABASES = {'default': {
    'ENGINE': 'django.db.backends.postgresql',
    'NAME': 'ekoh_lot02',
    'USER': 'postgres',
    'HOST': '127.0.0.1',
    'PORT': int(os.environ['EKOH_TEST_PG_PORT']),
    'PASSWORD': os.environ['EKOH_TEST_PG_PASSWORD'],
    'TEST': {'NAME': 'test_ekoh_lot02'},
}}
