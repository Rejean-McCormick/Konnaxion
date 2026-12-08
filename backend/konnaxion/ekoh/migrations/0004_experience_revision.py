from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('ekoh', '0003_rating_visibility_and_access'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        # Existing Worlds provisioning rewrites this legacy auxiliary schema
        # to the release schema. Never run an ad-hoc migration on live Worlds.
        migrations.RunSQL('SET LOCAL search_path TO ekoh_smartvote, public', migrations.RunSQL.noop),
        migrations.CreateModel(
            name='ExperienceRevision',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('owner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                     related_name='ekoh_experience_revisions', to=settings.AUTH_USER_MODEL)),
                ('world_id', models.PositiveBigIntegerField()),
                ('release_id', models.PositiveBigIntegerField()),
                ('experience_id', models.UUIDField()),
                ('revision', models.PositiveIntegerField()),
                ('withdrawn', models.BooleanField(default=False)),
                ('payload', models.JSONField()),
                ('payload_sha256', models.CharField(max_length=64)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'db_table': 'ekoh_experience_revision', 'constraints': [
                models.UniqueConstraint(fields=['owner', 'world_id', 'release_id', 'experience_id', 'revision'],
                                        name='ekoh_exp_revision_unique'),
                models.CheckConstraint(condition=models.Q(revision__gte=1), name='ekoh_exp_revision_positive'),
            ]},
        ),
    ]
