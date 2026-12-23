"""Pure rules shared by the Celery worker and the pinned recovery command."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping
from uuid import UUID

from .fingerprint import request_fingerprint


def delivery_due(status: str, next_attempt_at: datetime | None, now: datetime,
                 *, reconcile: bool = False) -> bool:
    if reconcile:
        if status != "accepted":
            return False
    elif status not in {"queued", "sending", "retrying"}:
        return False
    return next_attempt_at is None or next_attempt_at <= now


def _uuid(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return str(UUID(value)) == value
    except ValueError:
        return False


def matches_intent(row: Any, world: str, release_number: int) -> bool:
    env = row.envelope_json
    if not isinstance(env, dict) or not isinstance(env.get("source"), dict):
        return False
    source = env["source"]
    return (
        env.get("specversion") == "ik/1.1"
        and env.get("profile") == {"id": "governance.decision.execute", "version": "1.0.0"}
        and env.get("id") == str(row.interaction_id)
        and env.get("idempotency_key") == row.idempotency_key
        and source.get("system") == "konnaxion" and source.get("world") == world
        and source.get("release") == str(release_number)
        and request_fingerprint(env) == row.request_fingerprint
    )


def matches_receipt(envelope: Mapping[str, Any], receipt: Any,
                    *, accepted: dict[str, Any] | None = None) -> bool:
    """Check the Orgo binding. A 2xx or a matching decision number is insufficient."""
    if not isinstance(receipt, dict):
        return False
    target = envelope.get("target")
    if not isinstance(target, dict) or target.get("system") != "orgo":
        return False
    source, data = receipt.get("source"), receipt.get("data")
    if not isinstance(source, dict) or not isinstance(data, dict):
        return False
    when = receipt.get("time")
    try:
        if not isinstance(when, str) or datetime.fromisoformat(when).utcoffset() is None:
            return False
    except ValueError:
        return False
    status = receipt.get("status")
    if (receipt.get("specversion") != "ik/1.1" or receipt.get("record_type") != "receipt"
            or not isinstance(receipt.get("id"), str) or not 8 <= len(receipt["id"]) <= 200
            or receipt.get("interaction_id") != envelope.get("id")
            or receipt.get("correlation_id") != envelope.get("correlation_id")
            or source.get("system") != "orgo" or not target.get("organization")
            or source.get("organization") != target["organization"]
            or source.get("world") not in (None, target.get("world"))
            or receipt.get("target", envelope["source"]) != envelope["source"]
            or data.get("request_fingerprint") != request_fingerprint(envelope)
            or not _uuid(data.get("signal_id")) or not _uuid(data.get("workflow_version_id"))
            or receipt.get("external_reference") != f'orgo:signal:{data["signal_id"]}'
            or receipt.get("retryable") is not False or status not in ("accepted", "succeeded", "failed")):
        return False
    if accepted is None:
        return status != "accepted" or _uuid(receipt.get("id"))
    if status == "accepted":
        return receipt == accepted
    return (
        receipt["id"] != accepted.get("id")
        and data.get("acceptance_id") == accepted.get("id")
        and receipt["external_reference"] == accepted.get("external_reference")
        and data["workflow_version_id"] == accepted.get("data", {}).get("workflow_version_id")
    )
