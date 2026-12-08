"""Offline validation and lineage tests for the new local declaration."""
from copy import deepcopy
import unittest

from konnaxion.ekoh.services.experience_input import (
    FORMAT, validate_command, verify_catalogue, content_digest, plan_update,
)
from konnaxion.ekoh.services.source_contracts import ContractError
from .test_source_contracts import ROLE, SKILL, KNOWLEDGE, fake_lookup


def declaration():
    return {'format': FORMAT, 'esco_release': '1.2.1', 'context': {
        'kind': 'employment', 'organization_label': 'Example factory',
        'department': 'Maintenance', 'role_title': 'Technician',
        'start': '2025-01-01', 'end': '2025-12-31'},
        'task': 'Maintain equipment', 'contribution': 'Replaced a part',
        'outcome': 'Equipment restarted', 'performance_state': 'performed_claimed',
        'semantic_refs': {'occupation_refs': [ROLE], 'skill_refs': [SKILL], 'knowledge_refs': [KNOWLEDGE]}}


class ExperienceInputTests(unittest.TestCase):
    def test_declaration_resolves_refs_without_qualification(self):
        data = declaration()
        rev, withdrawn, payload = validate_command({'revision': 1, 'declaration': data})
        self.assertEqual((rev, withdrawn, payload), (1, False, data))
        verify_catalogue(payload, fake_lookup)
        self.assertNotIn('score', payload)

    def test_canonical_replay_and_withdrawal(self):
        d = declaration()
        digest = content_digest(False, validate_command({'revision': 1, 'declaration': d})[2])
        d['task'] += '  '
        self.assertEqual(digest, content_digest(False, validate_command({'revision': 1, 'declaration': d})[2]))
        self.assertEqual(plan_update(None, False, None, 1, False, digest), 'created')
        self.assertEqual(plan_update(1, False, digest, 1, False, digest), 'replay')
        self.assertEqual(plan_update(1, False, digest, 2, False, digest), 'advanced')
        wd = content_digest(True, {})
        self.assertEqual(validate_command({'revision': 2, 'withdrawn': True}), (2, True, {}))
        self.assertEqual(plan_update(1, False, digest, 2, True, wd), 'withdrawn')
        self.assertEqual(plan_update(2, True, wd, 2, True, wd), 'replay')

    def test_revision_conflicts_and_terminal_tombstone(self):
        for args, code in [((None, False, None, 2, False, 'a'), 'initial_revision_required'),
                           ((None, False, None, 1, True, 'a'), 'initial_revision_required'),
                           ((2, False, 'a', 1, False, 'a'), 'older_revision'),
                           ((2, False, 'a', 2, False, 'b'), 'revision_conflict'),
                           ((2, False, 'a', 4, False, 'a'), 'revision_gap'),
                           ((2, True, 'a', 3, False, 'b'), 'experience_withdrawn')]:
            with self.subTest(code=code), self.assertRaisesRegex(ContractError, code):
                plan_update(*args)

    def test_no_claimed_authority_or_lens_data(self):
        for field in ('owner_id', 'subject_ref', 'world_id', 'share_authorized', 'score_eligible',
                      'valuations', 'evidence_refs', 'lens', 'validation_refs'):
            d = declaration(); d[field] = True
            with self.subTest(field=field), self.assertRaises(ContractError):
                validate_command({'revision': 1, 'declaration': d})
        for bad in (True, 1.0, 0, -1, 2147483648):
            with self.assertRaises(ContractError): validate_command({'revision': bad, 'declaration': declaration()})

    def test_invalid_period_and_occupation_type(self):
        d = declaration(); d['context']['start'] = '2025-02-30'
        with self.assertRaises(ContractError): validate_command({'revision': 1, 'declaration': d})
        d = declaration(); d['context']['end'] = '2024-12-01'
        with self.assertRaises(ContractError): validate_command({'revision': 1, 'declaration': d})
        d = declaration(); d['semantic_refs']['skill_refs'] = [KNOWLEDGE]; d['semantic_refs']['knowledge_refs'] = []
        with self.assertRaisesRegex(ContractError, 'unresolved_esco_references'):
            verify_catalogue(validate_command({'revision': 1, 'declaration': d})[2], fake_lookup)

    def test_orgo_citation_not_read_or_validated(self):
        d = declaration(); d['orgo_task'] = {'owner_ref':'urn:orgo:owner','world_ref':'urn:world:x',
            'organization_ref':'urn:orgo:org:1','task_ref':'urn:orgo:task:2','revision': 4}
        self.assertEqual(validate_command({'revision':1,'declaration':d})[2]['orgo_task'], d['orgo_task'])
        d['orgo_task']['verified'] = True
        with self.assertRaises(ContractError): validate_command({'revision':1,'declaration':d})
