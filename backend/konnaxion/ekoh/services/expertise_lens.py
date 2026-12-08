"""Versioned personal interpretation, not a native proof admission or rating.

v1 consciously accepts self-assessments only; declared mappings are hypotheses.
Never converts task completion, references, difficulty or absent measurements
into numerical expertise. The shared EkoH arithmetic remains the only scorer.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
import hashlib
import json

from .experience_input import _ref, _text
from .source_contracts import ContractError, RELEASE
from .score_math import AXES, combine_normalized_axes

FORMAT = 'ekoh.expertise-lens/1'
READING = 'ekoh.personal-expertise-reading/1'
DIMENSIONS = dict(quality='quality', expertise='mastery', frequency='frequency')
MAPPINGS = ('published_direct', 'published_expanded', 'enriched_single')
MAX_GRANTS = 128


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def fail(code):
    raise ContractError(code)


def number(v):
    # The wire contract accepts finite JSON numbers only, no bool/string coercion.
    if type(v) not in (int, float) or not -10**12 <= v <= 10**12:
        fail('invalid_lens_number')
    return Decimal(str(v))


def validate_lens(obj):
    required = {'format', 'name', 'basis', 'mapping', 'weights', 'scales', 'max_age_days'}
    if not isinstance(obj, dict) or set(obj) != required or obj['format'] != FORMAT:
        fail('invalid_lens_fields')
    if obj['basis'] != 'self_assessed' or obj['mapping'] not in MAPPINGS:
        fail('unsupported_lens_policy')
    age = obj['max_age_days']
    if age is not None and (type(age) is not int or not 1 <= age <= 36525):
        fail('invalid_lens_age')
    weights, scales = obj['weights'], obj['scales']
    if any(not isinstance(x, dict) or set(x) != set(AXES) for x in (weights, scales)):
        fail('invalid_lens_axes')
    if any(type(v) is not int or not 0 <= v <= 100 for v in weights.values()) or not sum(weights.values()):
        fail('invalid_lens_weights')
    result = {}
    for axis, rule in scales.items():
        base = {'method', 'scale', 'semantics'}
        if not isinstance(rule, dict) or not base <= set(rule):
            fail('invalid_lens_scale')
        semantics = rule['semantics']
        if 'unit' in rule:
            base.add('unit')
        if semantics == 'scalar' and set(rule) == base | {'min', 'max'}:
            lo, hi = number(rule['min']), number(rule['max'])
            if lo >= hi:
                fail('invalid_lens_range')
            extra = {'min': rule['min'], 'max': rule['max']}
        elif semantics == 'ordinal' and set(rule) == base | {'values'}:
            vals = rule['values']
            if not isinstance(vals, dict) or not 1 <= len(vals) <= 32:
                fail('invalid_lens_ordinal')
            if any(_text(k) != k or not 0 <= number(v) <= 1 for k, v in vals.items()):
                fail('invalid_lens_ordinal')
            extra = {'values': dict(vals)}
        else:
            fail('invalid_lens_scale')
        result[axis] = {'method': _text(rule['method']), 'scale': _ref(rule['scale']),
                        'semantics': semantics, **extra}
        if 'unit' in rule:
            result[axis]['unit'] = _text(rule['unit'])
    return {'format': FORMAT, 'name': _text(obj['name']), 'basis': 'self_assessed',
            'mapping': obj['mapping'], 'weights': dict(weights), 'scales': result, 'max_age_days': age}


def measure(v, axis, lens, as_of):
    """No guessed scale, unit conversion, authority or mapping from complexity."""
    rule = lens['scales'][axis]
    if (v.get('dimension') != DIMENSIONS[axis] or v.get('basis') != lens['basis']
            or v.get('value_state') != 'known' or v.get('value_semantics') != rule['semantics']
            or v.get('method') != rule['method'] or v.get('scale') != rule['scale']
            or v.get('unit') != rule.get('unit')):
        return None
    try:
        assessed = date.fromisoformat(v['assessed_on'])
        elapsed = (as_of - assessed).days
        if elapsed < 0 or (lens['max_age_days'] is not None and elapsed > lens['max_age_days']):
            return None
        raw = v['value']
        if rule['semantics'] == 'ordinal':
            if not isinstance(raw, str) or raw not in rule['values']:
                return None
            val = number(rule['values'][raw])
        else:
            lo, hi, raw = number(rule['min']), number(rule['max']), number(raw)
            if not lo <= raw <= hi:
                return None
            val = (raw - lo) / (hi - lo)
        return assessed, val
    except (ValueError, TypeError, KeyError, ContractError):
        return None


def select_domain(mapping, mode, installed):
    """Candidate selection only: never infer ancestors or split one claim."""
    if mapping.get('status') != 'released':
        return None
    if mode == 'enriched_single':
        codes = mapping.get('candidate_codes', [])
        if mapping.get('reference_only_codes') or len(codes) != 1 or codes != mapping.get('bundled_codes'):
            return None
    elif mapping.get('state') == 'direct_candidate':
        codes = [p['code'] for p in mapping['paths'] if p['in_bundled_taxonomy']]
    elif mode == 'published_expanded':
        indirect = mapping.get('indirect', {})
        if indirect.get('state') != 'indirect_candidate' or indirect.get('unresolved_codes') or indirect.get('knowledge_without_direct_path'):
            return None
        codes = indirect['candidate_codes']
    else:
        return None
    return codes[0] if len(codes) == 1 and codes[0] in installed else None


def read_profile(lens, projections, mappings, installed, as_of):
    """Trusted server projections only; pure deterministic interpretation.

    One contribution per ESCO URI. Most recent admissible observation per axis;
    differing values on that date are unresolved, not arbitrarily averaged.
    Complete competences only; equal-weight mean per domain, no ancestor credit.
    Retain paths and original authorized valuation records for explanation.
    """
    with localcontext() as ctx:
        ctx.prec = 28
        ctx.rounding = ROUND_HALF_EVEN
        groups = defaultdict(list)
        for p in projections:
            content = p['content']
            if p['resource_type'] != 'competence' or content['esco_release'] != RELEASE:
                continue
            groups[content['uri']].append(p)
        domains = defaultdict(list)
        explanations = []
        for uri, rows in sorted(groups.items()):
            rows = sorted(rows, key=lambda p: p['grant_id'])
            mapping = mappings[uri]
            domain = select_domain(mapping, lens['mapping'], installed)
            latest = {axis: [] for axis in AXES}
            for p in rows:
                for i, v in enumerate(p['content'].get('valuations', [])):
                    for axis in AXES:
                        result = measure(v, axis, lens, as_of)
                        if result is not None:
                            latest[axis].append((*result, p['grant_id'], i, v))
            axes, sources, states = {}, {}, {}
            for axis, values in latest.items():
                if not values:
                    states[axis] = 'not_measured'; continue
                last = max(v[0] for v in values)
                selected = [v for v in values if v[0] == last]
                sources[axis] = [{'grant_id': g, 'valuation_index': i, 'valuation': v,
                                  'normalized': str(n)} for _, n, g, i, v in selected]
                unique = {v[1] for v in selected}
                if len(unique) != 1:
                    states[axis] = 'conflicting_latest'; continue
                axes[axis] = unique.pop()
                states[axis] = 'interpreted'
            state = 'interpreted' if domain and len(axes) == len(AXES) else ('unresolved_domain' if not domain else 'incomplete_metrics')
            explanations.append({'uri': uri, 'domain_code': domain, 'state': state, 'axis_states': states,
                                 'mapping': mapping, 'measurements': sources,
                                 'grants': sorted(p['grant_id'] for p in rows)})
            if state == 'interpreted':
                domains[domain].append((uri, axes))
        total = Decimal(sum(lens['weights'].values()))
        weights = {a: Decimal(lens['weights'][a])/total for a in AXES}
        results = []
        for code, entries in sorted(domains.items()):
            metrics = {a: sum((axes[a] for _, axes in entries), Decimal(0))/len(entries) for a in AXES}
            results.append({'code': code, 'metrics': {a: str(metrics[a]) for a in AXES},
                            'score': str(combine_normalized_axes(metrics, weights)),
                            'competence_uris': [uri for uri, _ in entries]})
        return {'state': 'interpreted' if results else ('no_complete_input' if groups else 'no_eligible_input'), 'domains': results,
                'explanations': explanations, 'normalized_weights': {a: str(v) for a,v in weights.items()}}
