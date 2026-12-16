"""Konnaxion host-side KSM candidate adapter. No Django startup / DB / API.
Location: backend/tools/project_kristal_mosaic.py
Consumes v9 artifacts via the pinned reader; emits native World seed files.
"""
from pathlib import Path
import argparse, copy, importlib.util, json, sys, tempfile, os

def project(doc, output, schema):
    from reader import VERSION, UNIVERSE, require, write
    packs=[];counts={'worlds':0,'actors':0,'topics':0,'arguments':0,'argument_sources':0}
    universe=output/'universes'/UNIVERSE
    for row in doc['worlds']:
        w=row['world'];source=row['source'];key=w['world_key'];e=w['editorial']
        # Mandatory strict identity-only flag required by the host adapter.
        profiles=copy.deepcopy(w['persona_profiles'])
        for pr in profiles.values():pr['knowledge_projection']['runtime_pack_required_for_epistemic_claims']=True
        d={'schema_version':'ethikos-demo-scenario/v3','scenario_key':key,'scenario_title':e['fr']['title'],'mode':'replace_scenario',
           'metadata':{'description':e['fr']['story'],'language':'fr','world_key':key,'universe_key':UNIVERSE,
              'simulation':True,'simulation_only':True,'persona_contract':'kx-world-personas/v1',
              'persona_projection':{'mode':'identity_binding_only','epistemic_authority':'external'},
              'actor_profiles':profiles,'checkpoint_policy':'Static narrative review; not runtime state or attestations.',
              'kristal_source':source,'classification':w['classification'],'knowledge_references':row['knowledge'],'knowledge_gaps':w['knowledge_gaps']},
           'actors':w['actors'],'categories':w['categories'],
           'topics':[s['topic'] for s in w['scenes']],
           'arguments':[a for s in w['scenes'] for a in s['contributions']],
           'argument_sources':[a for s in w['scenes'] for a in s['reference_material']]}
        for field in ('stances','consultations','consultation_votes','impact_items','ekoh_profiles','consultation_relevance','topic_relevance','reading_exclusions'):d[field]=[]
        # Provide contextual references on the first explicitly synthetic contribution.
        # No external assertions are imported as truths, votes, scores or endorsements.
        for link in row['knowledge']:
            d['argument_sources'].append({'key':key+'-context-'+link['slug'],
                'argument':w['scenes'][0]['contributions'][0]['key'],
                'title':link['title'],'citation_text':link['state_ref']+' | '+link['surface_digest'],
                'note':'Kristal de contexte : intégrité de la surface vérifiée, aucune preuve du scénario ni validation de son autorité.'})
        errors=schema.validate_demo_scenario(d);require(not errors,key+' native ethiKos schema: '+str(errors))
        root=universe/'worlds'/key
        write(root/'scenarios/mosaic.json',d)
        # JSON is valid YAML; no dependency or serializer-generated YAML aliases.
        write(root/'world.yaml',{'world_contract':'kx-world-pack/v1','world_key':key,
           'title':e['fr']['title'],'description':e['fr']['story'],'pack_version':VERSION,
           'requires':{'ethikos_scenario_schema':'ethikos-demo-scenario/v3','host_contracts':['kx-world-personas/v1']},
           'scenarios':['scenarios/mosaic.json'],
           'metadata':{'language':'fr','synthetic':True,'release_status':'candidate','kristal_source':source}})
        packs.append({'world_key':key,'seed_pack_key':key,'seed_version':VERSION,'title':e['fr']['title'],'description':e['fr']['story'],'visibility':'private'})
        counts['worlds']+=1
        for k in ('actors','topics','arguments','argument_sources'):counts[k]+=len(d[k])
        print('PASS Konnaxion ethiKos v3:',key,flush=True)
    write(universe/'universe.yaml',{'universe_contract':'kx-universe-pack/v1','universe_key':UNIVERSE,'title':'Koali Scenario Mosaic — 13 Worlds',
        'description':'Démonstrations synthétiques isolées, générées depuis des Kristals; aucun mandat ou effet réel.',
        'pack_version':VERSION,'visibility':'private','default_world':doc['catalog']['default_world'],
        'requires':{'world_contract':'kx-world-pack/v1','host_contracts':['kx-world-personas/v1']},
        'worlds':packs,'relations':[],'subscriptions':[],
        'metadata':{'synthetic':True,'kristal_collection_commitment':doc['collection_commitment'],'release_status':'candidate'}})
    write(output/'projection-receipt.json',{'format':'koali.ksm.projection-receipt/1','target':'Konnaxion','revision':VERSION,
          'source_commitment':doc['collection_commitment'],'counts':counts,'native_validation':'ethikos-demo-scenario/v3','database_writes':False,'activation':False})
    return counts

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--integration',type=Path,required=True,help='Trusted installed Mosaic bridge path (not arbitrary Kristal content)');p.add_argument('--framework',type=Path,required=True);p.add_argument('--host-root',type=Path,help='Explicit host checkout for pre-install qualification');p.add_argument('--knowledge-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    root=a.host_root.resolve() if a.host_root else Path(__file__).resolve().parents[2]
    schema_path=root/'backend/konnaxion/ethikos/demo_import/schema.py'
    spec=importlib.util.spec_from_file_location('native_ethikos_schema',schema_path);schema=importlib.util.module_from_spec(spec);spec.loader.exec_module(schema)
    sys.path.insert(0,str(a.integration.resolve()))
    from reader import load_collection,require
    output=a.output.resolve();require(not output.exists(),'output exists');output.parent.mkdir(parents=True,exist_ok=True)
    doc=load_collection(a.framework,a.knowledge_root)
    with tempfile.TemporaryDirectory(prefix='.ksm-kx-',dir=output.parent) as tmp:
        stage=Path(tmp)/'projection';stage.mkdir();counts=project(doc,stage,schema)
        require(not output.exists(),'output collision');os.rename(stage,output)
    print(json.dumps(counts,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
