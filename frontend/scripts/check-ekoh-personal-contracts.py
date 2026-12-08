"""Cross-language contract check: actual frontend serializer -> backend validators."""
import json
from pathlib import Path
import subprocess
import sys

repo = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo / 'backend'))
from konnaxion.ekoh.services.experience_input import validate_command as experience
from konnaxion.ekoh.services.competence_input import validate_command as competence
from konnaxion.ekoh.services.consent_input import normalize_terms
from konnaxion.ekoh.services.expertise_lens import validate_lens, measure
from konnaxion.ekoh.services.discovery_query import validate_query
from datetime import date

raw = subprocess.check_output(['node', str(repo / 'frontend/scripts/test-ekoh-personal.cjs'), '--fixtures'], cwd=repo / 'frontend')
fixtures = json.loads(raw)
assert experience(fixtures['experience'])[0] == 1
rev, withdrawn, comp = competence(fixtures['competence'])
assert rev == 2 and not withdrawn
terms = normalize_terms(fixtures['consent'])
assert terms['resource_revision'] == 2 and terms['purpose'] == 'calculation'
lens = validate_lens(fixtures['lens'])
assert measure(comp['valuations'][0], 'quality', lens, date(2026, 12, 7))[1] == 0
assert measure(comp['valuations'][1], 'expertise', lens, date(2026, 12, 7))[1] != 0
assert validate_query(fixtures['discovery'])['offset'] == 25
assert validate_query(fixtures['searchRefs'])['lens'] is None
print('PASS: six actual frontend payloads accepted by backend validators; explicit zero and method preserved')
