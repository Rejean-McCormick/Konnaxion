from dataclasses import replace
from decimal import Decimal
from unittest import TestCase

from konnaxion.ekoh.services.evidence_preview import (
    EvidenceSelection, PreviewScope, normalized_metrics, preview_candidates,
)


class EvidencePreviewTests(TestCase):
    def setUp(self):
        self.scope = PreviewScope(1, 2, 3, '0715')
        self.row = EvidenceSelection(self.scope, 'proof:a', '1', 'assertion:a', '2', 'validation:a/1', 'grant:a/1')

    def preview(self, current=(), before=(), codes=('0715',)):
        return preview_candidates(self.scope, current=current, previously_counted=before, installed_codes=codes)

    def test_empty_not_zero(self):
        p = self.preview()
        self.assertEqual(p.state, 'no_eligible_input')
        self.assertFalse(p.score_eligible)

    def test_duplicate_paths_preserved_but_grouped(self):
        other = replace(self.row, assertion_id='assertion:b')
        p = self.preview([other, self.row, self.row])
        self.assertEqual(len(p.selected), 1)
        self.assertEqual(len(p.selected[0]), 2)
        self.assertEqual(p, self.preview([self.row, other]))
        self.assertEqual(p.state, 'incomplete')
        self.assertFalse(p.score_eligible)

    def test_scope_and_reference_only_code_rejected(self):
        for field in ('world_id', 'release_id', 'subject_id'):
            wrong = replace(self.row, scope=replace(self.scope, **{field: 99}))
            with self.assertRaises(ValueError):
                self.preview([wrong])
            with self.assertRaises(ValueError):
                self.preview(before=[wrong])
        with self.assertRaises(ValueError):
            self.preview([replace(self.row, scope=replace(self.scope, domain_code='071'))])
        with self.assertRaises(ValueError):
            self.preview([self.row], codes=('071',))
        with self.assertRaises(ValueError):
            PreviewScope(0, 2, 3, '0715')

    def test_withdrawal_precedes_incomplete_and_empty(self):
        other = replace(self.row, proof_id='proof:b')
        for remaining in ([], [other], [replace(self.row, processing_grant_ref='grant:a/2')]):
            p = self.preview(remaining, [self.row])
            self.assertEqual(p.state, 'withdrawal_requires_reconciliation')
            self.assertEqual(p.removed, (self.row,))
            self.assertFalse(p.score_eligible)
        self.assertEqual(self.preview([self.row], [self.row]).state, 'incomplete')

    def test_conflicting_revisions_rejected(self):
        for change in ({'proof_revision':'2'}, {'assertion_revision':'3'}):
            with self.assertRaises(ValueError):
                self.preview([self.row, replace(self.row, **change)])
        with self.assertRaises(ValueError):
            replace(self.row, validation_ref=' ')

    def test_normalized_metric_boundary(self):
        self.assertEqual(normalized_metrics({'quality':'0.25','expertise':1,'frequency':0}),
                         {'quality':Decimal('0.25'),'expertise':Decimal(1),'frequency':Decimal(0)})
        for value in (None, True, 'NaN', 'Infinity', -1, 50, 1.001, 'bad'):
            with self.assertRaises(ValueError):
                normalized_metrics({'quality':value,'expertise':1,'frequency':0})
        with self.assertRaises(ValueError):
            normalized_metrics({'quality':1,'expertise':1})
