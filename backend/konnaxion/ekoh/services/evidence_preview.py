"""Internal, read-only evidence selection for the existing EkoH scorer.

Not a wire format or admission API. Only an owner-authorized server adapter
may construct these inputs after verifying subject, native revisions, proof,
validation, processing permission and domain applicability. Catalogue
candidates, declarations and task-completion events are NOT such inputs.
There is deliberately no metric aggregation or score write in this module.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Iterable, Mapping

AXES = ('quality', 'expertise', 'frequency')


@dataclass(frozen=True, order=True)
class PreviewScope:
    world_id: int
    release_id: int
    subject_id: int
    domain_code: str

    def __post_init__(self):
        if any(type(x) is not int or x <= 0 for x in
               (self.world_id, self.release_id, self.subject_id)):
            raise ValueError('Explicit positive World, release and subject required')
        if not isinstance(self.domain_code, str) or len(self.domain_code) not in (2, 3, 4) or not self.domain_code.isascii() or not self.domain_code.isdigit():
            raise ValueError('Exact CITE-F code required')


@dataclass(frozen=True, order=True)
class EvidenceSelection:
    scope: PreviewScope
    # Opaque, fully qualified owner-native identities, not client labels.
    proof_id: str
    proof_revision: str
    assertion_id: str
    assertion_revision: str
    validation_ref: str
    processing_grant_ref: str

    def __post_init__(self):
        for value in (self.proof_id, self.proof_revision, self.assertion_id,
                      self.assertion_revision, self.validation_ref,
                      self.processing_grant_ref):
            if not isinstance(value, str) or not value.strip():
                raise ValueError('Exact native references required')


@dataclass(frozen=True)
class EvidencePreview:
    scope: PreviewScope
    state: str
    # One entry per proof; multiple authorized assertion paths are retained.
    selected: tuple[tuple[EvidenceSelection, ...], ...]
    removed: tuple[EvidenceSelection, ...]
    reason: str
    score_eligible: bool = False


def _scoped_rows(scope: PreviewScope, rows: Iterable[EvidenceSelection]):
    unique = set()
    for row in rows:
        if not isinstance(row, EvidenceSelection) or row.scope != scope:
            raise ValueError('Evidence belongs to another subject, World, release or domain')
        unique.add(row)
    return unique


def preview_candidates(scope: PreviewScope, *, current: Iterable[EvidenceSelection],
                       previously_counted: Iterable[EvidenceSelection],
                       installed_codes: Iterable[str]) -> EvidencePreview:
    """Current must be the complete re-authorized selection, not a page/delta.

    Previously counted must come from the contribution ledger, not from an
    untrusted request or the catalogue. An omitted prior path conservatively
    requires reconciliation; this does not imply that all of its credit is gone.
    No runtime adapter or persistent ledger is defined here.
    """
    if scope.domain_code not in frozenset(installed_codes):
        raise ValueError('Domain absent from installed scoring taxonomy')
    now = _scoped_rows(scope, current)
    before = _scoped_rows(scope, previously_counted)
    grouped = {}
    assertion_revisions = {}
    for row in sorted(now):
        paths = grouped.setdefault(row.proof_id, [])
        if paths and paths[0].proof_revision != row.proof_revision:
            raise ValueError('Conflicting current proof revisions')
        revision = assertion_revisions.setdefault(row.assertion_id, row.assertion_revision)
        if revision != row.assertion_revision:
            raise ValueError('Conflicting current assertion revisions')
        paths.append(row)
    selected = tuple(tuple(grouped[key]) for key in sorted(grouped))
    removed = tuple(sorted(before - now))
    if removed:
        state, reason = 'withdrawal_requires_reconciliation', 'prior_selection_changed'
    elif not selected:
        state, reason = 'no_eligible_input', 'no_admissible_evidence'
    else:
        state, reason = 'incomplete', 'measurement_policy_not_adopted'
    return EvidencePreview(scope, state, selected, removed, reason)


def normalized_metrics(values: Mapping[str, object]) -> dict[str, Decimal]:
    """Validate precomputed normalized axes; never infer them from evidence.

    A future adopted measurement policy can use this boundary before calling
    the existing scorer. It does not authorize scoring.
    """
    if set(values) != set(AXES):
        raise ValueError('Exactly quality, expertise and frequency required')
    result = {}
    for axis in AXES:
        value = values[axis]
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal, str)):
            raise ValueError(f'Invalid normalized metric: {axis}')
        try:
            number = Decimal(str(value))
        except InvalidOperation as exc:
            raise ValueError(f'Invalid normalized metric: {axis}') from exc
        if not number.is_finite() or not Decimal(0) <= number <= Decimal(1):
            raise ValueError(f'Out-of-range normalized metric: {axis}')
        result[axis] = number
    return result
