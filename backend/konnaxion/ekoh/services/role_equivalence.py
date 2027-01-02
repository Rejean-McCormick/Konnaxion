"""Conservative equivalence checks for volunteer selection, separate from EkoH scores."""
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Equivalence:
    issuer: str
    local_authority: str
    skill: str
    practical_exam: str
    permitted_roles: frozenset[str]
    confidence: str
    valid_until: date


def assess_eligibility(*, approved_rules: list[Equivalence], issuer: str,
                       local_authority: str, skill: str, role: str, exam: str,
                       verified: bool, available: bool, today: date,
                       supervision_allowed: bool = False) -> str:
    if not available:
        return "unavailable"
    if not verified:
        return "practical_check"
    matching = [rule for rule in approved_rules if rule.issuer == issuer
                and rule.local_authority == local_authority and rule.skill == skill
                and role in rule.permitted_roles and rule.practical_exam == exam
                and rule.valid_until >= today]
    if len(matching) != 1:
        return "practical_check"
    if matching[0].confidence == "confirmed":
        return "eligible"
    if matching[0].confidence == "provisional" and supervision_allowed:
        return "supervised"
    return "practical_check"



def select_volunteers(*, candidates, approved_rules, local_authority, skill, role, today):
    """Return an Orgo-ready queue from verified, opted-in profiles.

    Source evidence stays in EkoH. Only approved local assessments of the
    same practical exercise can influence the order of the queue.
    """
    eligible = []
    follow_up = {}
    for record in candidates:
        user = record["orgo_user_id"]
        if user in follow_up or any(row[1] == user for row in eligible):
            raise ValueError("A volunteer must have one verified profile per exercise.")
        state = assess_eligibility(
            approved_rules=approved_rules, issuer=record["issuer"],
            local_authority=local_authority, skill=skill, role=role,
            exam=record["exam"], verified=record["verified"] is True,
            available=record["available"] is True, today=today,
            supervision_allowed=record.get("supervision_allowed") is True,
        )
        score = record.get("local_assessment")
        if state == "eligible" and type(score) in (float, int) and 0 <= score <= 1:
            eligible.append((-score, user))
        else:
            follow_up[user] = "practical_check" if state == "eligible" else state
    return {"candidates": [user for _, user in sorted(eligible)], "follow_up": follow_up}
