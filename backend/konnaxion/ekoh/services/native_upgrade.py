"""Add only 0007 to a previously healthy active release; no reseed or rebuild."""
from django.db import connection,transaction
from django.db.migrations.executor import MigrationExecutor
from konnaxion.worlds.models import World,WorldRelease
from konnaxion.worlds.db import validate_schema_name
from konnaxion.worlds.services.provisioning import (
    AUXILIARY_MIGRATION_APPS,_leaf_targets,_migration_scope,migration_fingerprint,
)
from konnaxion.worlds.services.schema import CANARY_TABLE,validate_release_schemas,non_clonable_tables

MIGRATION="ekoh.0007_native_dossier_revision"
TABLE="ekoh_native_dossier_revision"

def ensure(ok,msg):
    if not ok:raise RuntimeError(msg)

def control_path():
    with connection.cursor() as cursor:cursor.execute("SET LOCAL search_path TO public")

def update_canary(release,old,new):
    table=".".join(connection.ops.quote_name(validate_schema_name(x)) for x in (release.ekoh_schema,CANARY_TABLE))
    with connection.cursor() as cursor:
        cursor.execute(f"UPDATE {table} SET migration_fingerprint=%s WHERE world_id=%s AND release_id=%s AND schema_kind='auxiliary' AND migration_fingerprint=%s",
                       [new,release.world_id,release.pk,old])
        ensure(cursor.rowcount==1,"native_upgrade_canary_conflict")
    release.ekoh_migration_fingerprint=new
    release.save(update_fields=["ekoh_migration_fingerprint"])

def upgrade_release(release_id,*,apply=False):
    with transaction.atomic():
        control_path()
        with connection.cursor() as cursor:cursor.execute("SET LOCAL lock_timeout TO '5s'")
        release=WorldRelease.objects.get(pk=release_id)
        world=World.objects.select_for_update().get(pk=release.world_id)
        release=WorldRelease.objects.select_for_update().get(pk=release_id)
        ensure(world.current_release_id==release.pk and release.status==WorldRelease.STATUS_CURRENT,"native_upgrade_not_current")
        ensure(release.ekoh_schema not in ("public","ekoh_smartvote",release.domain_schema),"native_upgrade_invalid_schema")
        ensure(TABLE in non_clonable_tables(),"native_upgrade_missing_private_policy")
        checks=validate_release_schemas(release)
        if checks["ok"]:return "already_ready"
        failed={k for k,v in checks.items() if (k.endswith("_ok") or k.endswith("_exists")) and not v}
        ensure(failed=={"auxiliary_business_tables_ok","auxiliary_migrations_ok","public_fallback_guard_ok"},"native_upgrade_unexpected_drift")
        ensure(checks["auxiliary_missing_tables"]==[TABLE] and checks["auxiliary_missing_migrations"]==[MIGRATION],"native_upgrade_unexpected_missing")
        old=release.ekoh_migration_fingerprint
        with _migration_scope(release.ekoh_schema,rewrite_legacy_auxiliary=True):
            executor=MigrationExecutor(connection)
            executor.loader.check_consistent_history(connection)
            targets=_leaf_targets(executor,AUXILIARY_MIGRATION_APPS)
            plan=executor.migration_plan(targets)
            ensure([(m.app_label+"."+m.name,backwards,m.atomic) for m,backwards in plan]==[(MIGRATION,False,True)],"native_upgrade_unexpected_plan")
            if apply:executor.migrate(targets,plan=plan)
        control_path()
        if not apply:return "planned"
        new=migration_fingerprint(schema=release.ekoh_schema,app_labels=AUXILIARY_MIGRATION_APPS)
        ensure(new!=old,"native_upgrade_fingerprint_unchanged")
        update_canary(release,old,new)
        ensure(validate_release_schemas(release)["ok"],"native_upgrade_postcheck_failed")
        return "applied"
