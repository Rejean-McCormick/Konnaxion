"""Approve a report from an operator-reviewed local JSON file."""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from konnaxion.smart_vote.services.approved_reports import publish
from konnaxion.worlds.services.tasks import world_release_scope


class Command(BaseCommand):
    help = "Publish a fixed, privacy-checked lens bundle in an active World release."

    def add_arguments(self, parser):
        parser.add_argument("topic", type=int)
        parser.add_argument("review", type=Path)
        parser.add_argument("--world-id", type=int, required=True)
        parser.add_argument("--release-id", type=int, required=True)

    def handle(self, **options):
        try:
            review = json.loads(options["review"].read_text(encoding="utf-8-sig"))
            with world_release_scope(world_id=options["world_id"],
                                     release_id=options["release_id"], require_current=True):
                result = publish(options["topic"], **review)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            raise CommandError("Invalid publication request or policy.") from exc
        self.stdout.write(json.dumps({"kind": result["kind"], "report": result["report"],
                                      "pending": len(result.get("pending_delivery", []))}))
