"""Inspect the EkoH prerequisites of current World releases without modifying them."""
import json

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from konnaxion.ekoh.catalog.models import Release as CatalogueRelease
from konnaxion.ekoh.models.competence import CompetenceRevision
from konnaxion.ekoh.models.consent import ExperienceConsent
from konnaxion.ekoh.models.experience import ExperienceRevision
from konnaxion.ekoh.services.source_contracts import RELEASE as ESCO_VERSION
from konnaxion.worlds.db import validate_schema_name
from konnaxion.worlds.models import World
from konnaxion.worlds.services import schema as worlds_schema


PRIVATE_TABLES = tuple(
    model._meta.db_table for model in (ExperienceRevision, CompetenceRevision, ExperienceConsent)
)


def check_release(world, locations):
    release = world.current_release
    schema = release.ekoh_schema
    issues = []
    if release.world_id != world.pk or release.status != 'current':
        issues.append('invalid_current_release')
    try:
        validate_schema_name(schema)
    except ValueError:
        issues.append('invalid_ekoh_schema')
    else:
        if schema in {'public', 'ekoh_smartvote', release.domain_schema}:
            issues.append('invalid_ekoh_schema')

    missing = [table for table in PRIVATE_TABLES if schema not in locations[table]]
    if missing:
        issues.append('private_tables_missing')
    return {
        'universe': world.universe.key,
        'world': world.key,
        'release_id': release.pk,
        'release_number': release.release_number,
        'release_status': release.status,
        'ekoh_schema': schema,
        'issues': issues,
        'missing_tables': {table: sorted(locations[table]) for table in missing},
    }


def inspect(universe):
    if connection.vendor != 'postgresql':
        raise CommandError('Cet audit requiert la base PostgreSQL utilisee par Konnaxion.')
    control_schema = settings.KONNAXION_CONTROL_SCHEMA
    policy = getattr(worlds_schema, 'non_clonable_tables', None)
    protected = set(policy()) if callable(policy) else set()

    user_table = get_user_model()._meta.db_table
    catalogue_table = CatalogueRelease._meta.db_table
    tables = (*PRIVATE_TABLES, user_table, catalogue_table)
    locations = {name: set() for name in tables}

    worlds = World.objects.filter(current_release__isnull=False)
    if universe:
        worlds = worlds.filter(universe__key=universe)
    worlds = worlds.select_related('universe', 'current_release').order_by('universe__key', 'key')

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            cursor.execute(
                "SELECT c.relname, n.nspname FROM pg_catalog.pg_class c "
                "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
                "WHERE c.relname::text = ANY(%s::text[]) AND c.relkind IN ('r', 'p')",
                [list(tables)],
            )
            for table, schema in cursor.fetchall():
                locations[table].add(schema)

            active_esco = None
            if 'public' in locations[catalogue_table]:
                quoted_table = connection.ops.quote_name(catalogue_table)
                cursor.execute(f'SELECT version FROM public.{quoted_table} WHERE active = %s ORDER BY version', [True])
                active_esco = [row[0] for row in cursor.fetchall()]
        releases = [check_release(world, locations) for world in worlds]

    shared_issues = []
    if control_schema != 'public':
        shared_issues.append('unexpected_control_schema')
    if not set(PRIVATE_TABLES) <= protected:
        shared_issues.append('worlds_clone_policy_incomplete')
    if 'public' not in locations[user_table]:
        shared_issues.append('public_user_table_missing')
    if active_esco != [ESCO_VERSION]:
        shared_issues.append('expected_esco_release_not_active')
    if not releases:
        shared_issues.append('no_current_release_in_scope')

    incomplete = sum(bool(row['issues']) for row in releases)
    return {
        'format': 'ekoh.world-prerequisites/1',
        'universe_filter': universe,
        'control_schema': control_schema,
        'unprotected_tables': sorted(set(PRIVATE_TABLES) - protected),
        'esco_expected': ESCO_VERSION,
        'esco_active': active_esco,
        'shared_issues': shared_issues,
        'summary': {'checked': len(releases), 'with_release_issues': incomplete},
        'releases': releases,
    }


class Command(BaseCommand):
    help = 'Vérifie en lecture seule les prérequis EkoH des WorldReleases actives.'

    def add_arguments(self, parser):
        parser.add_argument('--universe', help='Limiter à une clé Universe.')
        parser.add_argument('--json', action='store_true', help='Afficher un rapport JSON sur stdout.')
        parser.add_argument('--strict', action='store_true', help='Sortir en erreur si un contrôle échoue.')

    def handle(self, *args, **options):
        report = inspect(options['universe'])
        if options['json']:
            self.stdout.write(json.dumps(report, ensure_ascii=True, indent=2))
        else:
            self.stdout.write(
                'Releases inspectees : {checked} | avec ecarts : {with_release_issues}'.format(**report['summary'])
            )
            self.stdout.write('Controles communs : ' + (', '.join(report['shared_issues']) or 'OK'))
            self.stdout.write(f"ESCO attendu : {report['esco_expected']} | actif : {report['esco_active']}")
            for row in report['releases']:
                status = ', '.join(row['issues']) or 'OK'
                self.stdout.write(
                    f"{row['universe']}/{row['world']} r{row['release_number']} "
                    f"id={row['release_id']} schema={row['ekoh_schema']} | {status}"
                )
                for table, found in row['missing_tables'].items():
                    self.stdout.write(f"  {table} | trouvee dans : {', '.join(found) or 'aucun schema'}")
        if options['strict'] and (report['shared_issues'] or report['summary']['with_release_issues']):
            raise CommandError('Des ecarts EkoH figurent dans le rapport.')
