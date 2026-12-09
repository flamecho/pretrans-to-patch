"""Resource-free regressions for lossless, protected soft-break auditing."""

import unittest

from audit_frozen_soft_breaks import audit, flatten_with_cuts, inspect_record


class FrozenSoftBreakTests(unittest.TestCase):
    def test_lossless_reflow_preserves_spaces(self):
        issues, _ = inspect_record("甲 乙，丙丁", "甲 乙，\\n丙丁", ["\\n"])
        self.assertEqual(issues, [])
        issues, _ = inspect_record("甲 乙", "甲\\n乙", ["\\n"])
        self.assertEqual(issues[0]["kind"], "frozen_wording_or_inline_control_changed")

    def test_punctuation_inside_ratio_is_not_a_legal_boundary(self):
        issues, _ = inspect_record("比例8：2。", "比例8：\\n2。", ["\\n"])
        self.assertTrue(any(i.get("span_kind") == "number" for i in issues))
        self.assertEqual(inspect_record("比例8：2。继续", "比例8：2。\\n继续", ["\\n"])[0], [])

    def test_decimal_time_percent_and_fullwidth_digits(self):
        for term, after in [("1.25", "1.\\n25"), ("12:30", "12:\\n30"), ("９０％", "９０\\n％")]:
            with self.subTest(term=term):
                self.assertTrue(inspect_record(term, after, ["\\n"])[0])

    def test_adjacent_name_slots_can_be_one_atomic_group(self):
        issues, _ = inspect_record("%s%s，出发！", "%s\\n%s，出发！", ["\\n"], atomic_patterns=[r"(?:%s){2,}"])
        self.assertTrue(any(i.get("span_kind") == "atomic_pattern" for i in issues))

    def test_control_token_cannot_be_split_even_when_flattened_text_matches(self):
        issues, _ = inspect_record("<color>甲", "<co\\nlor>甲", ["\\n"], token_pattern=r"<[^>]+>")
        self.assertTrue(any(i["kind"] == "token_stream_changed_or_token_split" for i in issues))

    def test_crlf_and_escaped_markers_are_explicit(self):
        self.assertEqual(flatten_with_cuts("甲\r\n乙\\n丙", ["\r\n", "\\n"]), ("甲乙丙", [1, 2]))
        # A separator not explicitly declared remains part of frozen wording.
        self.assertTrue(inspect_record("甲\n乙", "甲乙", ["\\n"])[0])

    def test_overlapping_terms_and_no_game_specific_grammar_rule(self):
        issues, _ = inspect_record("哈哈哈", "哈哈\\n哈", ["\\n"], terms=["哈哈"])
        self.assertTrue(any(i.get("span") == [1, 3] for i in issues))
        self.assertEqual(inspect_record("甲……乙", "甲……\\n乙", ["\\n"])[0], [])

    def test_malformed_patterns_empty_inputs_and_duplicate_native_ids(self):
        with self.assertRaises(ValueError):
            inspect_record("甲", "甲", ["\\n"], atomic_patterns=[r".*?"])
        with self.assertRaises(ValueError):
            audit([], ["\\n"])
        result = audit([{"id": 1, "template": "甲", "text": "甲"}, {"id": 1, "template": "乙", "text": "乙"}], ["\\n"])
        self.assertEqual(result["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
