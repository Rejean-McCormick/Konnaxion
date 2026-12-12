from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("ekoh","0006_experience_consent"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.RunSQL("SET LOCAL search_path TO ekoh_smartvote, public",migrations.RunSQL.noop),
        migrations.CreateModel(
            name="NativeDossierRevision",
            fields=[
                ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
                ("owner",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="ekoh_native_dossier_revisions",to=settings.AUTH_USER_MODEL)),
                ("world_id",models.PositiveBigIntegerField()),
                ("release_id",models.PositiveBigIntegerField()),
                ("revision",models.PositiveIntegerField()),
                ("holder_ref",models.CharField(max_length=128)),
                ("state_ref",models.CharField(max_length=128)),
                ("document",models.TextField()),
                ("source_sha256",models.CharField(max_length=64)),
                ("state_commitment",models.JSONField()),
                ("projection",models.JSONField()),
                ("created_at",models.DateTimeField(auto_now_add=True)),
            ],
            options={"db_table":"ekoh_native_dossier_revision","constraints":[
                models.UniqueConstraint(fields=["owner","world_id","release_id","revision"],name="ekoh_native_revision_unique"),
                models.CheckConstraint(condition=models.Q(revision__gte=1),name="ekoh_native_revision_positive"),
            ]},
        ),
    ]
