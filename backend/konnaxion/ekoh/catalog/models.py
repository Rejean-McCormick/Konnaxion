"""Reference-only control-plane tables; never put person data here."""
from django.db import models


class Release(models.Model):
    version = models.CharField(max_length=32, primary_key=True)
    archive_sha256 = models.CharField(max_length=64)
    turtle_sha256 = models.CharField(max_length=64)
    ontology_sha256 = models.CharField(max_length=64)
    projection_format = models.CharField(max_length=80)
    report = models.JSONField()
    active = models.BooleanField(default=False)

    class Meta:
        db_table = 'ekoh_catalog_release'
        constraints = [models.UniqueConstraint(fields=['active'], condition=models.Q(active=True), name='ekoh_cat_one_active')]


class Concept(models.Model):
    release = models.ForeignKey(Release, on_delete=models.PROTECT)
    uri = models.CharField(max_length=512)
    kind = models.CharField(max_length=64)
    status = models.CharField(max_length=64)

    class Meta:
        db_table = 'ekoh_catalog_concept'
        constraints = [models.UniqueConstraint(fields=['release', 'uri'], name='ekoh_cat_release_uri')]
        indexes = [models.Index(fields=['release', 'kind'], name='ekoh_cat_kind_idx')]


class Term(models.Model):
    concept = models.ForeignKey(Concept, on_delete=models.PROTECT)
    locale = models.CharField(max_length=35)
    kind = models.CharField(max_length=16)
    value = models.TextField()
    normalized = models.TextField()
    search_key = models.CharField(max_length=256)
    value_sha256 = models.CharField(max_length=64)

    class Meta:
        db_table = 'ekoh_catalog_term'
        constraints = [models.UniqueConstraint(fields=['concept', 'locale', 'kind', 'value_sha256'], name='ekoh_cat_term_unique')]
        indexes = [models.Index(fields=['locale', 'search_key'], opclasses=['varchar_pattern_ops', 'varchar_pattern_ops'], name='ekoh_cat_term_search')]


class Edge(models.Model):
    concept = models.ForeignKey(Concept, on_delete=models.PROTECT)
    predicate = models.CharField(max_length=512)
    target = models.CharField(max_length=512)

    class Meta:
        db_table = 'ekoh_catalog_edge'
        constraints = [models.UniqueConstraint(fields=['concept', 'predicate', 'target'], name='ekoh_cat_edge_unique')]


class Description(models.Model):
    concept = models.ForeignKey(Concept, on_delete=models.PROTECT)
    source_node = models.CharField(max_length=512)
    locale = models.CharField(max_length=35)
    value = models.TextField()
    datatype = models.CharField(max_length=512)

    class Meta:
        db_table = 'ekoh_catalog_description'
        constraints = [models.UniqueConstraint(fields=['concept', 'source_node'], name='ekoh_cat_desc_unique')]


class Association(models.Model):
    release = models.ForeignKey(Release, on_delete=models.PROTECT)
    uri = models.CharField(max_length=512)
    source = models.CharField(max_length=512)
    target = models.CharField(max_length=512)
    kind = models.CharField(max_length=512)

    class Meta:
        db_table = 'ekoh_catalog_association'
        constraints = [models.UniqueConstraint(fields=['release', 'uri'], name='ekoh_cat_assoc_unique')]
