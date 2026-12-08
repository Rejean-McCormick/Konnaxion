"""Private competence declarations; references to external assertions only."""
from django.conf import settings
from django.db import models


class CompetenceRevision(models.Model):
    """Append-only through the competence dossier service, scoped to the actual WorldRelease.

    An explicit withdrawal is a terminal tombstone. Previous versions remain
    private to the owner. No public profile or score is updated by this model.
    """
    # Private, release-bound records are not part of a transferable World state.
    worlds_clone_rows = False

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name='ekoh_competence_revisions')
    world_id = models.PositiveBigIntegerField()
    release_id = models.PositiveBigIntegerField()
    competence_id = models.UUIDField()
    revision = models.PositiveIntegerField()
    withdrawn = models.BooleanField(default=False)
    payload = models.JSONField()
    payload_sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ekoh_competence_revision'
        constraints = [
            models.UniqueConstraint(fields=['owner', 'world_id', 'release_id', 'competence_id', 'revision'],
                                    name='ekoh_comp_revision_unique'),
            models.CheckConstraint(condition=models.Q(revision__gte=1), name='ekoh_comp_revision_positive'),
        ]
