"""Private owner-issued permissions, independent of ratings and Lens policies."""
from django.conf import settings
from django.db import models


class ExperienceConsent(models.Model):
    # Private, release-bound records are not part of a transferable World state.
    worlds_clone_rows = False

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name='ekoh_consents_issued')
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                  related_name='ekoh_consents_received')
    world_id = models.PositiveBigIntegerField()
    release_id = models.PositiveBigIntegerField()
    grant_id = models.UUIDField()
    resource_type = models.CharField(max_length=16)
    resource_id = models.UUIDField()
    resource_revision = models.PositiveIntegerField()
    purpose = models.CharField(max_length=16)
    fields = models.JSONField()
    # Optional exact existing EkoH organizational scope; not a group grant.
    organization_scope_id = models.PositiveBigIntegerField(null=True, blank=True)
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ekoh_experience_consent'
        constraints = [
            models.UniqueConstraint(fields=['world_id', 'release_id', 'grant_id'], name='ekoh_consent_grant_unique'),
            models.CheckConstraint(condition=models.Q(resource_revision__gte=1), name='ekoh_consent_revision_positive'),
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F('starts_at')), name='ekoh_consent_period_valid'),
            models.CheckConstraint(condition=models.Q(resource_type__in=['experience', 'competence']), name='ekoh_consent_resource_type'),
            models.CheckConstraint(condition=models.Q(purpose__in=['discovery', 'consultation', 'calculation', 'smart_vote']), name='ekoh_consent_purpose_valid'),
        ]
        indexes = [
            models.Index(fields=['recipient', 'world_id', 'release_id', 'purpose', 'revoked_at'], name='ekoh_consent_audience_idx'),
            models.Index(fields=['owner', 'world_id', 'release_id', 'grant_id'], name='ekoh_consent_owner_idx'),
        ]
