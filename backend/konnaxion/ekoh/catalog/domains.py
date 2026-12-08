"""Reference classification only; never a grant of personal expertise."""
from pathlib import Path
import json
import re

BASE = 'http://data.europa.eu/esco/'
TYPE = BASE + 'model#skillType'
KNOWLEDGE = BASE + 'skill-type/knowledge'
BROADER = 'http://www.w3.org/2004/02/skos/core#broader'
ISCED = BASE + 'isced-f/'


def taxonomy_codes():
    # Bundled reference profile, not a claim that a World has installed it.
    path = Path(__file__).resolve().parents[1] / 'fixtures' / 'isced_f_2013.json'
    return {row['code'] for row in json.loads(path.read_text(encoding='utf-8'))}


def direct_domains(uri, kind, status, types, targets, codes):
    """Exact direct knowledge-to-domain paths, with explicit unresolved reasons."""
    paths = []
    for target in sorted(set(targets)):
        code = target.removeprefix(ISCED)
        if not target.startswith(ISCED):
            continue
        compatible = bool(re.fullmatch(r'[0-9]{2,4}', code)) and code in codes
        paths.append({'source': uri, 'predicate': BROADER, 'target': target,
                      'code': code, 'in_bundled_taxonomy': compatible})
    if kind != 'skill':
        state = 'not_skill'
    elif status != 'released':
        state = 'historical_or_unreleased'
    elif set(types) != {KNOWLEDGE}:
        state = 'not_unambiguous_knowledge'
    elif not paths:
        state = 'no_direct_path'
    elif not all(path['in_bundled_taxonomy'] for path in paths):
        state = 'unresolved_taxonomy_code'
    elif len(paths) > 1:
        state = 'multiple_direct_domains'
    else:
        state = 'direct_candidate'
    return {'state': state, 'paths': paths, 'score_eligible': False}
