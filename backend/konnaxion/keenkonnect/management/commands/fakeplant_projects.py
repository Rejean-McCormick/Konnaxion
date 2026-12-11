"""Materialize canonical fictional keenKonnect fixtures into active FakePlant Worlds."""
import hashlib,json
from collections import defaultdict
from datetime import date
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand,CommandError
from django.db import connection
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from konnaxion.worlds.models import World,WorldRelease,WorldPersonaBridge
from konnaxion.worlds.runtime import WorldRuntime
from konnaxion.worlds.db import world_db_scope
from konnaxion.worlds.services.schema import assert_runtime_schema_ready
from konnaxion.keenkonnect.models import Project,ProjectTeam,ProjectResource,ProjectMessage,ProjectTask

MODELS=(Project,ProjectTeam,ProjectResource,ProjectMessage,ProjectTask)
def load(root):
    m=json.loads((root/'MANIFEST.json').read_text(encoding='utf-8-sig'))
    d={}
    for f in ('keenkonnect.json','employes.json'):
        b=(root/f).read_bytes()
        if hashlib.sha256(b).hexdigest()!=m['sha256'][f]:raise CommandError('Fixture digest mismatch: '+f)
        d[f]=json.loads(b)
    return d['keenkonnect.json'],{p['id']:p for p in d['employes.json']['employees']}

def protected(u):
    return u is not None and u.is_klone and not u.is_staff and not u.is_superuser and not u.has_usable_password() and not u.can_interactive_login

def need_ids(group,children):
    ids=set()
    for p in group:
        for t in children['teams'][p['id']]:ids.add(t['person_id'])
        for m in children['messages'][p['id']]:ids.add(m['author_id'])
        for t in children['tasks'][p['id']]:ids.add(t['assignee_id'])
    return ids

def index(data):
    groups=defaultdict(list);kids={k:defaultdict(list) for k in ('teams','resources','messages','tasks')}
    for p in data['projects']:
        if not p['fictional'] or p['world_key'].startswith('fp-'):raise CommandError('Unexpected source project')
        groups['fp-'+p['world_key']].append(p)
    for k,rows in kids.items():
        for x in data[k]:rows[x['project_id']].append(x)
    return groups,kids

def mapping(world,people,ids):
    U=get_user_model();usernames={people[i]['username']:i for i in ids}
    result={}
    # Prefer the existing release bridge for a scenario participant if it matches.
    for b in WorldPersonaBridge.objects.filter(release_id=world.current_release_id,persona__world=world).select_related('bridge_user'):
        name=(b.metadata_json or {}).get('requested_username')
        if name in usernames and protected(b.bridge_user):
            result[usernames[name]]=b.bridge_user
    for u in U.objects.filter(username__in=usernames):
        if protected(u) and u.email==people[usernames[u.username]]['email']:
            result.setdefault(usernames[u.username],u)
    return result

def runtime_for(w):
    r=w.current_release
    return WorldRuntime(universe_id=w.universe_id,universe_key='fakeplant',world_id=w.pk,world_key=w.key,
                        release_id=r.pk,release_number=r.release_number,domain_schema=r.domain_schema,
                        ekoh_schema=r.ekoh_schema,is_dirty=r.is_dirty)

def ensure_tables(rt):
    with connection.cursor() as c:
        for model in MODELS:
            c.execute("""SELECT n.nspname FROM pg_class t JOIN pg_namespace n ON n.oid=t.relnamespace
                         WHERE t.oid=to_regclass(%s) AND t.relkind IN ('r','p')""",[model._meta.db_table])
            if c.fetchone()!=(rt.domain_schema,):raise CommandError('Wrong physical schema: '+model._meta.db_table)

def by_marker(model,marker,**filters):
    qs=model.objects.filter(description__contains=marker,**filters)
    obj=qs.first()
    if obj is not None and qs.count()!=1:raise CommandError('Duplicate source marker: '+marker)
    return obj

