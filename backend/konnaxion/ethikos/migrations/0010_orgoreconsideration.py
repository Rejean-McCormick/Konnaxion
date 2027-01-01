import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ethikos', '0009_interaction_receipt_lifecycle'),
    ]

    operations = [
        migrations.CreateModel(
            name='OrgoReconsideration',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('interaction_id', models.CharField(max_length=200, unique=True)),
                ('idempotency_key', models.CharField(max_length=500, unique=True)),
                ('request_fingerprint', models.CharField(max_length=80)),
                ('request_json', models.JSONField()),
                ('receipt_json', models.JSONField()),
                ('received_at', models.DateTimeField(auto_now_add=True)),
                ('emission', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='ethikos.interactionemission')),
            ],
            options={
                'ordering': ('received_at', 'pk'),
            },
        ),
    ]
