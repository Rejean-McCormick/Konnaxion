"""Deterministic, offline ESCO reference enrichment; no person data or scoring.

All keys are relative to the ESCO URI base. Published, derived and AI-authored
paths remain distinct. Only primary source anchors feed occupation signatures:
there is no recursive propagation of inferred mappings.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re

from .domains import BASE, BROADER, ISCED, KNOWLEDGE, TYPE, taxonomy_codes
from .etf import ISCO, TRANSITIVE, load_rows, occupation_result, reference
from .indirect import KNOW_HOW, FORWARD, INVERSE, ASSOCIATIONS

POLICY = 'esco-domain-enrichment/1'
REUSE = BASE + 'model#skillReuseLevel'
PREDICATES = (TYPE, REUSE, BROADER, TRANSITIVE, *FORWARD, *INVERSE)


def short(uri):
    return uri.removeprefix(BASE)


def load_proposals():
    return json.loads(Path(__file__).with_name('family_proposals_1_2_1.json').read_text(encoding='utf-8'))


def build(concepts, edges, associations, *, bundled, proposals, etf_rows=None):
    """Inputs are same-release concept rows, edges and association objects.

    concepts: {relative_uri: (kind,status)}; edges: iterable of
    (relative_source, full_predicate, relative_target); associations:
    (relative_uri, relative_source, relative_target, full_predicate).
    """
    released = {u for u,(k,s) in concepts.items() if k=='skill' and s=='released'}
    occupations = {u for u,(k,s) in concepts.items() if k=='occupation' and s=='released'}
    codes = {u.split('/')[-1] for u,(k,s) in concepts.items() if k=='isced-f_category'
             and re.fullmatch(r'isced-f/[0-9]{2,4}',u)}
    props = defaultdict(lambda: defaultdict(set))
    for s,p,t in edges:
        if p in PREDICATES:
            props[s][p].add(t)
    for group,rule in proposals.items():
        if (concepts.get(group) not in (('skill_category','released'), ('skill','released'))
                or (rule.get('scope') != 'individual' and props[group][TYPE])
                or (rule.get('scope') == 'individual' and group not in released)
                or not set(rule['codes']) <= codes):
            raise ValueError('Unresolved family proposal: '+group)
    knowledge = {u for u in released if props[u][TYPE]=={short(KNOWLEDGE)}}
    knowhow = {u for u in released if props[u][TYPE]=={short(KNOW_HOW)}}
    # Collapse semantic links but retain every RDF representation separately.
    links = defaultdict(set)
    def add(s,t,relation,form):
        if (s in occupations and t in released) or (s in knowhow and t in knowledge):
            links[s,t,relation].add(form)
    for s,ps in props.items():
        for p,ts in ps.items():
            if p in FORWARD:
                for t in ts: add(s,t,FORWARD[p],(s,p,t,''))
            elif p in INVERSE:
                for t in ts: add(t,s,INVERSE[p],(s,p,t,''))
    for aid,s,t,p in associations:
        if p in ASSOCIATIONS: add(s,t,ASSOCIATIONS[p],(s,p,t,aid))
    by_source=defaultdict(list); by_skill=defaultdict(list)
    for (s,t,r),forms in sorted(links.items()):
        item={'target':t,'relation':r,'rdf':sorted(forms)}
        by_source[s].append(item)
        if s in occupations: by_skill[t].append((s,r))
    direct={u: sorted(t.split('/')[-1] for t in props[u][BROADER] if t.startswith('isced-f/')) for u in knowledge}
    anchors={}; records={}; baseline=set()
    for u in sorted(released):
        paths=[]; candidates=set()
        if u in knowledge:
            for c in direct[u]:
                paths.append({'predicate':BROADER,'target':'isced-f/'+c,'code':c,'in_reference':c in codes})
                if c in codes: candidates.add(c)
            if candidates & bundled: baseline.add(u)
            state='published_direct' if candidates else ''
        elif u in knowhow:
            for link in by_source[u]:
                for c in direct[link['target']]:
                    paths.append({'knowledge':link['target'],'relation':link['relation'], 'representations': sorted({form[1] for form in link['rdf']}), 'association_refs':sorted({form[3] for form in link['rdf'] if form[3]}),
                                  'predicate':BROADER,'target':'isced-f/'+c,'code':c,'in_reference':c in codes})
                    if c in codes: candidates.add(c)
            if candidates & bundled: baseline.add(u)
            state='published_indirect_candidate' if candidates else ''
        else: state='ambiguous_type'
        if candidates: anchors[u]=candidates
        records[u]={'state':state,'candidate_codes':sorted(candidates),'source_paths':paths}
    # Occupational signatures are derived solely from published anchors.
    etf_rows=load_rows() if etf_rows is None else etf_rows
    profiles={}
    for u in sorted(occupations):
        edges_isco=[(p,BASE+t,concepts.get(t,('',))[0]=='isco_category')
                    for p in (BROADER,TRANSITIVE) for t in props[u][p] if t.startswith(short(ISCO))]
        etf=occupation_result(BASE+u,'released',edges_isco,rows=etf_rows,codes=codes)
        support=defaultdict(lambda: defaultdict(set))
        for link in by_source[u]:
            for c in anchors.get(link['target'],()): support[c][link['relation']].add(link['target'])
        signature=[{'code':c,'essential':sorted(v['essential']),'optional':sorted(v['optional'])}
                   for c,v in sorted(support.items())]
        profiles[u]={'state':etf['state'],'isco_unit_code':etf.get('isco_unit_code'),
                     'isco_link_kind':etf.get('isco_link_kind'),'broad_codes':etf['broad_candidate_codes'],
                     'matched_level':etf.get('matched_level'),'isco_paths':etf['isco_paths'],
                     'signature':signature}
    # Resolve only previously unclassified concepts; family proposals remain
    # candidates. Do not learn from our own inferred results.
    for u,r in records.items():
        if r['candidate_codes'] or r['state']=='ambiguous_type': continue
        hierarchy=[]; family=[]
        for parent in sorted(props[u][BROADER]):
            if parent in anchors and ((u in knowledge and parent in knowledge) or (u in knowhow and parent in knowhow)):
                hierarchy.append({'parent':parent,'predicate':BROADER,'codes':sorted(anchors[parent])})
            rule=proposals.get(parent)
            if rule and rule.get('scope') != 'individual' and (u in knowhow or rule.get('language_descendants')):
                family.append({'parent':parent,'predicate':BROADER,**rule})
            # Only the explicit language groups allow one extra hierarchy hop.
            # The intervening named-language node must be released knowledge.
            if parent in knowledge:
                for grandparent in sorted(props[parent][BROADER]):
                    rule=proposals.get(grandparent)
                    if rule and rule.get('language_descendants'):
                        family.append({'parent':grandparent,'via':parent,'predicate':BROADER,**rule})
        individual=proposals.get(u)
        if individual and individual.get('scope')=='individual':
            family.append({'concept':u,**individual})
        r['hierarchy_paths']=hierarchy; r['family_proposals']=family
        if hierarchy:
            r['state']='hierarchy_candidate'; r['candidate_codes']=sorted({c for p in hierarchy for c in p['codes']})
        elif family:
            r['state']='ai_concept_candidate' if any(p.get('scope')=='individual' for p in family) else 'ai_family_candidate'; r['candidate_codes']=sorted({c for p in family for c in p['codes']})
        # Each occupation gets one vote per domain, with essential anchors
        # separate. ETF broad candidates are never promoted to detailed codes.
        votes=defaultdict(set); broad=defaultdict(set); essential=defaultdict(set)
        occ_refs=sorted(set(by_skill[u]))
        for occ,relation in occ_refs:
            profile=profiles[occ]
            for c in profile['broad_codes']: broad[c].add(occ)
            for s in profile['signature']:
                if s['essential']:
                    votes[s['code']].add(occ)
                    if relation=='essential': essential[s['code']].add(occ)
        counts={c:len(v) for c,v in votes.items()}
        best=max(counts.values(),default=0)
        top=sorted(c for c,n in counts.items() if n==best)
        r['occupation_context']={'linked_occupations':len({o for o,_ in occ_refs}),
                                 'occupation_refs':occ_refs[:5],
                                 'occupation_refs_truncated':len(occ_refs)>5,
                                 'top_signature_codes':top,
                                 'top_support':[{'code':c,'occupation_count':len(votes[c]),'essential_task_count':len(essential[c]),'support_examples':sorted(votes[c])[:3], 'essential_task_examples':sorted(essential[c])[:3]} for c in top],
                                 'etf_broad_codes':sorted(broad)}
        reuse=props[u][REUSE]
        r['reuse_levels']=sorted(reuse)
        if r['candidate_codes']: continue
        n=r['occupation_context']['linked_occupations']
        # Explicit heuristic, not statistical probability. Non-transversal
        # skills only, >=2 occupations, >=80% agreement and an essential
        # task link. Ties are context rather than an arbitrary choice.
        if (reuse in ({'skill-reuse-level/sector-specific'},{'skill-reuse-level/occupation-specific'})
                and len(top)==1 and best>=2 and best*5>=n*4 and essential[top[0]]):
            r['state']='occupation_derived_candidate'; r['candidate_codes']=top
        elif top or broad:
            r['state']='context_required'
            r['reason']='Occupational domains are contextual suggestions; task meaning must select the domain.'
        else:
            r['state']='requires_task_context'
            r['reason']='No domain anchor or occupational context; generic task requires its object and setting.'
    for r in records.values():
        if r['state']=='ambiguous_type': r['reason']='ESCO skill type is absent or ambiguous; no inference.'
        r['bundled_codes']=sorted(set(r['candidate_codes']) & bundled)
        r['reference_only_codes']=sorted(set(r['candidate_codes']) - bundled)
    # Compact delivery: the complete anchor lists are reproducible from the
    # same-release graph. Keep counts and three stable examples per relation.
    for profile in profiles.values():
        for domain in profile['signature']:
            for relation in ('essential','optional'):
                values=domain[relation]
                domain[relation+'_count']=len(values)
                domain[relation]=values[:3]
    coverage={'released_skills':len(released),'released_occupations':len(occupations),
              'baseline_gc1':len(baseline),'reference_codes':len(codes),
              'states':dict(sorted(Counter(r['state'] for r in records.values()).items())),
              'with_candidates':sum(bool(r['candidate_codes']) for r in records.values()),
              'with_detailed_candidate':sum(any(len(c)==4 for c in r['candidate_codes']) for r in records.values()),
              'only_broad_or_narrow_candidates':sum(bool(r['candidate_codes']) and not any(len(c)==4 for c in r['candidate_codes']) for r in records.values()),
              'with_context_only':sum(r['state']=='context_required' for r in records.values()),
              'without_candidate_or_context':sum(r['state'] in ('ambiguous_type','requires_task_context') for r in records.values()),
              'with_bundled_candidate':sum(bool(r['bundled_codes']) for r in records.values()),
              'with_reference_only_code':sum(bool(r['reference_only_codes']) for r in records.values()),
              'occupation_isco_states':dict(sorted(Counter(r['isco_link_kind'] or r['state'] for r in profiles.values()).items())),
              'occupation_etf_states':dict(sorted(Counter(r['state'] for r in profiles.values()).items())),
              'occupations_with_signature':sum(bool(p['signature']) for p in profiles.values()),
              'score_eligible':False}
    return {'policy':POLICY,'uri_base':BASE,'reference_codes':sorted(codes),
            'bundled_taxonomy_codes':sorted(bundled),'etf_reference':reference(),
            'coverage':coverage,'skills':records,'occupations':profiles,'score_eligible':False}
