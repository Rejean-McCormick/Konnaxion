"""Minimal FakePlant work handoff. No personal dossiers or cross-owner identity mapping."""
import hashlib
import json
import re
import uuid
from urllib.parse import urlsplit

UNIVERSE='fakeplant'
WORLD='fp-electromecanique-informatique'
ORG='0c2d7244-a0c0-4a10-8f11-0389f275f133'
FORMAT='keenkonnect.orgo-work-source/1'

def need(ok,msg):
    if not ok:raise ValueError(msg)

def stable_json(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

def digest(x):
    return hashlib.sha256(stable_json(x).encode('utf-8')).hexdigest()

def positive(x):
    need(type(x) is int and 0<x<=2**63-1,'Invalid positive ID')
    return x

def plan(scope, project_id, rows, label='1.11'):
    positive(project_id);positive(scope['release_id']);positive(scope['world_id'])
    need(re.fullmatch(r'[1-9]\d*\.[1-9][1-5](?:\.[A-Za-z0-9]+)*',label) is not None,'Invalid Orgo work label')
    need(isinstance(rows,list),'Unknown task list')
    results=[];seen=set()
    for row in rows:
        need(isinstance(row,dict) and 'project' in row,'Missing task parent')
        if str(row['project'])!=str(project_id) or row.get('status')!='todo':continue
        tid=positive(row['id']);need(tid not in seen,'Duplicate source task');seen.add(tid)
        title=row.get('title');need(isinstance(title,str) and 0<len(title.strip())<=200,'Invalid task title')
        source={'format':FORMAT,'universe':UNIVERSE,'world':WORLD,'world_id':scope['world_id'],
                'release_id':scope['release_id'],'project_id':project_id,'project_task_id':tid}
        body={'title':title.strip(),'description':'','label':label,'type':'keenkonnect_project_task',
              'category':'request','source':'api','visibility':'INTERNAL',
              'metadata':{'konnaxion_work_ref':source,
                          'semantic_refs':{'esco_release':'1.2.1','occupation_refs':[],'skill_refs':[],
                                           'knowledge_refs':[],'resolution_status':'unverified'}}}
        # The source key is stable even if work content is edited. Native Orgo
        # command idempotency rejects changed content, rather than creating a duplicate.
        key='kx-work-v1:'+digest(source)
        results.append({'source':source,'body':body,'key':key,'payload_sha256':digest(body)})
    need(0<len(results)<=20,'No open task or more than 20 open tasks; narrow the project scope')
    return sorted(results,key=lambda r:r['source']['project_task_id'])

def orgo_context(data):
    need(isinstance(data,dict) and data.get('organizationId')==ORG,'Orgo tenant mismatch')
    need(sorted(data.get('permissions',[]))==['work:read','work:write'],'Orgo requires exactly work:read and work:write')
    need(data.get('worldKey')==WORLD,'Orgo World context mismatch')
    return True

def receipt(row,item):
    need(row.get('organization_id')==ORG,'Task tenant mismatch')
    try:tid=str(uuid.UUID(row['task_id']))
    except (KeyError,ValueError,TypeError):raise ValueError('Invalid canonical Orgo task ID') from None
    metadata=row.get('metadata')
    need(isinstance(metadata,dict) and metadata.get('konnaxion_work_ref')==item['source'],'Task source mismatch')
    need(type(row.get('revision')) is int and row['revision']>=0,'Missing Orgo revision')
    return {'source_task_id':item['source']['project_task_id'],'orgo_task_id':tid,'revision':row['revision'],
            'status':row.get('status'),'source':item['source'],'payload_sha256':item['payload_sha256']}
