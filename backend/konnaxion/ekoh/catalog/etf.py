"""ETF 2022 statistical occupation/education crosswalk, not personal expertise."""
import csv
import hashlib
import io
from pathlib import Path
import re

from .domains import BASE, BROADER

PDF_SHA256 = 'ed3666199fc015a9b179da2ca69450ee53e7aa4c298dfed0187b5c4025dd8b49'
CSV_SHA256 = '58e6a69eefd9b3ea4eaab8d7fd3e69ed3b25582c8669f67c197786c3912ee647'
SOURCE = 'European Training Foundation, Skills mismatch in ETF partner countries, 2022, Appendix C, pp. 105–107 (authors’ own compilation).'
URL = 'https://www.etf.europa.eu/sites/default/files/2022-08/Skills%20Mismatch%20Measurement_final%20report_EN.pdf'
POLICY = 'etf-2022-occupation-context/1'
ISCO = BASE + 'isco/C'


def load_rows():
    raw = Path(__file__).with_name('etf_2022.csv').read_bytes().replace(b'\r\n', b'\n')
    if hashlib.sha256(raw).hexdigest() != CSV_SHA256:
        raise ValueError('ETF crosswalk digest mismatch')
    return list(csv.DictReader(io.StringIO(raw.decode('utf-8'))))


def reference():
    return {'source': SOURCE, 'url': URL, 'pdf_sha256': PDF_SHA256,
            'csv_sha256': CSV_SHA256, 'policy': POLICY,
            'target_edition': 'ISCED-F 2013', 'granularity': 'broad_field',
            'excluded_tables': {'C7': 'title says 2013; body says 1997'}, 'score_eligible': False}


def resolve_isco(code, *, rows=None, codes):
    """Exact C3 first; C5 only when C3 exact absent. Never expand broad domains."""
    if not re.fullmatch(r'[0-9]{4}', code):
        raise ValueError('Expected a four-character ISCO-08 unit group code')
    rows = load_rows() if rows is None else rows
    exact = [r for r in rows if r['table']=='C3' and r['isco_code']==code[:3]]
    coarse = [r for r in rows if r['table'] in ('C3','C5') and r['isco_code']==code[:2]]
    selected = exact or coarse
    positives = sorted({r['isced_code'] for r in selected if r['disposition']=='match'})
    negative = any(r['disposition']=='no_correspondence' for r in selected)
    compatible = [c for c in positives if c in codes]
    if negative and positives:
        state = 'source_conflict'
    elif negative:
        state = 'explicit_no_correspondence'
    elif not positives:
        state = 'not_listed'
    elif len(compatible)!=len(positives):
        state = 'unresolved_taxonomy_code'
    else:
        state = 'context_candidate'
    return {'state': state, 'isco_unit_code': code,
            'matched_level': 3 if exact else 2 if coarse else None,
            'broad_candidate_codes': compatible if state=='context_candidate' else [],
            'published_positive_codes': positives, 'explicit_negative': negative,
            'selected_rows': selected, 'coarser_rows_not_selected': coarse if exact else [],
            'score_eligible': False}


TRANSITIVE = 'http://www.w3.org/2004/02/skos/core#broaderTransitive'


def occupation_result(uri, status, edges, *, rows, codes):
    """Same-release ISCO unit groups, direct or explicitly transitively published.

    A direct and transitive path to the same unit is one unit, not ambiguity.
    Contradictory unit groups are never silently selected. Legacy two-tuples
    are accepted for existing callers (direct predicate).
    """
    triples = {(BROADER, *edge) if len(edge) == 2 else tuple(edge) for edge in edges}
    paths = [{'source': uri, 'predicate': predicate, 'target': target, 'in_catalogue': present}
             for predicate, target, present in sorted(triples)
             if predicate in (BROADER, TRANSITIVE) and target.startswith(ISCO)
             and re.fullmatch(r'[0-9]{4}', target.removeprefix(ISCO))]
    units = {p['target'].removeprefix(ISCO) for p in paths if p['in_catalogue']}
    if status != 'released':
        result = {'state': 'historical_or_unreleased'}
    elif len(units) > 1 or (units and any(not p['in_catalogue'] for p in paths)):
        result = {'state': 'ambiguous_isco_link'}
    elif not units:
        result = {'state': 'no_usable_isco_link'}
    else:
        result = resolve_isco(next(iter(units)), rows=rows, codes=codes)
        result['isco_link_kind'] = 'direct' if any(p['predicate'] == BROADER for p in paths) else 'transitive'
    return {'broad_candidate_codes': [], **result, 'isco_paths': paths, 'score_eligible': False}
