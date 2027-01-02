"""Prepare candidates for an Orgo offer from approved, local EkoH evidence."""
import json
from datetime import date
from pathlib import Path
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from konnaxion.ekoh.services.role_equivalence import Equivalence, select_volunteers


class Command(BaseCommand):
    help = "Rank verified, available volunteer profiles without changing EkoH scores."

    def add_arguments(self, parser):
        parser.add_argument("verified_profiles", type=Path)
        parser.add_argument("--revision", type=int, required=True)

    def handle(self, **options):
        try:
            data = json.loads(options["verified_profiles"].read_text(encoding="utf-8-sig"))
            rules = [Equivalence(**{**r, "valid_until": date.fromisoformat(r["valid_until"]),
                                   "permitted_roles": frozenset(r["permitted_roles"])})
                     for r in data["approved_rules"]]
            for row in data["candidates"]:
                row["orgo_user_id"] = str(UUID(row["orgo_user_id"]))
            result = select_volunteers(
                candidates=data["candidates"], approved_rules=rules,
                local_authority=data["local_authority"], role=data["role"],
                skill=data["skill"], today=timezone.now().date(),
            )
            if options["revision"] < 0 or len(result["candidates"]) > 50:
                raise ValueError("Invalid revision or queue length.")
        except (ValueError, TypeError, KeyError, OSError) as exc:
            raise CommandError("Invalid verified profile package.") from exc
        offer = {"action": "offer", "revision": options["revision"],
                 "candidates": result["candidates"]} if result["candidates"] else None
        self.stdout.write(json.dumps({"offer": offer, "follow_up": result["follow_up"]}))
