"""A bounded sweeper. No fan-out, no implicit release selection, no migration."""
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q
from django.utils import timezone

from konnaxion.ethikos.models import InteractionEmission
from konnaxion.ethikos.tasks import process_emission
from konnaxion.worlds.services.tasks import world_release_scope


class Command(BaseCommand):
    help = "Inspect or recover due IK commands, or poll accepted receipts for one exact WorldRelease."

    def add_arguments(self, parser):
        parser.add_argument("--world-id", type=int, required=True)
        parser.add_argument("--release-id", type=int, required=True)
        parser.add_argument("--mode", choices=["deliver", "receipts"], required=True)
        parser.add_argument("--limit", type=int, default=50)
        parser.add_argument("--after-id", type=int, default=0, help="Resume this bounded pass after a PK")
        parser.add_argument("--min-age", type=int, default=60, help="Grace period in seconds for queued rows")
        parser.add_argument("--apply", action="store_true", help="Actually send commands or query receipts")

    def handle(self, *args, **options):
        limit = options["limit"]
        scope = {"world_id": options["world_id"], "release_id": options["release_id"]}
        if options["after_id"] < 0 or min(scope.values()) < 1 or not 1 <= limit <= 500 or not 0 <= options["min_age"] <= 86400:
            raise CommandError("Expected positive scope IDs, 1..500 rows and 0..86400 seconds.")
        reconcile = options["mode"] == "receipts"
        now = timezone.now()
        queued_before = now - timedelta(seconds=options["min_age"])
        due = Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now)
        states = Q(status="accepted") if reconcile else (
            Q(status="queued", updated_at__lte=queued_before) | Q(status__in=["sending", "retrying"])
        )
        with world_release_scope(**scope):
            eligible = InteractionEmission.objects.filter(
                due, states, profile_id="governance.decision.execute", profile_version="1.0.0",
                target_system="orgo", pk__gt=options["after_id"],
            ).order_by("pk")
            count = eligible.count()
            rows = list(eligible.values_list("pk", "status", "created_at")[:limit])
        oldest = max((int((now - created).total_seconds()) for _, _, created in rows), default=0)
        self.stdout.write(f"due={count} selected={len(rows)} oldest_selected_seconds={oldest}")
        if len(rows) < count:
            self.stdout.write(f"more_due_after_id={rows[-1][0]}")
        errors = 0
        for pk, status, _ in rows:
            if not options["apply"]:
                self.stdout.write(f"preview emission={pk} state={status}")
                continue
            try:
                result = process_emission(pk, reconcile=reconcile, **scope)
            except Exception as exc:
                errors += 1
                self.stderr.write(f"emission={pk} exception={type(exc).__name__}")
                continue
            self.stdout.write(f"emission={pk} state={result['status']} error={result.get('error', '-')}")
            if result.get("error"):
                errors += 1
        if errors:
            raise CommandError(f"{errors} IK operation(s) need review or retry.")
