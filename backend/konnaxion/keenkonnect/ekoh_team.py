"""Explicit project-owner decision consuming authorized C04 projections, no dossier storage."""
import re
from django.db import connection, transaction
from rest_framework.response import Response
from konnaxion.worlds.runtime import get_world_runtime
from konnaxion.ekoh.views.experience import PrivateDossierView, dossier_json
from konnaxion.ekoh.services.experience_dossier import personal_scope, DossierUnavailable
from konnaxion.ekoh.services.expertise_discovery import discover
from konnaxion.ekoh.services.discovery_query import validate_query
from konnaxion.ekoh.services.source_contracts import ContractError
from .models import Project, ProjectTeam
from .school_access import SCHOOL_CATEGORY

FORMAT='keenkonnect.ekoh-team/1'
QUERY_FIELDS={'format','esco_release','occupation_refs','skill_refs','knowledge_refs','locale','limit','offset'}

def validate_command(body):
    if not isinstance(body,dict) or set(body)!={'format','scope','project_id','roles','confirm_participation'} or body['format']!=FORMAT or body['confirm_participation'] is not True:
        raise ContractError('invalid_team_decision')
    scope=body['scope']
    if not isinstance(scope,dict) or set(scope)!={'owner_id','world_id','release_id'} or any(type(v) is not int or v<=0 for v in scope.values()):
        raise ContractError('invalid_team_scope')
    if type(body['project_id']) is not int or body['project_id']<=0:
        raise ContractError('invalid_project')
    roles=body['roles']
    if not isinstance(roles,list) or not 1<=len(roles)<=6:
        raise ContractError('invalid_team_roles')
    keys=set()
    for role in roles:
        if not isinstance(role,dict) or set(role)!={'person_key','query'}:
            raise ContractError('invalid_team_role')
        key=role['person_key'];q=role['query']
        if not isinstance(key,str) or not re.fullmatch(r'[a-f0-9]{64}',key) or key in keys:
            raise ContractError('invalid_team_person')
        keys.add(key)
        if not isinstance(q,dict) or set(q)-QUERY_FIELDS or q.get('limit')!=50 or q.get('offset')!=0:
            raise ContractError('invalid_team_query')
        validate_query(q)
    return body

def domain_ready():
    runtime=get_world_runtime()
    with connection.cursor() as cur:
        for model in (Project,ProjectTeam):
            cur.execute("""SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                           WHERE c.oid=to_regclass(%s) AND c.relkind IN ('r','p')""",[model._meta.db_table])
            if cur.fetchone()!=(runtime.domain_schema,):
                raise DossierUnavailable()

def eligible_projects(scope):
    return Project.objects.filter(creator_id=scope['owner_id'],status__in=(Project.Status.IDEA,Project.Status.INPROGRESS)).exclude(category__iexact=SCHOOL_CATEGORY)

def resolve_people(request, roles):
    people=[]
    for row in roles:
        result=discover(request,row['query'])
        if result.get('format')!='ekoh.expertise-discovery/1' or result.get('lens') is not None or result.get('next_offset') is not None or result['total']!=len(result['results']):
            raise ContractError('team_selection_changed')
        matches=[p for p in result['results'] if p['person_key']==row['person_key'] and p['identity']['level']=='public']
        if len(matches)!=1:
            raise ContractError('team_selection_changed')
        uid=matches[0]['identity'].get('user_id')
        if type(uid) is not int or uid<=0 or uid in people:
            raise ContractError('team_selection_changed')
        people.append(uid)
    return people

class EkohTeamView(PrivateDossierView):
    def handle_exception(self,exc):
        if isinstance(exc,ContractError) and str(exc) in ('team_selection_changed','discovery_selection_changed','team_scope_changed'):
            return Response({'code':str(exc)},status=409)
        return super().handle_exception(exc)

    def get(self,request):
        with personal_scope(request) as scope:
            domain_ready()
            rows=list(eligible_projects(scope).order_by('title','pk').values('id','title','status')[:101])
            if len(rows)>100:
                raise ContractError('team_project_limit')
            return Response({'format':FORMAT,'scope':scope,'projects':rows})

    def post(self,request):
        if request.content_type.split(';',1)[0].strip().lower()!='application/json':
            return Response({'code':'JSON_REQUIRED'},status=415)
        body=validate_command(dossier_json(request))
        with personal_scope(request) as scope, transaction.atomic():
            if scope!=body['scope']:
                raise ContractError('team_scope_changed')
            domain_ready()
            project=eligible_projects(scope).select_for_update().filter(pk=body['project_id']).first()
            if project is None:
                return Response({'code':'PROJECT_NOT_AVAILABLE'},status=404)
            # Recheck every selection before writing anything. No caller-supplied
            # user ids, scores, anonymous aliases, source grants or dossier text.
            people=resolve_people(request,body['roles'])
            if scope['owner_id'] in people:
                raise ContractError('team_selection_changed')
            # Second full revalidation before the transaction writes. This also
            # checks consent expiry and confidentiality during earlier searches.
            if resolve_people(request,body['roles'])!=people:
                raise ContractError('team_selection_changed')
            added=0
            for uid in people:
                _,created=ProjectTeam.objects.get_or_create(project=project,user_id=uid,defaults={'role':ProjectTeam.Role.COLLABORATOR})
                added+=int(created)
            return Response({'format':FORMAT,'project_id':project.pk,'scope':scope,
                             'selected_count':len(people),'added_count':added,'existing_count':len(people)-added,
                             'tasks_created':0,'invitations_sent':False})
