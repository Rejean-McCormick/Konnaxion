from copy import deepcopy
from uuid import uuid4

from django.test import TestCase, override_settings
from django.utils import timezone

from konnaxion.ethikos.models import (
    DecisionRecord, InteractionEmission, OrgoImpactPublication, OrgoReconsideration,
)
from konnaxion.integrations.interaction_kernel.contracts import build_decision_execute_envelope
from konnaxion.integrations.interaction_kernel.fingerprint import request_fingerprint
from konnaxion.integrations.interaction_kernel.jcs import sha256_jcs
from konnaxion.integrations.interaction_kernel.services import decision_artifact_payload
from konnaxion.worlds.runtime import WorldRuntime, reset_world_runtime, set_world_runtime


ORG = "60f51ca2-c845-45aa-bc7e-2c62e53dfc5a"
URL = "/api/integrations/ik/konnaxion/interactions/"


@override_settings(IK_ORGO_INBOUND_TOKEN="test-only", IK_ORGO_ALLOWED_ORGANIZATION=ORG,
                   KONNAXION_WORLDS_ENFORCE_SCOPED_API=True)
class ReconsiderationTests(TestCase):
    def setUp(self):
        ctx = WorldRuntime(2, "universe", 7, "test-world", 11, 3, "test_domain", "test_ekoh")
        token = set_world_runtime(ctx)
        self.addCleanup(reset_world_runtime, token)
        now = timezone.now()
        self.decision = DecisionRecord.objects.create(
            status=DecisionRecord.STATUS_PUBLISHED, title="Synthetic decision",
            closed_at=now, published_at=now,
        )
        self.decision.published_payload = decision_artifact_payload(self.decision)
        self.decision.artifact_digest = sha256_jcs(self.decision.published_payload)
        self.decision.save()
        command = build_decision_execute_envelope(
            decision_id=str(self.decision.pk), revision=str(self.decision.revision),
            artifact_digest=self.decision.artifact_digest, target_organization=ORG,
            source_world=ctx.world_key, source_release=ctx.release_number,
        )
        signal = str(uuid4())
        fingerprint = request_fingerprint(command)
        accepted = {
            "specversion": "ik/1.1", "record_type": "receipt", "status": "accepted",
            "id": str(uuid4()), "time": now.isoformat(), "retryable": False,
            "interaction_id": command["id"], "correlation_id": command["correlation_id"],
            "source": command["target"], "target": command["source"],
            "external_reference": f"orgo:signal:{signal}",
            "data": {"signal_id": signal, "workflow_version_id": str(uuid4()), "request_fingerprint": fingerprint},
        }
        self.emission = InteractionEmission.objects.create(
            interaction_id=command["id"], profile_id=command["profile"]["id"], profile_version="1.0.0",
            target_system="orgo", target_organization=ORG, target_world=ctx.world_key,
            subject_type="decision", subject_id=str(self.decision.pk), idempotency_key=command["idempotency_key"],
            request_fingerprint=fingerprint, envelope_json=command, status=InteractionEmission.STATUS_ACCEPTED,
            acceptance_receipt_json=accepted,
        )
        event_id = str(uuid4())
        self.event = {
            "specversion": "ik/1.1", "id": event_id, "class": "event", "time": now.isoformat(),
            "profile": {"id": "operational.reconsideration.recommended", "version": "1.0.0"},
            "source": command["target"], "target": {**command["source"], "organization": ORG},
            "subject": command["subject"], "causation_id": command["id"],
            "correlation_id": command["correlation_id"], "idempotency_key": f"{ORG}:{event_id}",
            "data": {"reason_codes": ["review"], "summary": "Review only", "authority_effect": "none"},
            "artifact_refs": [], "response": {"acceptance_receipt": True, "final_receipt": False},
        }

    def send(self, event, expected=202, token="test-only", header=None):
        response = self.client.post(
            URL, event, content_type="application/json", HTTP_AUTHORIZATION="Bearer " + token,
            HTTP_IDEMPOTENCY_KEY=header or event.get("idempotency_key", event["id"]),
        )
        self.assertEqual(response.status_code, expected, response.content)
        return response.json()

    def test_admission_and_replay_leave_the_decision_untouched(self):
        decision = DecisionRecord.objects.values().get(pk=self.decision.pk)
        emission = InteractionEmission.objects.values().get(pk=self.emission.pk)
        receipt = self.send(self.event)
        self.assertEqual(receipt["status"], "accepted")
        self.assertEqual(receipt["external_reference"], "orgo:reconsideration:" + self.event["id"])
        self.assertEqual(receipt["source"], self.event["target"])
        self.assertEqual(receipt["target"], self.event["source"])
        self.assertEqual(receipt["data"], {"authority_effect": "none"})
        self.assertEqual(receipt, self.send(self.event))
        self.assertEqual(OrgoReconsideration.objects.get().receipt_json, receipt)
        self.assertEqual(DecisionRecord.objects.values().get(pk=self.decision.pk), decision)
        self.assertEqual(InteractionEmission.objects.values().get(pk=self.emission.pk), emission)
        self.assertEqual(OrgoImpactPublication.objects.count(), 0)

    def test_identity_conflict_at_both_keys(self):
        self.send(self.event)
        self.send({**self.event, "id": str(uuid4())}, 409)
        self.send({**self.event, "idempotency_key": "changed"}, 409)
        self.send({**self.event, "data": {"reason_codes": ["other"], "authority_effect": "none"}}, 409)
        self.send(self.event, 409, header="changed")
        self.assertEqual(OrgoReconsideration.objects.count(), 1)

    def test_invalid_contract_cannot_bypass_validation_on_replay(self):
        self.send(self.event)
        for change in (
            {"authority": {"kind": "governance-mandate"}}, {"governance": {}},
            {"response": {"final_receipt": True}}, {"target": None},
            {"data": {"reason_codes": [], "authority_effect": "none"}},
            {"data": {"reason_codes": ["review"], "authority_effect": "reopen"}},
            {"data": {"reason_codes": ["a" * 161], "authority_effect": "none"}},
            {"data": {"reason_codes": ["review"], "authority_effect": "none", "decision": "open"}},
            {"data": {"reason_codes": ["review"], "authority_effect": "none", "summary": "a" * 5001}},
            {"class": "command"}, {"time": "2026-01-01"}, {"artifact_refs": [{}]},
        ):
            with self.subTest(field=next(iter(change))):
                self.send({**self.event, **change}, 400)
        self.assertEqual(OrgoReconsideration.objects.count(), 1)

    def test_unbound_context_or_false_causality_never_persists(self):
        self.send(self.event, 401, token="bad")
        with override_settings(IK_ORGO_ALLOWED_ORGANIZATION=""):
            self.send(self.event, 403)
        for change in (
            {"source": {**self.event["source"], "organization": str(uuid4())}},
            {"source": {**self.event["source"], "world": "foreign"}},
            {"target": {**self.event["target"], "organization": str(uuid4())}},
            {"target": {**self.event["target"], "release": "2"}},
            {"causation_id": str(uuid4())}, {"correlation_id": "foreign"},
            {"subject": {"type": "decision", "id": "9000"}},
        ):
            self.send({**self.event, **change}, 403)
        self.assertFalse(OrgoReconsideration.objects.exists())

    def test_missing_or_invalid_receipt_and_changed_decision(self):
        self.emission.status = InteractionEmission.STATUS_SENDING
        self.emission.save()
        self.assertTrue(self.send(self.event, 503)["retryable"])
        self.emission.status = InteractionEmission.STATUS_ACCEPTED
        receipt = deepcopy(self.emission.acceptance_receipt_json)
        self.emission.acceptance_receipt_json = {}
        self.emission.save()
        self.send(self.event, 403)
        self.emission.acceptance_receipt_json = receipt
        self.emission.save()
        self.decision.revision += 1
        self.decision.save()
        self.send(self.event, 403)
        self.assertFalse(OrgoReconsideration.objects.exists())

    def test_optional_idempotency_key_uses_event_identity(self):
        self.event.pop("idempotency_key")
        self.event.pop("response")
        self.assertEqual(self.send(self.event), self.send(self.event))
        self.assertEqual(OrgoReconsideration.objects.get().idempotency_key, self.event["id"])

    def test_mandate_completion_must_match_its_own_acceptance(self):
        self.emission.status = InteractionEmission.STATUS_SUCCEEDED
        receipt = deepcopy(self.emission.acceptance_receipt_json)
        receipt.update(status="succeeded", id=str(uuid4()))
        receipt["data"]["acceptance_id"] = str(uuid4())
        self.emission.final_receipt_json = receipt
        self.emission.save()
        self.send(self.event, 403)
        receipt["data"]["acceptance_id"] = self.emission.acceptance_receipt_json["id"]
        self.emission.save()
        self.send(self.event)
        self.assertEqual(OrgoReconsideration.objects.count(), 1)

    def test_duplicate_json_key_refused_before_dispatch(self):
        response = self.client.post(
            URL, '{"class":"command","class":"event"}', content_type="application/json",
            HTTP_AUTHORIZATION="Bearer test-only",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "IK_INVALID_ENVELOPE")

    def test_scope_cannot_be_replaced_by_inbound_metadata(self):
        with override_settings(IK_KONNAXION_UNIVERSE="foreign"):
            self.send(self.event, 403)
        with override_settings(IK_KONNAXION_WORLD="foreign"):
            self.send(self.event, 403)
        with override_settings(IK_KONNAXION_RELEASE="7"):
            self.send(self.event, 403)
        self.assertFalse(OrgoReconsideration.objects.exists())
