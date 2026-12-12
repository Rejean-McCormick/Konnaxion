"""Release-local, owner-private native EkoH admission receipt and source."""
from django.conf import settings
from django.db import models

class NativeDossierRevision(models.Model):
    worlds_clone_rows = False
    owner = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,
                              related_name="ekoh_native_dossier_revisions")
    world_id = models.PositiveBigIntegerField()
    release_id = models.PositiveBigIntegerField()
    revision = models.PositiveIntegerField()
    holder_ref = models.CharField(max_length=128)
    state_ref = models.CharField(max_length=128)
    document = models.TextField()
    source_sha256 = models.CharField(max_length=64)
    state_commitment = models.JSONField()
    projection = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        db_table = "ekoh_native_dossier_revision"
        constraints = [
            models.UniqueConstraint(fields=["owner","world_id","release_id","revision"],name="ekoh_native_revision_unique"),
            models.CheckConstraint(condition=models.Q(revision__gte=1),name="ekoh_native_revision_positive"),
        ]
