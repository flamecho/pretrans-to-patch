"""Resource-free cases for native consumer order and enclosing-file alignment."""
import unittest

from audit_native_extents import audit


class NativeExtentTests(unittest.TestCase):
    def document(self, entries, ordered=True, base=0):
        return {"total_bytes": 128, "absolute_base_offset": base,
                "require_stream_order": ordered, "entries": entries}

    def test_random_access_roundtrip_does_not_prove_stream_order(self):
        entries = [{"name": "first", "offset": 64, "size": 16},
                   {"name": "second", "offset": 32, "size": 16}]
        self.assertTrue(audit(self.document(entries, ordered=False))["passed"])
        result = audit(self.document(entries))
        self.assertFalse(result["passed"])
        self.assertEqual([row["reason"] for row in result["issues"]], ["native_stream_order_violated"])

    def test_alignment_in_enclosing_file(self):
        entries = [{"name": "texture", "offset": 16, "size": 32, "alignment": 32}]
        self.assertFalse(audit(self.document(entries))["passed"])
        self.assertTrue(audit(self.document(entries, base=16))["passed"])
        self.assertFalse(audit(self.document(entries, base=32))["passed"])

    def test_bounds_and_overlap_are_independent_of_directory_order(self):
        entries = [{"name": "wide", "offset": 16, "size": 80},
                   {"name": "nested", "offset": 32, "size": 8},
                   {"name": "outside", "offset": 120, "size": 16}]
        reasons = {row["reason"] for row in audit(self.document(entries, ordered=False))["issues"]}
        self.assertEqual(reasons, {"extent_out_of_bounds", "payload_extents_overlap"})

    def test_empty_payload_and_adjacent_payloads(self):
        entries = [{"name": "empty", "offset": 16, "size": 0},
                   {"name": "left", "offset": 16, "size": 16},
                   {"name": "right", "offset": 32, "size": 96, "alignment": 32}]
        self.assertTrue(audit(self.document(entries))["passed"])

    def test_invalid_contract_is_refused(self):
        for entry in ({"name": "x", "offset": -1, "size": 1},
                      {"name": "x", "offset": 1.5, "size": 1},
                      {"name": "x", "offset": 0, "size": 1, "alignment": 3},
                      {"name": "x", "offset": 0, "size": 1, "alignment": 0}):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                audit(self.document([entry]))
        with self.assertRaises(ValueError):
            audit(self.document([{"name": "x", "offset": 0, "size": 1}] * 2))
        with self.assertRaises(ValueError):
            audit({"total_bytes": 128, "entries": [], "require_stream_order": "false"})


if __name__ == "__main__":
    unittest.main()
