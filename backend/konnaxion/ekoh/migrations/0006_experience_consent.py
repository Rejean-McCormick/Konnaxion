from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('ekoh', '0005_competence_revision'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.RunSQL('SET LOCAL search_path TO ekoh_smartvote, public', migrations.RunSQL.noop),
        migrations.CreateModel(
            name='ExperienceConsent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('owner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                     related_name='ekoh_consents_issued', to=settings.AUTH_USER_MODEL)),
                ('recipient', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                     related_name='ekoh_consents_received', to=settings.AUTH_USER_MODEL)),
                ('world_id', models.PositiveBigIntegerField()),
                ('release_id', models.PositiveBigIntegerField()),
                ('grant_id', models.UUIDField()),
                ('resource_type', models.CharField(max_length=16)),
                ('resource_id', models.UUIDField()),
                ('resource_revision', models.PositiveIntegerField()),
                ('purpose', models.CharField(max_length=16)),
                ('fields', models.JSONField()),
                ('organization_scope_id', models.PositiveBigIntegerField(blank=True, null=True)),
                ('starts_at', models.DateTimeField()),
                ('expires_at', models.DateTimeField()),
                ('revoked_at', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'db_table': 'ekoh_experience_consent', 'constraints': [
                models.UniqueConstraint(fields=['world_id', 'release_id', 'grant_id'], name='ekoh_consent_grant_unique'),
                models.CheckConstraint(condition=models.Q(resource_revision__gte=1), name='ekoh_consent_revision_positive'),
                models.CheckConstraint(condition=models.Q(expires_at__gt=models.F('starts_at')), name='ekoh_consent_period_valid'),
                models.CheckConstraint(condition=models.Q(resource_type__in=['experience', 'competence']), name='ekoh_consent_resource_type'),
                models.CheckConstraint(condition=models.Q(purpose__in=['discovery', 'consultation', 'calculation', 'smart_vote']), name='ekoh_consent_purpose_valid'),
            ], 'indexes': [
                models.Index(fields=['recipient', 'world_id', 'release_id', 'purpose', 'revoked_at'], name='ekoh_consent_audience_idx'),
                models.Index(fields=['owner', 'world_id', 'release_id', 'grant_id'], name='ekoh_consent_owner_idx'),
            ]},
        ),
    ]
