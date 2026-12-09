"""Resource-free positive and negative checks for annotation-only changes."""

import unittest

from audit_annotation_removal import audit


PATTERN = r"#［[１-９][Ａ-Ｚ０-９]+］"


class AnnotationRemovalTests(unittest.TestCase):
    def before(self):
        return [{"id": "page:0", "text": "#名看着天空#［２ＴＩＡＮ１ＫＯＮＧ１］，\r\n微笑。"}]

    def after(self):
        return [{"id": "page:0", "text": "#名看着天空，\r\n微笑。"}]

    def test_remove_control_keep_base_and_boundaries(self):
        result = audit(self.before(), self.after(), PATTERN, 1)
        self.assertEqual((result["records"], result["changed_records"]), (1, 1))

    def test_no_annotation_is_unchanged(self):
        self.assertEqual(audit(self.after(), self.after(), PATTERN, 0)["removed_annotations"], 0)

    def test_reject_base_text_or_macro_edit(self):
        for target in ("#名看着天，\r\n微笑。", "爱丽看着天空，\r\n微笑。"):
            with self.assertRaises(ValueError):
                audit(self.before(), [{"id": "page:0", "text": target}], PATTERN)

    def test_reject_soft_break_change(self):
        with self.assertRaises(ValueError):
            audit(self.before(), [{"id": "page:0", "text": "#名看着天空，微笑。"}], PATTERN)

    def test_reject_duplicates_or_missing_record(self):
        for target in ([], self.after() * 2, [{"id": "page:1", "text": ""}]):
            with self.assertRaises(ValueError):
                audit(self.before(), target, PATTERN)

    def test_reject_line_spanning_or_empty_annotation(self):
        for pattern in (r"天空[^。]*", r"(?=天)"):
            with self.assertRaises(ValueError):
                audit(self.before(), self.after(), pattern)

    def test_reject_wrong_count_and_unremoved_annotation(self):
        for target, expected in ((self.after(), 2), (self.before(), 1)):
            with self.assertRaises(ValueError):
                audit(self.before(), target, PATTERN, expected)


if __name__ == "__main__":
    unittest.main()
