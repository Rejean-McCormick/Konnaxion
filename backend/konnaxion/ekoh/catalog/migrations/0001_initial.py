from django.conf import settings
from django.db import migrations, models


def require_control_schema(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql" or getattr(settings, "KONNAXION_CONTROL_SCHEMA", "public") != "public":
        raise RuntimeError("ESCO catalogue migration requires the canonical public PostgreSQL control schema")
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT current_schema()")
        if cursor.fetchone()[0] != "public":
            raise RuntimeError("ESCO catalogue migration must run in public, never in a World schema")


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.RunPython(require_control_schema, require_control_schema),
        migrations.CreateModel(
            name='Release',
            fields=[
                ('version', models.CharField(max_length=32, primary_key=True, serialize=False)),
                ('archive_sha256', models.CharField(max_length=64)),
                ('turtle_sha256', models.CharField(max_length=64)),
                ('ontology_sha256', models.CharField(max_length=64)),
                ('projection_format', models.CharField(max_length=80)),
                ('report', models.JSONField()),
                ('active', models.BooleanField(default=False)),
            ],
            options={
                'db_table': 'ekoh_catalog_release',
                'constraints': [models.UniqueConstraint(fields=['active'], condition=models.Q(active=True), name='ekoh_cat_one_active')],
            },
        ),
        migrations.CreateModel(
            name='Concept',
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ('release', models.ForeignKey(on_delete=models.PROTECT, to='ekoh_catalog.release')),
                ('uri', models.CharField(max_length=512)),
                ('kind', models.CharField(max_length=64)),
                ('status', models.CharField(max_length=64)),
            ],
            options={
                'db_table': 'ekoh_catalog_concept',
                'constraints': [models.UniqueConstraint(fields=['release', 'uri'], name='ekoh_cat_release_uri')],
                'indexes': [models.Index(fields=['release', 'kind'], name='ekoh_cat_kind_idx')],
            },
        ),
        migrations.CreateModel(
            name='Term',
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ('concept', models.ForeignKey(on_delete=models.PROTECT, to='ekoh_catalog.concept')),
                ('locale', models.CharField(max_length=35)),
                ('kind', models.CharField(max_length=16)),
                ('value', models.TextField()),
                ('normalized', models.TextField()),
                ('search_key', models.CharField(max_length=256)),
                ('value_sha256', models.CharField(max_length=64)),
            ],
            options={
                'db_table': 'ekoh_catalog_term',
                'constraints': [models.UniqueConstraint(fields=['concept', 'locale', 'kind', 'value_sha256'], name='ekoh_cat_term_unique')],
                'indexes': [models.Index(fields=['locale', 'search_key'], opclasses=['varchar_pattern_ops', 'varchar_pattern_ops'], name='ekoh_cat_term_search')],
            },
        ),
        migrations.CreateModel(
            name='Edge',
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ('concept', models.ForeignKey(on_delete=models.PROTECT, to='ekoh_catalog.concept')),
                ('predicate', models.CharField(max_length=512)),
                ('target', models.CharField(max_length=512)),
            ],
            options={
                'db_table': 'ekoh_catalog_edge',
                'constraints': [models.UniqueConstraint(fields=['concept', 'predicate', 'target'], name='ekoh_cat_edge_unique')],
            },
        ),
        migrations.CreateModel(
            name='Description',
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ('concept', models.ForeignKey(on_delete=models.PROTECT, to='ekoh_catalog.concept')),
                ('source_node', models.CharField(max_length=512)),
                ('locale', models.CharField(max_length=35)),
                ('value', models.TextField()),
                ('datatype', models.CharField(max_length=512)),
            ],
            options={
                'db_table': 'ekoh_catalog_description',
                'constraints': [models.UniqueConstraint(fields=['concept', 'source_node'], name='ekoh_cat_desc_unique')],
            },
        ),
        migrations.CreateModel(
            name='Association',
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ('release', models.ForeignKey(on_delete=models.PROTECT, to='ekoh_catalog.release')),
                ('uri', models.CharField(max_length=512)),
                ('source', models.CharField(max_length=512)),
                ('target', models.CharField(max_length=512)),
                ('kind', models.CharField(max_length=512)),
            ],
            options={
                'db_table': 'ekoh_catalog_association',
                'constraints': [models.UniqueConstraint(fields=['release', 'uri'], name='ekoh_cat_assoc_unique')],
            },
        ),
    ]
