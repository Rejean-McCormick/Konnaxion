# -*- coding: utf-8 -*-
"""Explicit owner maintenance for the 2026-12-08 Koali bootstrap incident.

Run only against the intended development DB, with all writers stopped.
Never logs row contents, credentials or backup contents. Never promotes on prepare.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

BACKEND = Path(__file__).resolve().parents[1] / 'backend'
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.local')
import django
django.setup()
from django.apps import apps
from django.conf import settings
from django.db import connection, transaction
from django.db.models import FileField
from django.contrib.auth import get_user_model
from konnaxion.worlds.models import Universe, World, WorldRelease, WorldBuildJob, WorldPersonaBridge
from konnaxion.worlds.services import schema, provisioning
from konnaxion.worlds.services.builder import recover_legacy_private_release, promote_release, _align_recovery_sequences
from konnaxion.worlds.services.storage import database_storage_report
from konnaxion.worlds.services.legacy_recovery_policy import exact_private_schema_gap
from config import worlds_recovery_personas as persona_alignment

UNIVERSE = 'konvergence-koali'
EXPECTED = {'amusement-kreative':122,'desjardins':119,'kristal-farms':120,'media-network':126,
            'member-aida':130,'member-elias':131,'member-jeremie':129,'member-simon':128,
            'member-thomas-antoine':127,'orgo-events':124,'orgo-internal-ops':123,
            'tech-development':121,'uckk':125}
INCIDENT_ANCHORS = {'amusement-kreative': {'world_id': 48, 'seed_checksum': '784bb7d74447a5f59ae8a56439c911760dfafdf25b74ed03cc48871422534595', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'desjardins': {'world_id': 45, 'seed_checksum': '21d792331766d778fbc8978e176142db1f23ac4f4b4e9233eec6bb9cdd46cee1', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'kristal-farms': {'world_id': 46, 'seed_checksum': '76b9fc2bbeb1501163befc96dbd9a07d8f04b8e1d4b3bf2b02acd09f001cc489', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'media-network': {'world_id': 52, 'seed_checksum': 'ff281834e2cdbd40dcff8f66ebfb75c69a4801605d3b89a037ed1edf21960e22', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'member-aida': {'world_id': 56, 'seed_checksum': '612fb7a62cf45e84a914607e3c37d4a3546b107417fb89a4b8878d0cc3760e95', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'member-elias': {'world_id': 57, 'seed_checksum': '33e66804c2e5edb32f819165e3aee2410d9eef47f6df825f518a1521c515688a', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'member-jeremie': {'world_id': 55, 'seed_checksum': '6efb77b0f60bcda1efdd547a5b2d81134786157598174bc3747a3a7f1e16b42e', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'member-simon': {'world_id': 54, 'seed_checksum': 'a0366553bff90f415f328390cfd2c06588d579cf9cb865ea83870d0c98601acd', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'member-thomas-antoine': {'world_id': 53, 'seed_checksum': '81fd0c004be4432001c49f338313ecfffe3f3945ab0e95217ce63849f5aff409', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'orgo-events': {'world_id': 50, 'seed_checksum': 'cb64e18be01ba7ce27cccc7a02015dac2ff437dd3a46ffef0ea0c6b1882ebf68', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'orgo-internal-ops': {'world_id': 49, 'seed_checksum': '576a68c3eee1e9f05676ad1330cc0e3b42b62c9b475213a72440e9bc96d55411', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'tech-development': {'world_id': 47, 'seed_checksum': 'f28a3cc5bf5adfa2d76e9db88ec4bd3d2e7e1fc66641270367680e55609a405b', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}, 'uckk': {'world_id': 51, 'seed_checksum': '86fb2372257c283def3a878ee74965ff5453d58b99036292e17d3e8cb922beb2', 'domain_migration_fingerprint': '0a6d53cbc8edf620701396fd9e25d4375bbf7cc235dc0f0d77ea38366d355457', 'auxiliary_migration_fingerprint': '025a7796b46dd109eeb31194fb858627f936a0b6d65aca90ce74b3fa633ea8fb'}}
TABLES = frozenset({'ekoh_competence_revision','ekoh_experience_consent','ekoh_experience_revision'})
LEAF = frozenset({'ekoh.0006_experience_consent'})
OLD_EKOH = {'0001_initial','0002_remove_expertisecategory_idx_cat_path_and_more','0003_rating_visibility_and_access'}
NEW_EKOH = {'0004_experience_revision','0005_competence_revision','0006_experience_consent'}
REASON = 'legacy_private_schema_recovery'


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'), default=str).encode()


def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def file_digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fail(message):
    raise RuntimeError(message)


def write_new(path, value):
    # Never overwrite previous evidence; reports contain metadata/hashes only.
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, indent=2, ensure_ascii=False, default=str)
        f.write('\n')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def q(value):
    return connection.ops.quote_name(value)


def db_identity():
    cfg = connection.settings_dict
    with connection.cursor() as c:
        c.execute('SELECT current_database(), current_user, current_setting(\'server_version_num\')')
        name, user, version = c.fetchone()
    # Credentials are deliberately excluded. Do not disclose host or db name in report.
    return digest([cfg.get('HOST'), cfg.get('PORT'), name, user]), version


def check_environment():
    if os.environ.get('DJANGO_SETTINGS_MODULE') != 'config.settings.local':
        fail('Only the Konnaxion local-development settings are supported')
    if connection.vendor != 'postgresql' or os.environ.get('KOALI_KX_TEST_PROFILE') == '1':
        fail('Expected the same non-test PostgreSQL profile as the incident')
    if not settings.KONNAXION_WORLDS_DATA_PLANE_ENABLED or not settings.KONNAXION_WORLDS_ENFORCE_SCOPED_API:
        fail('World isolation flags must remain enabled')
    actual = Path(schema.__file__).resolve()
    expected = BACKEND.parent.parent / 'Konnaxion_Worlds' / 'backend' / 'konnaxion' / 'worlds' / 'services' / 'schema.py'
    if actual != expected.resolve():
        fail('Python must import the canonical editable sibling Worlds engine')
    if not TABLES <= schema.non_clonable_tables():
        fail('Host private clone markers missing; no recovery allowed')


def table_fingerprints(schema_name):
    schema.validate_schema_name(schema_name)
    result = {}
    with connection.cursor() as c:
        for table in schema._base_tables(schema_name):
            # Return only hashes, not raw data; order-independent multiset fingerprint.
            c.execute(f'SELECT encode(sha256(convert_to(row_to_json(t)::text,\'UTF8\')),\'hex\') '
                      f'FROM {q(schema_name)}.{q(table)} t ORDER BY 1')
            h = hashlib.sha256(); count = 0
            while batch := c.fetchmany(1024):
                for (row_hash,) in batch:
                    h.update(row_hash.encode('ascii')); count += 1
            result[table] = {'rows':count,'sha256':h.hexdigest()}
    return result


def media_counts(release):
    counts = {}
    with connection.cursor() as c:
        for sn in (release.domain_schema, release.ekoh_schema):
            existing = set(schema._base_tables(sn))
            for model in apps.get_models():
                if model._meta.db_table not in existing:
                    continue
                for f in model._meta.concrete_fields:
                    if isinstance(f, FileField):
                        c.execute(f'SELECT count(*) FROM {q(sn)}.{q(model._meta.db_table)} '
                                  f'WHERE {q(f.column)} IS NOT NULL AND {q(f.column)}::text <> %s', [''])
                        if n := c.fetchone()[0]:
                            counts[f'{model._meta.label}.{f.name}'] = n
    local = Path(settings.MEDIA_ROOT) / 'worlds' / str(release.world_id) / 'releases' / str(release.id)
    if local.is_dir():
        counts['local_release_media_files'] = sum(p.is_file() for p in local.rglob('*'))
        if not counts['local_release_media_files']:
            counts.pop('local_release_media_files')
    return counts


def bridge_references(release):
    # The current standalone engine explicitly does not remap global user FKs.
    # Refuse automatic recovery/promotion where copied rows would point at old
    # release-owned bridge accounts. Do not invent a host identity mapping.
    ids = list(WorldPersonaBridge.objects.filter(release=release).values_list('bridge_user_id', flat=True))
    counts = {}
    if not ids:
        return counts
    control = settings.KONNAXION_CONTROL_SCHEMA if hasattr(settings, 'KONNAXION_CONTROL_SCHEMA') else 'public'
    user_table = get_user_model()._meta.db_table
    with connection.cursor() as c:
        for sn in (release.domain_schema, release.ekoh_schema):
            c.execute('''SELECT child.relname, a.attname FROM pg_constraint f
                        JOIN pg_class child ON child.oid=f.conrelid
                        JOIN pg_namespace ns ON ns.oid=child.relnamespace
                        JOIN pg_class parent ON parent.oid=f.confrelid
                        JOIN pg_namespace pn ON pn.oid=parent.relnamespace
                        JOIN pg_attribute a ON a.attrelid=child.oid AND a.attnum=f.conkey[1]
                        WHERE f.contype='f' AND ns.nspname=%s AND pn.nspname=%s
                        AND parent.relname=%s AND cardinality(f.conkey)=1''', [sn,control,user_table])
            edges = c.fetchall()
            for table, column in edges:
                c.execute(f'SELECT count(*) FROM {q(sn)}.{q(table)} WHERE {q(column)} = ANY(%s)', [ids])
                if n := c.fetchone()[0]:
                    counts[f'{sn}.{table}.{column}'] = n
    return counts


def audit(*, lock=False):
    identity, version = db_identity()
    universe = Universe.objects.get(key=UNIVERSE)
    worlds_q = World.objects.filter(universe=universe).order_by('key')
    if lock:
        worlds_q = worlds_q.select_for_update()
    worlds = list(worlds_q)
    if {w.key for w in worlds} != set(EXPECTED) or universe.status != Universe.STATUS_ACTIVE:
        fail('Universe inventory/status differs from the 13-World incident')
    blocked_jobs = WorldBuildJob.objects.filter(world__universe=universe).exclude(status__in=WorldBuildJob.TERMINAL_STATUSES).exists()
    building = WorldRelease.objects.filter(world__universe=universe,status__in=['building','validating']).exists()
    rows = []
    for w in worlds:
        source = w.current_release
        if not source or source.id != EXPECTED[w.key] or source.world_id != w.id or source.status != WorldRelease.STATUS_CURRENT or w.status not in [World.STATUS_ACTIVE,World.STATUS_MAINTENANCE]:
            fail(f'{w.key}: current pointer/status differs from incident; no automatic recovery')
        anchor = INCIDENT_ANCHORS[w.key]
        if any(getattr(source,key) != anchor[key] for key in ('world_id','seed_checksum','domain_migration_fingerprint')) or source.ekoh_migration_fingerprint != anchor['auxiliary_migration_fingerprint']:
            fail(f'{w.key}: source identity/provenance differs from the incident')
        health = schema.validate_release_schemas(source)
        gap = exact_private_schema_gap(health, expected_tables=TABLES,expected_migrations=LEAF,non_clonable=schema.non_clonable_tables())
        ledger = {name for app,name in provisioning.applied_migrations(schema=source.ekoh_schema,app_labels=('ekoh',))}
        # Exactly the pre-private-model ledger; partial migrations are not repairable by this pack.
        ledger_ok = ledger == OLD_EKOH
        private_absent = not (TABLES & set(schema._base_tables(source.domain_schema))) and not (TABLES & set(schema._base_tables(source.ekoh_schema)))
        media = media_counts(source)
        refs = bridge_references(source)
        bridges = WorldPersonaBridge.objects.filter(release=source).count()
        blockers = []
        if not gap or not ledger_ok or not private_absent: blockers.append('unexpected_schema_or_ledger')
        if (set(schema._base_tables(source.domain_schema)) | set(schema._base_tables(source.ekoh_schema))) & schema.non_clonable_tables():
            blockers.append('additional_non_clonable_tables_require_owner_review')
        if media: blockers.append('media_requires_owner_transfer')
        alignment = None
        try:
            alignment = persona_alignment.inspect_source(source)
        except persona_alignment.PersonaAlignmentError as exc:
            blockers.append('persona_alignment:'+str(exc))
        if blocked_jobs or building: blockers.append('build_in_progress')
        rows.append({'world':w.key,'world_id':w.id,'release_id':source.id,'release_number':source.release_number,
                     'domain_schema':source.domain_schema,'auxiliary_schema':source.ekoh_schema,
                     'seed_checksum':source.seed_checksum,'seed_version':source.seed_version,
                     'dirty':source.is_dirty,'dirty_since':source.dirty_since,
                     'exact_gap':gap,'ledger_ok':ledger_ok,'private_absent':private_absent,
                     'missing_tables':health.get('auxiliary_missing_tables'),
                     'missing_migrations':health.get('auxiliary_missing_migrations'),
                     'persona_bridge_count':bridges,'persona_references':refs,'persona_alignment':alignment,'media_counts':media,
                     'blockers':blockers,'domain':table_fingerprints(source.domain_schema),
                     'auxiliary':table_fingerprints(source.ekoh_schema)})
    state={'recovery_policy':'persona-alignment-v2','db_identity':identity,'server_version_num':version,'universe':UNIVERSE,'worlds':rows}
    state['fingerprint']=digest(state)
    state['eligible_for_candidate_repair']=not any(r['blockers'] for r in rows)
    return state


def readonly_audit():
    with transaction.atomic():
        with connection.cursor() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        return audit()


def validate_saved_audit(folder, current):
    previous = read(folder/'audit.json')
    if current['fingerprint'] != previous['fingerprint']:
        fail('Source state changed since audit; create a fresh audit in a new directory')
    return previous


def backup(folder):
    # Full logical PostgreSQL dump; no secrets on the process command line.
    current = readonly_audit(); validate_saved_audit(folder,current)
    if not shutil.which('pg_dump') or not shutil.which('pg_restore'):
        fail('PostgreSQL client tools pg_dump and pg_restore are required on PATH')
    archive = folder/'database-private.dump'
    receipt = folder/'backup.json'
    if archive.exists() or receipt.exists(): fail('Backup already exists; use a new audit directory')
    cfg = connection.settings_dict
    env = {k:v for k,v in os.environ.items() if not k.startswith('PG')}
    mapping = {'HOST':'PGHOST','PORT':'PGPORT','NAME':'PGDATABASE','USER':'PGUSER','PASSWORD':'PGPASSWORD'}
    for key, target in mapping.items():
        if cfg.get(key): env[target] = str(cfg[key])
    if not env.get('PGDATABASE') or not env.get('PGHOST') or not env.get('PGUSER'):
        fail('Database endpoint/identity must be explicit')
    opts = cfg.get('OPTIONS') or {}
    allowed = {'sslmode','sslcert','sslkey','sslrootcert','sslcrl','sslcrldir','channel_binding','connect_timeout','target_session_attrs','gssencmode','application_name','ssl_min_protocol_version','ssl_max_protocol_version'}
    unknown = set(opts) - allowed
    if unknown: fail('Unsupported connection options for safe pg_dump; use owner backup procedure')
    for key,value in opts.items():
        env['PG'+key.upper().replace('_','')] = str(value)
    subprocess.run(['pg_dump','--no-password','--format=custom','--file',str(archive)],env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    subprocess.run(['pg_restore','--list',str(archive)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    after = readonly_audit(); validate_saved_audit(folder,after)
    write_new(receipt,{'audit_fingerprint':current['fingerprint'],'sha256':file_digest(archive),'bytes':archive.stat().st_size,
                       'archive_listing_verified':True,'restore_tested':False})
    print('Backup archive created and readable. Restore test is still required before candidate preparation.')


def check_backup(folder, current):
    receipt = read(folder/'backup.json'); archive=folder/'database-private.dump'
    if (receipt.get('audit_fingerprint') != current['fingerprint'] or not receipt.get('archive_listing_verified')
        or not archive.is_file() or receipt.get('sha256') != file_digest(archive)):
        fail('Backup receipt does not match exact audited source')


def target_matches(source_row, target):
    if target.parent_release_id != source_row['release_id'] or target.world_id != source_row['world_id'] or target.build_reason != REASON or target.status != WorldRelease.STATUS_READY:
        fail('Candidate identity/status mismatch')
    if target.seed_checksum != source_row['seed_checksum'] or target.seed_version != source_row['seed_version'] or target.is_dirty != source_row['dirty']:
        fail('Candidate seed/dirty metadata mismatch')
    if not schema.validate_release_schemas(target).get('ok'): fail('Candidate failed owner schema validation')
    if {name for app,name in provisioning.applied_migrations(schema=target.ekoh_schema,app_labels=('ekoh',))} != OLD_EKOH | NEW_EKOH:
        fail('Candidate ledger differs from expected migrations')
    source_release = WorldRelease.objects.select_related('world').get(pk=source_row['release_id'])
    if source_row['persona_alignment'] is None: fail('Source persona alignment was not audited')
    persona_alignment.verify_alignment(source_release,target,source_row['persona_alignment'])
    if media_counts(target): fail('Candidate media unexpectedly present')
    for source, sn in ((source_row['domain'],target.domain_schema),(source_row['auxiliary'],target.ekoh_schema)):
        actual = table_fingerprints(sn)
        retained = {k:v for k,v in source.items() if k not in schema.non_clonable_tables()}
        if any(actual.get(k,{}).get('rows') != v['rows'] for k,v in retained.items()): fail('Candidate retained row count mismatch')
        if any(v['rows'] for k,v in actual.items() if k in schema.non_clonable_tables()): fail('Non-clonable rows present on candidate')
        if set(actual)-set(source) != (TABLES if sn == target.ekoh_schema else set()) or set(source)-set(actual):
            fail('Unexpected target tables')
    schema.assert_non_clonable_tables_empty(target.domain_schema)
    schema.assert_non_clonable_tables_empty(target.ekoh_schema)


def prepare(folder):
    current=readonly_audit(); validate_saved_audit(folder,current); check_backup(folder,current)
    if not current['eligible_for_candidate_repair']:
        fail('Audit blocked candidate repair; inspect blockers in audit.json')
    storage = database_storage_report(universe_key=UNIVERSE)
    pending = [r for r in current['worlds'] if not WorldRelease.objects.filter(parent_release_id=r['release_id'],build_reason=REASON,status=WorldRelease.STATUS_READY).exists()]
    source_sizes = [int(r.get('total_bytes') or 0) for r in storage['releases'] if r['release_id'] in {x['release_id'] for x in pending}]
    if len(source_sizes)!=len(pending) or any(size<=0 for size in source_sizes): fail('Cannot measure source schema sizes')
    estimated = sum(source_sizes) + max([32*1024*1024,*source_sizes])
    if storage.get('remaining_bytes') is not None and storage['remaining_bytes'] < estimated:
        fail('Insufficient estimated database headroom; no cleanup or purge attempted')
    if (folder/'candidates.json').exists(): fail('Candidate receipt already exists; use verify, not another prepare')
    candidates=[]
    for row in current['worlds']:
        src=WorldRelease.objects.select_related('world').get(pk=row['release_id'])
        # Resume a previously prepared READY candidate only after revalidation.
        existing=list(src.derived_releases.filter(build_reason=REASON,status=WorldRelease.STATUS_READY))
        if len(existing)>1: fail('Multiple recovery candidates; owner must select explicitly')
        if existing:
            target=existing[0]
        else:
            if src.derived_releases.filter(build_reason=REASON).exclude(status=WorldRelease.STATUS_READY).exists():
                fail('Prior failed/incomplete recovery exists; inspect and quarantine, no automatic retry')
            target=recover_legacy_private_release(source=src,expected_tables=TABLES,expected_migrations=LEAF,persona_adapter=persona_alignment.remap_recovery)
        try:
            target_matches(row,target)
        except Exception:
            WorldRelease.objects.filter(pk=target.id,parent_release_id=src.id,build_reason=REASON,status=WorldRelease.STATUS_READY).update(status=WorldRelease.STATUS_FAILED)
            raise
        candidates.append({'world':row['world'],'source_id':src.id,'target_id':target.id,'release_number':target.release_number})
        print(f'{row["world"]}: candidate r{target.release_number} verified; not promoted')
    validate_saved_audit(folder,readonly_audit())
    write_new(folder/'candidates.json',{'audit_fingerprint':current['fingerprint'],'candidates':candidates})


def verify_candidates(folder, *, promote=False):
    current=readonly_audit(); validate_saved_audit(folder,current); check_backup(folder,current)
    if not current['eligible_for_candidate_repair']: fail('Audit no longer eligible')
    receipt=read(folder/'candidates.json')
    rows={r['world']:r for r in current['worlds']}
    candidates=receipt.get('candidates',[])
    if receipt.get('audit_fingerprint')!=current['fingerprint'] or len(candidates)!=len(rows) or {r['world'] for r in candidates}!=set(rows):
        fail('Candidate set does not match exact audit')
    if promote and (folder/'promoted.json').exists(): fail('Promotion receipt exists; do not repeat')
    # The operator must have stopped all writers. Explicit source/target table
    # locks during promotion make the final fingerprint check and pointer change atomic.
    with transaction.atomic():
        if promote:
            with connection.cursor() as c:
                c.execute("SET LOCAL lock_timeout = '5s'")
                # Lock owner identity tables (including membership and auth M2M)
                # during final verification and pointer promotion. No other writer
                # may change bridge identity/permission state between these steps.
                from konnaxion.worlds.models import WorldPersona, WorldMembership
                User = get_user_model()
                models = [WorldPersona, WorldPersonaBridge, WorldMembership, User,
                          User.groups.through, User.user_permissions.through]
                control = getattr(settings,'KONNAXION_CONTROL_SCHEMA','public')
                names = sorted({f'{q(control)}.{q(m._meta.db_table)}' for m in models})
                c.execute('LOCK TABLE '+', '.join(names)+' IN SHARE ROW EXCLUSIVE MODE')
            worlds=list(World.objects.filter(universe__key=UNIVERSE).order_by('key').select_for_update())
            for candidate in candidates:
                src=WorldRelease.objects.select_for_update().get(pk=candidate['source_id'])
                dst=WorldRelease.objects.select_for_update().get(pk=candidate['target_id'])
                with connection.cursor() as c:
                    for sn in (src.domain_schema,src.ekoh_schema,dst.domain_schema,dst.ekoh_schema):
                        names=[f'{q(sn)}.{q(t)}' for t in schema._base_tables(sn)]
                        if names: c.execute('LOCK TABLE '+', '.join(names)+' IN SHARE MODE')
            validate_saved_audit(folder,audit())
        else:
            with connection.cursor() as c: c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        targets=[]
        for item in candidates:
            row=rows[item['world']]
            if item['source_id']!=row['release_id']: fail('Candidate source id mismatch')
            target=WorldRelease.objects.select_related('world').get(pk=item['target_id'])
            target_matches(row,target)
            targets.append(target)
        if promote:
            for target in targets:
                source=target.parent_release
                _align_recovery_sequences(source.domain_schema,target.domain_schema)
                _align_recovery_sequences(source.ekoh_schema,target.ekoh_schema)
                promote_release(world=target.world,release=target)
            for target in targets:
                if not schema.validate_release_schemas(target).get('ok'): fail('Post-promotion schema validation failed')
    if promote:
        write_new(folder/'promoted.json',{'audit_fingerprint':current['fingerprint'],'targets':[t.id for t in targets]})
        print('Atomic promotion complete. Run owner targeted health and LevelUpDiag; no qualification promotion performed.')
    else: print('All candidates validated; original pointers unchanged.')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['audit','preview','backup','prepare','verify','promote'])
    parser.add_argument('--directory',type=Path,required=True)
    parser.add_argument('--confirm-offline',action='store_true')
    parser.add_argument('--confirm-development-db',action='store_true')
    parser.add_argument('--confirm-restore-tested',action='store_true')
    parser.add_argument('--confirm-promotion',action='store_true')
    parser.add_argument('--confirm-persona-tests',action='store_true')
    args=parser.parse_args(); folder=args.directory.resolve()
    check_environment()
    if not folder.is_dir(): fail('Create a private evidence directory first')
    if args.mode in ['backup','prepare','promote'] and not (args.confirm_offline and args.confirm_development_db):
        fail('Explicit offline and development database confirmations required')
    if args.mode in ['prepare','promote'] and not args.confirm_restore_tested: fail('Confirm independent restore test on a different isolated database')
    if args.mode in ['prepare','promote'] and not args.confirm_persona_tests: fail('Run isolated physical persona recovery regression first')
    if args.mode=='promote' and not args.confirm_promotion: fail('Explicit promotion confirmation required')
    if args.mode=='audit':
        result=readonly_audit(); write_new(folder/'audit.json',result)
        print(json.dumps({'universe':UNIVERSE,'eligible_for_candidate_repair':result['eligible_for_candidate_repair'],
                          'worlds':[{k:r[k] for k in ['world','release_id','exact_gap','ledger_ok','private_absent','persona_bridge_count','persona_references','persona_alignment','media_counts','blockers']} for r in result['worlds']]},ensure_ascii=False,indent=2))
    elif args.mode=='preview':
        result=readonly_audit(); validate_saved_audit(folder,result)
        print('Audit matches current source. Eligible:',result['eligible_for_candidate_repair'])
        if not result['eligible_for_candidate_repair']: fail('Owner decisions required; inspect audit.json')
    elif args.mode=='backup': backup(folder)
    elif args.mode=='prepare': prepare(folder)
    elif args.mode=='verify': verify_candidates(folder)
    else: verify_candidates(folder,promote=True)


if __name__=='__main__':
    try: main()
    except Exception as exc:
        # Do not dump raw driver exceptions containing DSNs or query data.
        print('Recovery stopped:',str(exc) if type(exc) is RuntimeError else type(exc).__name__,file=sys.stderr)
        raise SystemExit(1)
