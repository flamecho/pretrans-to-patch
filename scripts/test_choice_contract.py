"""Resource-free behavior tests for the normalized choice contract checker."""
from copy import deepcopy
import unittest

from verify_choice_contract import SCHEMA, ContractError, verify


class ChoiceContractTests(unittest.TestCase):
    def setUp(self):
        self.data = deepcopy(SCHEMA)
        self.script = self.data['scripts'][0]
        self.choice = self.script['choices'][0]

    def test_unchanged_multilanguage_choice(self):
        self.assertEqual(verify(self.data)['choices'], 1)

    def test_translated_identifier_is_rejected(self):
        self.choice['candidate_target'] = '前进'
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_visual_extra_argument_change_is_rejected(self):
        self.choice['candidate_extra_args'][0] = 'other_background'
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_display_language_fallback_change_is_rejected(self):
        self.choice['candidate_display']['language_b'] = 'Forward'
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_numeric_extra_argument_cannot_become_boolean(self):
        self.choice['original_extra_args'] = [1]
        self.choice['candidate_extra_args'] = [True]
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_duplicate_label_order_is_preserved(self):
        for field in ('original_labels', 'candidate_labels'):
            self.script[field].append({'key': 'route_alpha', 'line': 250})
        self.assertEqual(verify(self.data)['duplicate_first_match_choices'], 1)
        self.script['candidate_labels'].reverse()
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_unique_resolver_rejects_duplicate_destination(self):
        self.script['label_resolution'] = 'unique'
        for field in ('original_labels', 'candidate_labels'):
            self.script[field].append({'key': 'route_alpha', 'line': 250})
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_missing_original_target_requires_disabled_evidence(self):
        self.script['original_labels'] = []
        self.script['candidate_labels'] = []
        self.choice['original_enabled'] = self.choice['candidate_enabled'] = False
        with self.assertRaises(ContractError):
            verify(self.data)
        self.choice['disabled_evidence'] = 'original script menu disable command at line 90'
        self.assertEqual(len(verify(self.data)['documented_original_disabled_missing_targets']), 1)

    def test_disabled_evidence_cannot_exempt_enabled_choice(self):
        self.script['original_labels'] = []
        self.script['candidate_labels'] = []
        self.choice['disabled_evidence'] = 'unverified statement'
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_enable_state_must_be_frozen(self):
        self.choice['candidate_enabled'] = False
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_internal_marker_is_not_visible_text(self):
        self.choice['baseline_display'] = self.choice['candidate_display'] = '<INTERNAL>前进'
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_non_ascii_identifier_is_not_normalized(self):
        self.choice['original_target'] = self.choice['candidate_target'] = '分支_甲'
        for field in ('original_labels', 'candidate_labels'):
            self.script[field] = [{'key': '分支_甲', 'line': 100}]
        self.assertEqual(verify(self.data)['choices'], 1)
        self.choice['candidate_target'] += ' '
        with self.assertRaises(ContractError):
            verify(self.data)

    def test_invalid_boolean_and_duplicate_record_id(self):
        self.choice['original_enabled'] = 1
        with self.assertRaises(ContractError):
            verify(self.data)
        self.choice['original_enabled'] = True
        self.script['choices'].append(deepcopy(self.choice))
        with self.assertRaises(ContractError):
            verify(self.data)


if __name__ == '__main__':
    unittest.main()
