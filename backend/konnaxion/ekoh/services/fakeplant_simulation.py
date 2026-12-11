"""Read-only, release-bound fictitious sharing; no personal or scoring records."""
from functools import lru_cache
import hashlib
import json
import re
from pathlib import Path

from konnaxion.ekoh.catalog.catalogue_refs import lookup_reference_types
from konnaxion.ekoh.catalog.storage import search_catalogue
from konnaxion.ekoh.catalog.domains import BASE
from konnaxion.ekoh.services.experience_dossier import personal_scope, DossierDenied, DossierUnavailable
from konnaxion.ekoh.services.source_contracts import ContractError
from konnaxion.worlds.runtime import get_world_runtime

CAMERA = 'http://data.europa.eu/esco/skill/10cade4f-df4d-4408-8924-5994976fc798'
PIN = '543176d1bf5f3e8fb34fd9b9c53612b7fd58b914bab6a707ae84486d4d84c4ad'
PHASES = ('before', 'shared', 'revoked')


@lru_cache(maxsize=1)
def fixture():
    path = Path(__file__).resolve().parents[1]/'fixtures/fakeplant_expertise_simulation.json'
    try:
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != PIN:
            raise ValueError('Wrong fixture pin')
        data = json.loads(raw)
        if data['format'] != 'ekoh.fakeplant-simulation/1' or data['synthetic'] is not True:
            raise ValueError('Wrong simulation fixture')
        return data
    except (OSError, ValueError, KeyError) as exc:
        raise DossierUnavailable() from exc


def select_profiles(data, world_key, uri, phase):
    """Apply only explicitly scripted sharing and canonical World membership."""
    results = []
    for profile in data['profiles']:
        if world_key not in profile['worlds']:
            continue
        if profile['employee_code']=='FP-E0528' and uri==CAMERA and phase!='shared':
            continue
        matches = []
        for grant in profile['grants']:
            if grant['uri'] != uri or grant['audience'] != 'accessible_fakeplant_world':
                continue
            exp = profile['candidate']['experiences'][grant['experience_ref']]
            if exp['performance_state'] != 'performed_claimed':
                continue
            matches.append({'task':exp['task'], 'context_kind':exp['context']['kind'],
                            'valuations':exp['valuations'], 'experience_ref':grant['experience_ref']})
        if matches:
            results.append({'employee_code':profile['employee_code'],'display_name':profile['alias'],
                            'canonical_name':profile['canonical_name'],'canonical_role':profile['canonical_role'],
                            'matches':matches,'synthetic':True})
    return sorted(results,key=lambda row:row['employee_code'])


def discover_simulation(request, *, uri, locale, phase):
    runtime = get_world_runtime()
    if runtime is None or runtime.universe_key!='fakeplant':
        raise DossierDenied()
    if not isinstance(locale,str) or not re.fullmatch(r'[A-Za-z]{2,8}(?:[-_][A-Za-z0-9]{1,8}){0,3}',locale):
        raise ContractError('invalid_simulation_locale')
    if phase not in PHASES or (uri!=CAMERA and phase!='shared'):
        raise ContractError('invalid_simulation_phase')
    if not isinstance(uri,str) or len(uri)>512 or not uri.startswith(BASE+'skill/'):
        raise ContractError('invalid_simulation_skill')
    # This is the real authenticated viewer and resolved World. No impersonation
    # of a persona and no reads/writes of another person's private dossier.
    with personal_scope(request):
        data=fixture()
        if data['world_releases'].get(runtime.world_key)!=runtime.release_id:
            raise DossierUnavailable()
        refs=lookup_reference_types('1.2.1',[uri])
        ref=refs.get(uri)
        if ref is None or ref[0]!='skill' or ref[1]!='released':
            raise ContractError('unresolved_simulation_skill')
        types=ref[2]
        if types=={BASE+'skill-type/knowledge'}:
            kind='knowledge'
        elif types=={BASE+'skill-type/skill'}:
            kind='know-how'
        else:
            raise ContractError('unresolved_simulation_skill_type')
        vocabulary=search_catalogue(query=uri,locale=locale,kind=kind,version='1.2.1',limit=1)
        if not vocabulary['results']:
            raise ContractError('unresolved_simulation_skill')
        results=select_profiles(data,runtime.world_key,uri,phase)
    return {'format':'ekoh.fakeplant-discovery/1','synthetic':True,'phase':phase,
            'world_id':runtime.world_id,'release_id':runtime.release_id,
            'catalogue':vocabulary['results'][0],'results':results,
            'score_eligible':False,'consent_records_created':False}
