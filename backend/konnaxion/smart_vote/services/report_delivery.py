"""Authenticated, topic-local delivery of published Smart Vote corrections."""
from __future__ import annotations

from django.utils import timezone

from konnaxion.ekoh.db import ekoh_smartvote_db_scope
from konnaxion.smart_vote.models import SourceConsultationBinding


def _recipient(user):
    if not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        raise PermissionError("An active recipient is required.")
    return f"user:{user.pk}"


def _source(topic_id):
    return SourceConsultationBinding.objects.filter(
        source_type="ethikos_topic", source_id=str(topic_id)
    )


def notices(topic_id, user):
    recipient = _recipient(user)
    with ekoh_smartvote_db_scope():
        binding = _source(topic_id).first()
        if binding is None:
            return []
        history = binding.metadata_json.get("public_reports", [])
        return [
            {"id": item["public"]["id"], "issued_at": item["public"]["issued_at"],
             "supersedes": item["public"]["revision"]["supersedes"],
             "acknowledged_at": item.get("receipts", {}).get(recipient)}
            for item in history if "revision" in item["public"] and recipient in item["recipients"]
        ]


def acknowledge(topic_id, report_id, user):
    recipient = _recipient(user)
    with ekoh_smartvote_db_scope():
        binding = _source(topic_id).select_for_update().first()
        if not binding:
            return None
        for item in binding.metadata_json.get("public_reports", []):
            report = item["public"]
            if report["id"] != str(report_id) or "revision" not in report:
                continue
            if recipient not in item["recipients"]:
                return None
            receipts = item.setdefault("receipts", {})
            if recipient in receipts:
                return receipts[recipient]
            if recipient not in item.get("pending_delivery", []):
                return None
            receipts[recipient] = timezone.now().isoformat()
            item["pending_delivery"].remove(recipient)
            binding.save(update_fields=["metadata_json", "updated_at"])
            return receipts[recipient]
        return None

