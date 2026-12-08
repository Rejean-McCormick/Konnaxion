"""Konnaxion-owned *incident recovery* adapter. Not a general clone policy.

Only same-World successor releases, owner-declared references, and the typed
DemoScenarioImport ledger. Never infer identity from a display name or a number.
"""
from __future__ import annotations

import hashlib
import json
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from konnaxion.worlds.models import WorldPersona, WorldPersonaBridge, WorldRelease
from konnaxion.worlds.services import schema
from konnaxion.worlds.services.personas import bridge_username_for_release

class PersonaAlignmentError(RuntimeError):
    pass

# Only the populated domain/auxiliary tables in the incident; reject new
# populated tables rather than infer meaning of a JSON field or a raw ID.
DOMAIN = frozenset({'ethikos_demoscenarioimport','ethikos_ethikosargument','ethikos_ethikoscategory',
                    'ethikos_ethikostopic','kollective_intelligence_expertisecategory'})
AUX = frozenset({'expertise_category','rating_visibility_setting','user_ethics_score',
                 'user_expertise_score','vote_modality'})
PHYSICAL = frozenset({('ethikos_ethikosargument','user_id'),('ethikos_ethikostopic','created_by_id'),
                      ('user_ethics_score','user_id'),('user_expertise_score','user_id'),
                      ('rating_visibility_setting','user_id')})
LEDGER = 'ethikos_demoscenarioimport'
LEDGER_TYPES = ('user','ekoh_ethics_score')  # ethics PK IS user_id; expertise PK is not
KNOWN_TYPES = frozenset({'user','category','topic','stance','argument','consultation','consultation_vote',
                         'consultation_result','impact_item','ekoh_expertise_score','ekoh_ethics_score',
                         'smart_vote_source_binding'})
COPY_FIELDS = ('email','name','account_type','is_klone','is_ethikos_elite','is_active','avatar')


def q(name):
    return connection.ops.quote_name(name)


def check(condition, message):
    if not condition:
        raise PersonaAlignmentError(message)


