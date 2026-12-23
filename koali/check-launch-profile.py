"""Validate inherited profile selectors before a local launcher rewrites them.

This check does not authorize a database. The explicit test profile still has
to pass Use-KoaliKonnaxionTest.ps1 and its effective Django connection checks.
"""
from collections.abc import Mapping
import os
import sys


def check_profile(env: Mapping[str, str]) -> None:
    profile = env.get("KOALI_KX_TEST_PROFILE", "")
    if profile not in {"", "0", "1"}:
        raise ValueError("KOALI_KX_TEST_PROFILE must be unset, 0 (normal), or 1 (isolated test).")
    inherited = env.get("DJANGO_SETTINGS_MODULE", "").strip().casefold()
    if profile != "1" and inherited == "config.settings.production":
        raise ValueError("Local Koali startup refused an inherited Django production profile. "
                         "Use a dedicated development environment and verify the database target.")


def _endpoint(value):
    from urllib.parse import urlsplit, unquote
    parts = urlsplit(value)
    if (parts.scheme not in ("postgres", "postgresql") or not parts.hostname or not parts.username
            or parts.query or parts.fragment or not parts.path.startswith("/")):
        raise ValueError("Unrecognized PostgreSQL URL")
    return (parts.hostname, str(parts.port or 5432), unquote(parts.path[1:]), unquote(parts.username))


def approved(env, path):
    """The owner supplies the expected target independently of inherited settings."""
    import json
    from pathlib import Path
    if env.get("KOALI_KX_TEST_PROFILE") == "1":
        if path is not None:
            raise ValueError("Test profile cannot be overridden")
        return ("127.0.0.1", "15433", "koali_konnaxion_test", "koali_test"), "redis://127.0.0.1:16380/0", None
    if not path or not Path(path).is_absolute() or not Path(path).is_file() or Path(path).is_symlink():
        raise ValueError("Provide a separate local target description")
    fields = ("host", "port", "database", "user", "redis", "serverAddress", "serverPort")
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Ambiguous target file")
        return result
    doc = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(doc, dict) or set(doc) != set(fields) or not all(
            isinstance(doc[k], str) and doc[k] and doc[k].strip() == doc[k] for k in fields):
        raise ValueError("Invalid target description")
    from urllib.parse import urlsplit
    r = urlsplit(doc['redis'])
    if r.scheme not in ('redis', 'rediss') or not r.hostname or r.username is not None or r.password is not None or r.query or r.fragment:
        raise ValueError("Use a Redis endpoint without credentials or overrides")
    return tuple(doc[k] for k in fields[:4]), doc["redis"], (doc["serverAddress"], doc["serverPort"])


def check_target(env, settings, connection, reference):
    expected, redis, server = reference
    db = settings.DATABASES["default"]
    actual = tuple(str(db[k]) for k in ("HOST", "PORT", "NAME", "USER"))
    options = db.get("OPTIONS") or {}
    if (env.get("DJANGO_SETTINGS_MODULE") != "config.settings.local" or set(settings.DATABASES) != {"default"}
            or db.get("ENGINE") != "django.db.backends.postgresql" or actual != expected
            or not isinstance(options, dict)
            or set(options) & {"service", "host", "hostaddr", "port", "db", "dbname", "user", "options"}
            or any(env.get(k) for k in ("PGSERVICE", "PGHOSTADDR", "PGOPTIONS"))):
        raise ValueError("Django target mismatch")
    url = env["DATABASE_URL"]
    worlds = env.get("KONNAXION_WORLDS_DATABASE_URL", "").strip() or url
    if _endpoint(url) != expected or _endpoint(worlds) != expected:
        raise ValueError("Worlds target mismatch")
    if (settings.CELERY_BROKER_URL != redis or settings.CELERY_RESULT_BACKEND != redis
            or env.get("REDIS_URL") != redis):
        raise ValueError("Redis target mismatch")
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user, host(inet_server_addr()), inet_server_port()")
        row = cursor.fetchone()
    if (not row or tuple(row[:2]) != expected[2:]
            or (server is not None and tuple(str(v) for v in row[2:]) != server)):
        raise ValueError("PostgreSQL identity mismatch")


def prepare(env, settings, connection, reference, version, command):
    """Keep settings, checks and owner commands in one Django process."""
    import re
    if not re.fullmatch(r"[A-Za-z0-9.+-]+", version):
        raise ValueError("Invalid pack version")
    check_target(env, settings, connection, reference)
    command("migrate", "--noinput")
    check_target(env, settings, connection, reference)
    command("worlds_apply_universe", "konvergence-koali", "--pack-version", version,
            "--local-workers", "2", "--promote")


def main():
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", metavar="PACK_VERSION")
    parser.add_argument("--target")
    args = parser.parse_args()
    check_profile(os.environ)
    if args.prepare is None:
        if args.target:
            raise ValueError("Missing preparation mode")
        return
    reference = approved(os.environ, args.target)
    backend = Path(__file__).resolve().parents[1] / "backend"
    os.chdir(backend)
    sys.path.insert(0, str(backend))
    sys.path.append(str(backend / "konnaxion"))  # As in backend/manage.py.
    import django
    from django.conf import settings
    from django.db import connection
    from django.core.management import execute_from_command_line
    django.setup()
    def owner_command(*arguments):
        # Keep the management command's normal system checks, argument parser and cleanup.
        execute_from_command_line(["manage.py", *arguments])
    prepare(os.environ, settings, connection, reference, args.prepare, owner_command)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Never dump the environment, URLs, settings or connection errors.
        sys.exit("Konnaxion: profile or preparation refused (" + type(exc).__name__ + "). Review target and owner logs.")
