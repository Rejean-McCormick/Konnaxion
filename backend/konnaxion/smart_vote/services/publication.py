"""Publication of collective readings. Raw inclusion sets stay on the private side."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, Mapping


@dataclass(frozen=True)
class Reading:
    key: str
    participants: frozenset[int]
    result: dict


def releasable(
    previous: Iterable[frozenset[int]], proposed: Iterable[Reading], *, minimum: int = 10,
) -> list[Reading]:
    """Keep each nonempty intersection and difference above the disclosure floor.

    Earlier releases are part of the partition even if their public URLs were
    withdrawn. Candidates are considered in declared priority order. Rejecting
    a lens exposes neither the number nor the IDs of excluded participants.
    """
    if type(minimum) is not int or minimum < 10:
        raise ValueError("Minimum public cohort size is ten.")
    blocks: list[frozenset[int]] = []
    for group in previous:
        blocks = _split(blocks, group)
    accepted = []
    for lens in proposed:
        if not lens.participants:
            continue
        partition = _split(blocks, lens.participants)
        if any(len(block) < minimum for block in partition):
            continue
        blocks = partition
        accepted.append(lens)
    return accepted


def _split(blocks: list[frozenset[int]], group: frozenset[int]) -> list[frozenset[int]]:
    result = []
    unclassified = group
    for block in blocks:
        result.extend(part for part in (block & group, block - group) if part)
        unclassified -= block
    if unclassified:
        result.append(unclassified)
    return result


def group_reading(
    key: str, values: Mapping[int, Decimal], eligible: Iterable[int],
    weights: Mapping[int, Decimal] | None = None,
) -> Reading:
    """Missing attributes cannot qualify a person for the filtered reading."""
    ids = frozenset(eligible).intersection(values)
    if weights is not None:
        ids = frozenset(i for i in ids if weights.get(i, Decimal(0)) > 0)
    totals = {"support": Decimal(0), "oppose": Decimal(0), "neutral": Decimal(0)}
    for i in ids:
        value = values[i]
        weight = Decimal(1) if weights is None else weights[i]
        totals["support" if value > 0 else "oppose" if value < 0 else "neutral"] += weight
    total = sum(totals.values())
    result = {"participant_count": len(ids), "weighted": weights is not None}
    if total:
        result.update({name + "_share": float(amount / total) for name, amount in totals.items()})
    return Reading(key, ids, result)


def correction(previous: dict, current: dict, *, reason: str, recipients: Iterable[str]) -> dict:
    """A correction is a new artifact. The original remains independently readable."""
    if not reason.strip():
        raise ValueError("An accepted appeal requires a reason.")
    if current["topic"] != previous["topic"]:
        raise ValueError("An appeal cannot change the topic.")
    changed = {field for field in ("conclusions", "recommendations")
               if previous[field] != current[field]}
    return {
        "kind": "rectification" if changed else "note",
        "supersedes": previous["id"],
        "changed_fields": sorted(changed),
        "reason": reason.strip(),
        "recipients": sorted(set(recipients)) if changed else [],
        "before": {k: previous[k] for k in sorted(changed)},
        "after": {k: current[k] for k in sorted(changed)},
    }