def hash_object(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest()


def reverse_mapping(mapping):
    check(all(type(k) is int and type(v) is int and k>0 and v>0 for k,v in mapping.items()), 'invalid_bridge_ids')
    check(len(set(mapping.values())) == len(mapping) and not set(mapping) & set(mapping.values()), 'non_bijective_or_reused_bridge')
    return {v:k for k,v in mapping.items()}


def bridges(release, *, current):
    records = list(WorldPersonaBridge.objects.filter(release=release).select_related('persona','bridge_user').order_by('persona_id'))
    ids = {b.bridge_user_id for b in records}
    check(len(ids)==len(records),'duplicate_bridge_ids')
    if current:
        check(set(WorldPersona.objects.filter(world_id=release.world_id).values_list('pk',flat=True)) == {b.persona_id for b in records}, 'incomplete_stable_personas')
    for b in records:
        u=b.bridge_user
        check(b.persona.world_id==release.world_id,'foreign_persona')
        check(not current or b.persona.bridge_user_id==u.pk,'stale_stable_persona')
        check(not WorldPersonaBridge.objects.filter(bridge_user_id=u.pk).exclude(release=release).exists(), 'shared_bridge_user')
        check(not WorldPersona.objects.filter(bridge_user_id=u.pk).exclude(pk=b.persona_id).exists(), 'foreign_stable_bridge')
        check(not u.is_staff and not u.is_superuser and not u.has_usable_password() and not u.groups.exists() and not u.user_permissions.exists(), 'privileged_or_interactive_bridge')
        check(not u.avatar and not u.profile_artwork_id,'bridge_media_requires_owner_review')
        # A bridge is never a separate real member principal. Do not infer
        # permission copying for this recovery.
        from konnaxion.worlds.models import WorldMembership
        check(not WorldMembership.objects.filter(user_id=u.pk).exists(), 'bridge_membership_requires_owner_review')
    return records


def bridge_digest(records):
    # Local report contains only a digest, never credential/metadata contents.
    return hash_object([(b.persona_id,b.persona.source_key,b.persona.persona_type,b.bridge_user_id,
                         b.display_name,b.metadata_json,b.persona.bridge_user_id,
                         b.persona.display_name,b.persona.metadata_json,
                         b.bridge_user.username,[str(getattr(b.bridge_user,f)) for f in COPY_FIELDS]) for b in records])


def mapping_for(source, target):
    check(source.world_id==target.world_id and target.parent_release_id==source.pk and source.pk!=target.pk,
          'not_same_world_successor')
    old={b.persona_id:b for b in bridges(source,current=True)}
    new={b.persona_id:b for b in bridges(target,current=False)}
    check(old.keys()==new.keys(),'persona_set_changed')
    mapping={}
    for key,b in old.items():
        n=new[key]; u=b.bridge_user; v=n.bridge_user
        check(b.display_name==n.display_name and b.metadata_json==n.metadata_json,'persona_metadata_changed')
        check(all(getattr(u,f)==getattr(v,f) for f in COPY_FIELDS),'bridge_fields_changed')
        requested=(b.metadata_json or {}).get('requested_username')
        if not requested:
            requested=u.username.split('__',1)[-1] if '__' in u.username else u.username
        check(v.username==bridge_username_for_release(world_id=target.world_id,release_id=target.pk,
                                                       source_key=b.persona.source_key,requested_username=str(requested)), 'invalid_target_bridge_name')
        mapping[u.pk]=v.pk
    reverse_mapping(mapping)
    return mapping


def relation_rules(sn, *, domain):
    """Physical FK discovery plus owner-typed ledger semantics."""
    schema.validate_schema_name(sn)
    user=get_user_model(); control=getattr(settings,'KONNAXION_CONTROL_SCHEMA','public')
    rules=[]
    with connection.cursor() as c:
        c.execute('''SELECT child.relname, a.attname, pa.attname, cardinality(f.conkey), cardinality(f.confkey)
                     FROM pg_constraint f JOIN pg_class child ON child.oid=f.conrelid
                     JOIN pg_namespace ns ON ns.oid=child.relnamespace
                     JOIN pg_class parent ON parent.oid=f.confrelid
                     JOIN pg_namespace pn ON pn.oid=parent.relnamespace
                     JOIN pg_attribute a ON a.attrelid=child.oid AND a.attnum=f.conkey[1]
                     JOIN pg_attribute pa ON pa.attrelid=parent.oid AND pa.attnum=f.confkey[1]
                     WHERE f.contype='f' AND ns.nspname=%s AND pn.nspname=%s AND parent.relname=%s''',
                  [sn,control,user._meta.db_table])
        for table,col,parent,n,m in c.fetchall():
            check(n==m==1 and parent==user._meta.pk.column,'unsupported_auth_fk_shape')
            rules.append((table,col,False))
        if domain:
            check(LEDGER in schema._base_tables(sn),'missing_demo_ledger')
            c.execute(f'SELECT DISTINCT object_type FROM {q(sn)}.{q(LEDGER)}')
            check({v[0] for v in c.fetchall()} <= KNOWN_TYPES,'unknown_demo_ledger_type')
            rules.append((LEDGER,'object_id',True))
    return sorted(set(rules))


def condition(col, typed, prefix=''):
    return (f'{prefix}object_type IN (%s,%s) AND ' if typed else '') + f'{prefix}{q(col)} = ANY(%s)'


def params(ids, typed):
    return [*LEDGER_TYPES,list(ids)] if typed else [list(ids)]


def inspect_plane(sn, *, domain, allowed_ids, forbidden_ids=()):
    """Return all owner-approved reference counts, reject undeclared populated data."""
    allowed=set(allowed_ids); forbidden=set(forbidden_ids)
    foreign=set(WorldPersonaBridge.objects.exclude(bridge_user_id__in=allowed).values_list('bridge_user_id',flat=True))|forbidden
    counts={}
    with connection.cursor() as c:
        for table in schema._base_tables(sn):
            if table not in (DOMAIN if domain else AUX):
                c.execute(f'SELECT EXISTS(SELECT 1 FROM {q(sn)}.{q(table)})')
                check(not c.fetchone()[0],'unreviewed_populated_table:'+table)
        rules=relation_rules(sn,domain=domain)
        expected={pair for pair in PHYSICAL if pair[0] in (DOMAIN if domain else AUX)}
        check(expected <= {(t,col) for t,col,typed in rules if not typed},'expected_physical_fk_missing')
        for table,col,typed in rules:
            where=condition(col,typed)
            ref=f'{q(sn)}.{q(table)}'
            if foreign:
                c.execute(f'SELECT EXISTS(SELECT 1 FROM {ref} WHERE {where})',params(foreign,typed))
                check(not c.fetchone()[0],'foreign_release_bridge_reference:'+table+'.'+col)
            if not allowed: continue
            c.execute(f'SELECT count(*) FROM {ref} WHERE {where}',params(allowed,typed))
            n=c.fetchone()[0]
            if n:
                check(typed or (table,col) in PHYSICAL,'unapproved_bridge_reference:'+table+'.'+col)
                counts[table+'.'+col]=n
        if domain:
            # Typed ledger IDs must point to the source release persona and, for
            # ethics scores, to its own auxiliary score. Non-persona records are
            # not assumed transferable by this narrow incident repair.
            c.execute(f'SELECT count(*) FROM {q(sn)}.{q(LEDGER)} WHERE object_type IN (%s,%s) AND NOT (object_id = ANY(%s))', [*LEDGER_TYPES,list(allowed)])
            check(c.fetchone()[0]==0,'unreviewed_demo_ledger_identity')
    return counts


def check_ledger_score_targets(release):
    with connection.cursor() as c:
        c.execute(f"SELECT count(*) FROM {q(release.domain_schema)}.{q(LEDGER)} l "
                  f"WHERE l.object_type=%s AND NOT EXISTS (SELECT 1 FROM {q(release.ekoh_schema)}.user_ethics_score s WHERE s.user_id=l.object_id)", ['ekoh_ethics_score'])
        check(c.fetchone()[0]==0,'dangling_typed_ethics_score_reference')


def inspect_source(source):
    records=bridges(source,current=True); ids={b.bridge_user_id for b in records}
    counts=[inspect_plane(source.domain_schema,domain=True,allowed_ids=ids),
            inspect_plane(source.ekoh_schema,domain=False,allowed_ids=ids)]
    check_ledger_score_targets(source)
    return {'bridges':len(records),'bridge_sha256':bridge_digest(records),'domain_refs':counts[0],'auxiliary_refs':counts[1]}


def remap_recovery(source, target, mapping):
    check(connection.in_atomic_block,'recovery_requires_transaction')
    check(target.status==WorldRelease.STATUS_BUILDING and source.status==WorldRelease.STATUS_CURRENT,'invalid_recovery_status')
    check(mapping==mapping_for(source,target),'mapping_not_owner_verified')
    # Before changing target rows, check the source and every physical/typed
    # target rule. Source ids are permitted only in this transient copy.
    source_counts=inspect_source(source)
    totals=[]
    for sn,domain,key in ((target.domain_schema,True,'domain_refs'),(target.ekoh_schema,False,'auxiliary_refs')):
        # The copied rows still reference source bridge accounts, which are
        # exclusively allowed here until all replacements complete.
        check(inspect_plane(sn,domain=domain,allowed_ids=mapping)==source_counts[key],'copied_reference_counts_changed')
        total=0
        with connection.cursor() as c:
            for table,col,typed in relation_rules(sn,domain=domain):
                if not typed and (table,col) not in PHYSICAL: continue
                for old,new in sorted(mapping.items()):
                    c.execute(f'UPDATE {q(sn)}.{q(table)} SET {q(col)}=%s WHERE '+condition(col,typed),[new,*params([old],typed)])
                    total+=c.rowcount
        check(total==sum(source_counts[key].values()),'remap_row_count_mismatch')
        check(inspect_plane(sn,domain=domain,allowed_ids=mapping.values(),forbidden_ids=mapping)==source_counts[key], 'target_reference_counts_changed')
        totals.append(total)
    check_ledger_score_targets(target)
    return tuple(totals)


def normalized_fingerprints(sn, *, domain, mapping):
    """Fingerprint complete rows after inverse mapping of exact owner fields.

    JSONB is only used for deterministic comparison, never persisted. Free
    text, labels, provenance and all other columns remain unchanged.
    """
    schema.validate_schema_name(sn)
    result={}; rules=relation_rules(sn,domain=domain)
    with connection.cursor() as c:
        for table in schema._base_tables(sn):
            expr='to_jsonb(t)'; args=[]
            for t,col,typed in rules:
                if t!=table or (not typed and (t,col) not in PHYSICAL) or not mapping: continue
                keys=list(mapping); values=list(mapping.values())
                expr += (f' || CASE WHEN {condition(col,typed,"t.")} THEN jsonb_build_object(%s::text,'
                         f'(%s::bigint[])[array_position(%s::bigint[],t.{q(col)}::bigint)]) ELSE \'{{}}\'::jsonb END')
                args.extend([*params(keys,typed),col,values,keys])
            c.execute(f"SELECT encode(sha256(convert_to(({expr})::text,'UTF8')),'hex') FROM {q(sn)}.{q(table)} t ORDER BY 1",args)
            h=hashlib.sha256(); n=0
            while batch:=c.fetchmany(1024):
                for (value,) in batch: h.update(value.encode('ascii')); n+=1
            result[table]={'rows':n,'sha256':h.hexdigest()}
    return result


def verify_alignment(source,target,expected):
    check(inspect_source(source)==expected,'source_persona_state_changed')
    mapping=mapping_for(source,target); inverse=reverse_mapping(mapping)
    check_ledger_score_targets(target)
    for src,dst,domain,key in ((source.domain_schema,target.domain_schema,True,'domain_refs'),(source.ekoh_schema,target.ekoh_schema,False,'auxiliary_refs')):
        check(inspect_plane(dst,domain=domain,allowed_ids=mapping.values(),forbidden_ids=mapping)==expected[key],'target_reference_counts_changed')
        before=normalized_fingerprints(src,domain=domain,mapping={})
        after=normalized_fingerprints(dst,domain=domain,mapping=inverse)
        check(all(after.get(t)==v for t,v in before.items()),'normalized_retained_rows_changed')
    return {'bridges':len(mapping),'references':sum(expected['domain_refs'].values())+sum(expected['auxiliary_refs'].values())}
