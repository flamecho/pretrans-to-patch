"""Resource-free regressions for semantic cuts without line-length balancing."""

import unittest

from semantic_wrap import plan_wrap


class SemanticWrapPolicies(unittest.TestCase):
    def test_uneven_punctuation_beats_even_phrase_cut(self):
        text = "甲乙丙，丁戊己庚辛壬癸子"
        plan = plan_wrap(
            ["native-a", "native-b"], [text[:6], text[6:]], list(text), len,
            lambda left, right: (0, 0, 0) if left.endswith("，") else (1, 0, 0),
            9, tie_break="latest",
        )
        self.assertEqual(plan.lines, (text[:4], text[4:]))
        self.assertNotEqual(plan.widths[0], plan.widths[1])

    def test_repeated_terms_remain_atomic_under_width_pressure(self):
        atoms = ["不对"] * 18
        text = "".join(atoms)
        plan = plan_wrap(
            ["native-a", "native-b"], [text[:18], text[18:]], atoms, len,
            lambda left, right: (1, 0, 0), 27, tie_break="latest",
        )
        self.assertEqual(plan.widths, (26, 10))
        self.assertEqual("".join(plan.lines), text)
        self.assertTrue(all(len(line) % 2 == 0 for line in plan.lines))

    def test_preserve_policy_retains_equal_quality_baseline(self):
        text = "甲乙丙丁戊己庚辛壬癸"
        baseline = [text[:3], text[3:]]
        plan = plan_wrap(["a", "b"], baseline, list(text), len,
                         lambda left, right: (1, 0, 0), 8)
        self.assertEqual(plan.lines, tuple(baseline))

    def test_macro_is_atomic_and_forbidden_boundaries_fail_closed(self):
        atoms = ["甲", "%s", "乙", "丙", "丁"]
        plan = plan_wrap(["a", "b"], ["甲%s", "乙丙丁"], atoms,
                         lambda s: len(s.replace("%s", "名")),
                         lambda left, right: (0, 0, 0), 3, tie_break="latest")
        self.assertEqual(plan.lines, ("甲%s乙", "丙丁"))
        self.assertIsNone(plan_wrap(["a", "b"], ["甲%s", "乙丙丁"], atoms, len,
                                   lambda left, right: None, 4))

    def test_no_new_lines_without_explicit_scope(self):
        self.assertIsNone(plan_wrap(["a"], ["甲乙丙丁"], list("甲乙丙丁"), len,
                                   lambda left, right: (1, 0, 0), 3))

    def test_measurement_need_not_be_additive(self):
        plan = plan_wrap(["a", "b"], ["ab", "cd"], list("abcd"),
                         lambda s: 0 if s == "abc" else len(s),
                         lambda left, right: (1, 0, 0), 2, tie_break="latest")
        self.assertEqual(plan.lines, ("abc", "d"))


if __name__ == "__main__":
    unittest.main()
