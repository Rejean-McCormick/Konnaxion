"""Materialize an authorized collective report under the existing source binding."""
from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

from django.utils import timezone

from konnaxion.ekoh.db import ekoh_smartvote_db_scope
from konnaxion.ethikos.models import EthikosTopic
from konnaxion.smart_vote.models import SourceConsultationBinding
from konnaxion.smart_vote.services.publication import correction
from konnaxion.smart_vote.services.reading_service import _build_ethikos_topic_reading


def publish(topic_id, *, policy, conclusions, recommendations, recipients,
            supersedes=None, reason=""):
    """Operator-only. Keep membership, decision reasons and delivery targets private."""
    if policy.get("context") not in ("government", "enterprise", "community"):
        raise ValueError("A declared consultation context is required.")
    if not all(isinstance(v, list) for v in (conclusions, recommendations, recipients)):
        raise ValueError("Lists are required.")
    if not all(isinstance(v, str) and v.strip()
               for v in [*conclusions, *recommendations, *recipients]):
        raise ValueError("Only nonempty text entries are permitted.")
    if not isinstance(reason, str):
        raise ValueError("An appeal reason must be text.")
    if any(v.startswith("user:") and (not v[5:].isdigit() or str(int(v[5:])) != v[5:])
           for v in recipients):
        raise ValueError("Use canonical user IDs for internal delivery.")
    if any(key in policy for key in ("published_groups", "public_reports", "receipts")):
        raise ValueError("Publication history is server-owned.")
    if not recipients:
        raise ValueError("Register at least one recipient for future corrections.")
    policy = deepcopy(policy)
    policy["public_aggregates"] = True
    with ekoh_smartvote_db_scope():
        topic = EthikosTopic.objects.select_for_update().get(pk=topic_id)
        if topic.status != EthikosTopic.CLOSED:
            raise ValueError("Seal the topic before publication.")
        binding = SourceConsultationBinding.objects.select_for_update().get(
            source_type="ethikos_topic", source_id=str(topic_id)
        )
        metadata = deepcopy(binding.metadata_json or {})
        history = metadata.setdefault("public_reports", [])
        previous = history[-1] if history else None
        if (previous and supersedes != previous["public"]["id"]) or (not previous and supersedes):
            raise ValueError("The current approved report must be the predecessor.")
        if previous and not reason.strip():
            raise ValueError("A correction needs an approved reason.")
        if previous and previous["context"] != policy["context"]:
            raise ValueError("A correction cannot change the authority context.")
        policy["published_groups"] = [list(group) for group in dict.fromkeys(
            tuple(group) for item in history for group in item["groups"]
        )]
        metadata["reading_policy"] = policy
        binding.metadata_json = metadata
        binding.save(update_fields=["metadata_json", "updated_at"])
        candidate, groups = _build_ethikos_topic_reading(topic_id, materialize=True)
        if not groups:
            raise ValueError("No aggregate satisfies the disclosure rules.")
        report = {
            "id": str(uuid4()), "topic": str(topic_id),
            "issued_at": timezone.now().isoformat(),
            "authority": "advisory" if policy["context"] == "government" else "informational",
            "conclusions": conclusions, "recommendations": recommendations,
            "results": candidate,
        }
        delivery = []
        if previous:
            change = correction(previous["public"], report, reason=reason,
                                recipients=previous["recipients"])
            delivery = change.pop("recipients")
            if change["kind"] == "note":
                metadata.setdefault("review_notes", []).append(change)
                metadata["reading_policy"] = previous["policy"]
                binding.metadata_json = metadata
                binding.save(update_fields=["metadata_json", "updated_at"])
                return {"kind": "note", "report": previous["public"]["id"]}
            # Reasons can contain personally identifying appeal details.
            metadata.setdefault("review_notes", []).append(deepcopy(change))
            report["revision"] = {k: v for k, v in change.items() if k != "reason"}
        # Do not recursively copy all previous membership sets into every version.
        policy.pop("published_groups")
        history.append({"public": report, "groups": groups, "context": policy["context"],
                        "policy": policy, "recipients": sorted(set(recipients) | set(delivery)),
                        "pending_delivery": delivery})
        binding.metadata_json = metadata
        binding.save(update_fields=["metadata_json", "updated_at"])
        return {"kind": "rectification" if previous else "publication",
                "report": report["id"], "pending_delivery": delivery}

