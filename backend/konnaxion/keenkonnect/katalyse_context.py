"""Owner-authenticated minimal project context for a read-only Katalyse handoff.

Not an IK profile, delegated identity, admission, or authorization to change
project state. Membership and physical World schema are checked on every read.
"""
import hashlib
import json
from django.db import connection
from django.conf import settings
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework import status
from konnaxion.worlds.runtime import get_world_runtime
from konnaxion.security_controls import user_can_participate_project
from .models import Project, ProjectTeam

def canonical(o):
    return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

def project_context(request,view):
    u=request.user
    runtime=get_world_runtime()
    if (not getattr(u,'is_authenticated',False) or not getattr(u,'is_active',False)
        or getattr(u,'account_type',None)!='human' or getattr(u,'is_klone',True)
        or getattr(request,'world_actor_user',None) is not None
        or getattr(request,'world_persona',None) is not None
        or runtime is None or getattr(request,'world_runtime',None)!=runtime):
        raise PermissionDenied('Authenticated human in an active World required.')
    # No fallback to public tables or a different release, even if the ORM can read them.
    if connection.vendor!='postgresql' or getattr(settings,'KONNAXION_CONTROL_SCHEMA','public')!='public':
        return Response({'code':'WORLD_CONTEXT_UNAVAILABLE'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
    with connection.cursor() as cur:
        for table,expected in ((Project._meta.db_table,runtime.domain_schema),
                               (ProjectTeam._meta.db_table,runtime.domain_schema)):
            cur.execute("""SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                           WHERE c.oid=to_regclass(%s) AND c.relkind IN ('r','p')""",[table])
            if cur.fetchone()!=(expected,):
                return Response({'code':'WORLD_CONTEXT_UNAVAILABLE'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
    p=view.get_object()
    if not user_can_participate_project(u,p):
        raise PermissionDenied('Project membership required.')
    body={'format':'konnaxion.katalyse-context-preview/1','authority':'konnaxion',
          'universe':runtime.universe_key,'world':runtime.world_key,'release_id':runtime.release_id,
          'project_id':str(p.pk),'title':p.title,'status':p.status,
          'updated_at':p.updated_at.isoformat(),'read_only':True,'delegation':False}
    return Response({'context':body,'digest':'sha256:'+hashlib.sha256(canonical(body).encode()).hexdigest()},
                    headers={'Cache-Control':'private, no-store'})
