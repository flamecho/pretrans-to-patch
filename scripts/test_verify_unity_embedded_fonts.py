"""Resource-free behavioral checks; no game assets, files or runtime required."""
import copy
import types
import unittest

import verify_unity_embedded_fonts as v


class Object:
    def __init__(self, path_id, kind, tree=None, raw=b"unchanged"):
        self.path_id = path_id
        self.assets_file = types.SimpleNamespace(name="fixture.assets")
        self.type = types.SimpleNamespace(name=kind)
        self.tree = tree
        self.raw = raw

    def read_typetree(self):
        return self.tree

    def get_raw_data(self):
        return self.raw


class EmbeddedFontTests(unittest.TestCase):
    def setUp(self):
        self.old = [Object(11, "Font", {"m_Name": "Fixture-M", "m_FontData": [1, 2], "m_FontSize": 16}), Object(12, "MonoBehaviour")]
        self.new = copy.deepcopy(self.old)
        self.new[0].tree["m_FontData"] = [3, 4]
        self.spec = {
            "member": "data/font.bundle", "baseline_sha256": v.sha256(b"before"),
            "fonts": [{"serialized_file": "fixture.assets", "path_id": 11, "name": "Fixture-M", "font_sha256": v.sha256(bytes([3, 4]))}],
        }

    def check_case(self):
        def loader(data):
            return types.SimpleNamespace(objects=self.old if data == b"before" else self.new)
        return v.verify_bundle(b"before", b"after", self.spec, loader=loader)

    def test_allowed_font_data_and_reader_state(self):
        result = self.check_case()
        self.assertEqual(result["unchanged_nonfont_objects"], 1)
        self.assertEqual(result["fonts"][0]["font_bytes"], 2)
        self.assertEqual(self.new[0].tree["m_FontData"], [3, 4])

    def test_missing_or_unlisted_fonts(self):
        self.spec["fonts"][0]["path_id"] = 99
        with self.assertRaises(v.AuditError):
            self.check_case()

    def test_other_font_fields_are_frozen(self):
        self.new[0].tree["m_FontSize"] = 20
        with self.assertRaises(v.AuditError):
            self.check_case()

    def test_actual_embedded_font_must_match(self):
        self.new[0].tree["m_FontData"] = [1, 2]
        with self.assertRaises(v.AuditError):
            self.check_case()

    def test_unrelated_raw_object_is_frozen(self):
        self.new[1].raw = b"changed"
        with self.assertRaises(v.AuditError):
            self.check_case()

    def test_duplicate_and_changed_identities(self):
        self.new.append(copy.deepcopy(self.new[0]))
        with self.assertRaises(v.AuditError):
            self.check_case()
        self.new.pop()
        self.new[1].path_id = 13
        with self.assertRaises(v.AuditError):
            self.check_case()

    def test_wrong_baseline_and_unsafe_member(self):
        self.spec["baseline_sha256"] = "0" * 64
        with self.assertRaises(v.AuditError):
            self.check_case()
        self.spec["baseline_sha256"] = v.sha256(b"before")
        self.spec["member"] = "../escape.bundle"
        with self.assertRaises(v.AuditError):
            self.check_case()


if __name__ == "__main__":
    unittest.main()