class Command(BaseCommand):
    help='Materialize 29 fictional keenKonnect projects; active FakePlant releases only. Replay preserves existing work.'
    def add_arguments(self,p):
        p.add_argument('--apply',action='store_true')
        p.add_argument('--operator',default='')
        p.add_argument('--fixture',type=Path)
    def handle(self,*args,**options):
        if connection.vendor!='postgresql':raise CommandError('Expected PostgreSQL World data plane')
        root=options['fixture'] or (Path(settings.BASE_DIR).parent.parent/'Konnaxion_Worlds'/'universes'/'fakeplant'/'fixture')
        data,people=load(root);groups,kids=index(data)
        if len(groups)!=6:raise CommandError('Expected six FakePlant Worlds')
        worlds={w.key:w for w in World.objects.filter(universe__key='fakeplant',key__in=groups,status='active').select_related('current_release')}
        if set(worlds)!=set(groups) or any(not w.current_release_id for w in worlds.values()):raise CommandError('FakePlant active releases absent')
        U=get_user_model();operator=None
        if options['operator']:
            operator=U.objects.filter(username=options['operator'],is_active=True,is_klone=False,account_type='human').first()
            if operator is None:raise CommandError('Operator is not an active human account')
        # Use the established canonical identity importer only when necessary.
        maps={key:mapping(w,people,need_ids(groups[key],kids)) for key,w in worlds.items()}
        missing={key:need_ids(groups[key],kids)-set(maps[key]) for key in groups}
        if any(missing.values()):
            self.stdout.write('Synthetic identity bindings missing: '+str(sum(map(len,missing.values()))))
            if options['apply']:
                call_command('fakeplant_people',apply=True,confirm_fakeplant=True)
                maps={key:mapping(w,people,need_ids(groups[key],kids)) for key,w in worlds.items()}
                if any(need_ids(groups[key],kids)-set(maps[key]) for key in groups):raise CommandError('Missing synthetic identity after native provisioning')
        summary=[]
        for key,group in sorted(groups.items()):
            w=worlds[key];rt=runtime_for(w);assert_runtime_schema_ready(rt)
            counts={k:sum(len(kids[k][p['id']]) for p in group) for k in kids}
            report={'world':key,'release':rt.release_id,'projects':len(group),**counts,'created':0,'atlas_project_id':None}
            with world_db_scope(rt):
                ensure_tables(rt)
                if not options['apply']:
                    report['existing_projects']=Project.objects.count()
                else:
                    # Serialize against changes to the active pointer; each World commits separately.
                    locked=World.objects.select_for_update().get(pk=w.pk)
                    if locked.current_release_id!=rt.release_id:raise CommandError('Active release changed')
                    users=maps[key]
                    def create(model,**fields):
                        obj=model.objects.create(**fields);report['created']+=1;return obj
                    for row in group:
                        sid=row['id'];marker='[FakePlant source: '+sid+']'
                        team=kids['teams'][sid]
                        owner=next(t for t in team if t['role']=='owner')
                        project=by_marker(Project,marker)
                        if project is None:
                            project=create(Project,title=row['title'],description=row['description']+'\n\n'+marker,
                                           creator=users[owner['person_id']],category=row['category'],status=row['status'])
                            Project.objects.filter(pk=project.pk).update(created_at=parse_datetime(row['created_at']))
                        for t in team:
                            _,made=ProjectTeam.objects.get_or_create(project=project,user=users[t['person_id']],defaults={'role':t['role']})
                            report['created']+=int(made)
                        for r in kids['resources'][sid]:
                            tag='[FakePlant source: '+r['id']+']'
                            if by_marker(ProjectResource,tag,project=project) is None:
                                create(ProjectResource,project=project,title=r['title'],description=tag+'\nReference: '+r['reference']+'\nLicense: '+r['license']+'\nSource verified: '+str(r['verified']),
                                       external_url='',file_type='document',version=r['version'],uploaded_by=users[owner['person_id']])
                        for m in kids['messages'][sid]:
                            at=parse_datetime(m['at'].replace('T010:', 'T10:').replace('T011:', 'T11:'));author=users[m['author_id']]
                            if not ProjectMessage.objects.filter(project=project,author=author,content=m['content'],created_at=at).exists():
                                msg=create(ProjectMessage,project=project,author=author,content=m['content'])
                                ProjectMessage.objects.filter(pk=msg.pk).update(created_at=at)
                        for pos,t in enumerate(kids['tasks'][sid]):
                            tag='[FakePlant source: '+t['id']+']'
                            if by_marker(ProjectTask,tag,project=project) is None:
                                create(ProjectTask,project=project,title=t['title'],description=tag,status=t['status'],assignee=users[t['assignee_id']],
                                       due_date=date.fromisoformat(t['due_date']) if t.get('due_date') else None,order=pos)
                        if sid=='KCP-REV-PLANS':
                            report['atlas_project_id']=project.pk
                            if operator and not (operator.is_staff or operator.is_superuser or project.creator_id==operator.pk):
                                _,made=ProjectTeam.objects.get_or_create(project=project,user=operator,defaults={'role':'collaborator'})
                                report['created']+=int(made)
                    if report['created']:
                        WorldRelease.objects.filter(pk=rt.release_id).update(is_dirty=True,dirty_since=timezone.now())
                self.stdout.write(json.dumps(report,ensure_ascii=True))
            summary.append(report)
        self.stdout.write('FAKEPLANT_PROJECTS_'+('PASS' if options['apply'] else 'PLAN')+' '+json.dumps({'worlds':len(summary),'projects':sum(x['projects'] for x in summary),'created':sum(x['created'] for x in summary),'atlas_project_id':next((x['atlas_project_id'] for x in summary if x['atlas_project_id'] is not None),None)}))
