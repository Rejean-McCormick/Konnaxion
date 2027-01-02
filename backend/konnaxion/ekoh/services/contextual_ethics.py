"""Contextual trust modifiers for an explicitly configured Smart Vote reading."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Mapping

_GLOBAL_REASONS = {"identity_fraud", "coordinated_manipulation"}


def _factor(value, maximum=Decimal(1)):
    try:
        n = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid factor") from exc
    if not n.is_finite() or not 0 <= n <= maximum:
        raise ValueError("Factor outside permitted range")
    return n


def contextual_factor(policy: Mapping, user_id: int, domains: set[str], at: datetime) -> Decimal:
    if at.tzinfo is None:
        raise ValueError("A timezone-aware evaluation date is required.")
    factors = [Decimal(1)]
    for decision in policy.get("sanctions", ()):
        if decision["user_id"] != user_id:
            continue
        starts = datetime.fromisoformat(decision["starts_at"])
        ends = datetime.fromisoformat(decision["ends_at"])
        if not starts.tzinfo or not ends.tzinfo or starts >= ends:
            raise ValueError("A sanction needs a bounded interval.")
        if not decision["reason"].strip() or not decision["appeal_ref"].strip():
            raise ValueError("A reason and a review channel are required.")
        if not starts <= at < ends or decision.get("revoked", False):
            continue
        if decision.get("scope", "domain") == "global":
            if decision.get("category") not in _GLOBAL_REASONS:
                raise ValueError("No basis for a global restriction.")
        elif decision.get("scope", "domain") != "domain" or not decision.get("domain"):
            raise ValueError("Specify a domain or an authorized broader scope.")
        elif decision["domain"] not in domains:
            continue
        factors.append(_factor(decision["factor"]))
    return min(factors)


def owner_weight(policy: Mapping, user_id: int) -> Decimal | None:
    if policy.get("context") != "enterprise":
        if policy.get("owner_weights"):
            raise ValueError("Owner adjustments are limited to an enterprise lens.")
        return None
    value = policy.get("owner_weights", {}).get(str(user_id))
    return None if value is None else _factor(value, Decimal("1000000"))

