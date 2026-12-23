"""Offline adapter tests. SQLite row persistence, simulated Django scope, no broker or HTTP."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from konnaxion.integrations.interaction_kernel.contracts import build_decision_execute_envelope
from konnaxion.integrations.interaction_kernel.fingerprint import request_fingerprint
from konnaxion.integrations.interaction_kernel.delivery import matches_receipt


def command(world="alpha", release=3, **extra):
    return build_decision_execute_envelope(
        decision_id="7", revision="1", artifact_digest="a" * 64, target_organization="tenant",
        source_world=world, source_release=release, target_world="shared", **extra,
    )


def acceptance(env):
    signal = str(uuid4())
    return {
        "specversion": "ik/1.1", "record_type": "receipt", "id": str(uuid4()),
        "time": "2026-12-15T18:30:00Z", "interaction_id": env["id"], "status": "accepted",
        "source": {"system": "orgo", "organization": "tenant"}, "retryable": False,
        "external_reference": f"orgo:signal:{signal}", "correlation_id": env["correlation_id"],
        "data": {"signal_id": signal, "workflow_version_id": str(uuid4()),
                 "request_fingerprint": request_fingerprint(env)},
    }


def final(accepted, status):
    return {**accepted, "id": str(uuid4()), "status": status,
            "data": {**accepted["data"], "acceptance_id": accepted["id"]}}


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.env = command()
        self.accepted = acceptance(self.env)
        self.now = datetime(2026, 12, 15, 18, 30, tzinfo=timezone.utc)
        self.release = Obj(world=Obj(key="alpha"), release_number=3)
        self.scopes = []
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Path(temp.name) / "test.sqlite"
        self.db = sqlite3.connect(self.store)
        self.addCleanup(lambda: self.db.close())
        self.db.execute("CREATE TABLE row_data(pk INTEGER PRIMARY KEY, state TEXT)")
        self.db.execute("INSERT INTO row_data VALUES (1,'{}')")
        self.row = dict(pk=1, status="queued", attempts=0, next_attempt_at=None, delivered_at=None,
                        acceptance_receipt_json={}, final_receipt_json={}, receipt_json={},
                        envelope_json=self.env, interaction_id=self.env["id"],
                        request_fingerprint=request_fingerprint(self.env),
                        idempotency_key=self.env["idempotency_key"])
        self.save(self.row)
        self.db.commit()

        @contextmanager
        def scope(**ids):
            self.assertEqual(ids, {"world_id": 2, "release_id": 10})
            self.assertFalse(self.db.in_transaction)
            self.scopes.append(ids)
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                yield self.release

        class Model:
            objects = Mock()

        for name in ["queued", "accepted", "succeeded", "failed", "retrying", "dead", "sending", "delivered"]:
            setattr(Model, "STATUS_" + name.upper(), name)
        Model.objects.select_for_update.return_value.filter.return_value.first.side_effect = self.load
        fake_settings = Obj(IK_ORGO_INTERACTIONS_URL="https://example.invalid/api/v3/ik/interactions",
                            IK_ORGO_TOKEN="test-only")
        modules = {
            "celery": Obj(shared_task=lambda **kwargs: lambda f: f),
            "django.conf": Obj(settings=fake_settings),
            "django.db": Obj(transaction=Obj(get_connection=lambda: Obj(
                in_atomic_block=self.db.in_transaction, get_autocommit=lambda: True))),
            "django.utils": Obj(timezone=Obj(now=lambda: self.now)),
            "konnaxion.worlds.services.tasks": Obj(world_release_scope=scope),
            "konnaxion.ethikos.models": Obj(InteractionEmission=Model),
        }
        self.enterContext(patch.dict(sys.modules, modules))
        from konnaxion.ethikos import tasks
        from konnaxion.integrations.interaction_kernel import transport
        self.tasks = tasks
        self.http = self.enterContext(patch.object(transport, "urlopen", side_effect=self.exchange))
        # Some runners retain the package attribute after restoring sys.modules.
        self.enterContext(patch.object(tasks, "timezone", modules["django.utils"].timezone))
        self.enterContext(patch.object(tasks, "InteractionEmission", Model))
        self.enterContext(patch.object(tasks, "world_release_scope", scope))
        self.enterContext(patch.object(tasks, "transaction", modules["django.db"].transaction))
        self.reply = self.accepted

    def save(self, row):
        raw = json.dumps(row, default=lambda d: d.isoformat())
        self.db.execute("UPDATE row_data SET state=? WHERE pk=1", (raw,))

    def load(self):
        data = json.loads(self.db.execute("SELECT state FROM row_data WHERE pk=1").fetchone()[0])
        if data.get("next_attempt_at"):
            data["next_attempt_at"] = datetime.fromisoformat(data["next_attempt_at"])
        row = Obj(**data)
        def save(update_fields):
            data.update({k: getattr(row, k) for k in update_fields if k != "updated_at"})
            self.save(data)
        row.save = save
        return row

    def exchange(self, request, timeout):
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(request.get_header("Idempotency-key"), self.env["idempotency_key"])
        self.assertEqual(request.get_header("X-orgo-world-key"), "shared")
        if request.method == "GET":
            self.assertIsNone(request.data)
            self.assertEqual(request.get_header("X-ik-acceptance-id"), self.accepted["id"])
            self.assertTrue(request.full_url.endswith("/receipts/" + self.accepted["data"]["signal_id"]))
        else:
            self.assertEqual(json.loads(request.data), self.env)
        return io.BytesIO(json.dumps({"ok": True, "data": self.reply}).encode())

    def process(self, reconcile=False):
        return self.tasks.process_emission(1, world_id=2, release_id=10, reconcile=reconcile)["status"]

    def test_scoped_identity_is_content_independent(self):
        key = self.env["idempotency_key"]
        self.assertEqual(key, "decision:v2:33f2108a57b65935560b43c5677cb654a9c9595a2eb784a5dbad5e1f854b4912")
        for other in (command("beta"), command(release=4)):
            self.assertNotEqual(other["idempotency_key"], key)
            self.assertNotEqual(other["correlation_id"], self.env["correlation_id"])
        changed = command(execution_scope={"changed": True})
        self.assertEqual(key, changed["idempotency_key"])
        self.assertNotEqual(request_fingerprint(self.env), request_fingerprint(changed))

    def test_queued_after_restart_then_accept_then_success(self):
        self.db.close()
        self.db = sqlite3.connect(self.store)
        self.assertEqual(self.process(), "accepted")
        self.now += timedelta(seconds=61)
        self.assertEqual(self.process(), "accepted")
        self.http.assert_called_once()
        self.reply = final(self.accepted, "succeeded")
        self.assertEqual(self.process(True), "succeeded")
        self.assertEqual(self.process(True), "succeeded")
        self.assertEqual([c.args[0].method for c in self.http.call_args_list], ["POST", "GET"])
        self.assertEqual(self.load().final_receipt_json, self.reply)
        self.assertEqual(self.load().acceptance_receipt_json, self.accepted)

    def test_failed_receipt_after_timeout_and_wrong_correlation(self):
        self.assertEqual(self.process(), "accepted")
        self.now += timedelta(seconds=61)
        self.http.side_effect = TimeoutError("synthetic")
        self.assertEqual(self.process(True), "accepted")
        self.now += timedelta(seconds=61)
        self.http.side_effect = self.exchange
        self.reply = {**final(self.accepted, "succeeded"), "correlation_id": "other"}
        self.assertEqual(self.process(True), "accepted")
        self.assertFalse(self.load().final_receipt_json)
        self.reply = final(self.accepted, "failed")
        self.now += timedelta(seconds=61)
        self.assertEqual(self.process(True), "failed")
        self.assertEqual(self.load().attempts, 1)

    def test_foreign_context_or_transaction_never_sends(self):
        self.release.release_number = 4
        self.assertEqual(self.process(), "blocked")
        self.release.release_number = 3
        self.db.execute("BEGIN")
        with self.assertRaises(RuntimeError):
            self.process()
        self.http.assert_not_called()

    def test_stale_worker_cannot_overwrite_after_lease_recovery(self):
        def delayed(request, timeout):
            self.assertEqual(self.process(), "sending")
            self.now += timedelta(seconds=61)
            self.http.side_effect = self.exchange
            self.assertEqual(self.process(), "accepted")
            return io.BytesIO(b'{}')
        self.http.side_effect = delayed
        self.assertEqual(self.process(), "superseded")
        self.assertEqual(self.load().acceptance_receipt_json, self.accepted)
        self.assertEqual(self.load().attempts, 2)

    def test_timeout_respects_retry_time(self):
        self.http.side_effect = TimeoutError("synthetic")
        self.assertEqual(self.process(), "retrying")
        self.assertEqual(self.process(), "retrying")
        self.http.assert_called_once()
        self.now += timedelta(seconds=5)
        self.http.side_effect = self.exchange
        self.assertEqual(self.process(), "accepted")

    def test_legacy_replay_and_two_generations_fail_closed(self):
        from contextlib import nullcontext
        from importlib import import_module
        from konnaxion.integrations.interaction_kernel.contracts import legacy_decision_key
        old_key = legacy_decision_key("7", "1", "tenant", "shared")
        decision = Obj(pk=7, revision=1, artifact_digest="a" * 64, status="published",
                       published_payload={"published": True}, published_at=None)
        decisions = Obj(objects=Mock(), STATUS_PUBLISHED="published")
        decisions.objects.select_for_update.return_value.get.return_value = decision
        models = sys.modules["konnaxion.ethikos.models"]
        models.DecisionRecord = decisions
        runtime = Obj(world_key="alpha", release_number=3, world_id=2, release_id=10)
        world_runtime = Obj(require_world_runtime=lambda: runtime, get_world_runtime=lambda: runtime)
        self.enterContext(patch.dict(sys.modules, {"konnaxion.worlds.runtime": world_runtime}))
        transaction = sys.modules["django.db"].transaction
        transaction.atomic = nullcontext
        service = import_module("konnaxion.integrations.interaction_kernel.services")
        legacy = Obj(**{**self.row, "idempotency_key": old_key,
                       "envelope_json": {**self.env, "idempotency_key": old_key,
                                         "correlation_id": "decision:7"}})
        query = models.InteractionEmission.objects.select_for_update.return_value.filter
        query.return_value = [legacy]
        kwargs = dict(decision_id=7, target_organization="tenant", target_world="shared")
        replay = service.enqueue_decision_execution(**kwargs)
        self.assertIs(replay, legacy)
        self.assertEqual(query.call_args.kwargs["idempotency_key__in"], [self.env["idempotency_key"], old_key])
        with self.assertRaises(service.IKIdempotencyConflict):
            service.enqueue_decision_execution(**kwargs, execution_scope={"changed": True})
        query.return_value = [legacy, Obj(**self.row)]
        with self.assertRaises(service.IKIdempotencyConflict):
            service.enqueue_decision_execution(**kwargs)
        models.InteractionEmission.objects.create.assert_not_called()
        self.http.assert_not_called()

    def test_no_terminal_promotion_on_bad_binding(self):
        valid = final(self.accepted, "succeeded")
        for k in ("acceptance_id", "signal_id", "request_fingerprint", "workflow_version_id"):
            candidate = {**valid, "data": {**valid["data"], k: str(uuid4())}}
            self.assertFalse(matches_receipt(self.env, candidate, accepted=self.accepted))
        self.reply = {**self.accepted, "source": {"system": "orgo", "organization": "foreign"}}
        self.assertEqual(self.process(), "dead")
        self.assertFalse(self.load().acceptance_receipt_json)


if __name__ == "__main__":
    unittest.main()
