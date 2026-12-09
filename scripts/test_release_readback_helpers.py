"""Resource-free negative and positive checks for release readback helpers."""
import copy
import hashlib
from pathlib import Path
import tempfile
import unittest

from verify_fixed_layout import verify
from verify_pyinstaller_payloads import check_strings


class FixedLayoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.source = Path(self.temp.name) / "source.bin"
        self.candidate = Path(self.temp.name) / "candidate.bin"
        self.original = bytes(range(64))
        self.source.write_bytes(self.original)
        self.output = self.original[:9] + b"TEXT" + self.original[13:40] + b"NEW" + self.original[43:]
        self.candidate.write_bytes(self.output)
        self.manifest = {"source_sha256": hashlib.sha256(self.original).hexdigest(), "regions": [
            {"id": "b", "offset": 40, "size": 3, "sha256": hashlib.sha256(b"NEW").hexdigest()},
            {"id": "a", "offset": 9, "size": 4, "sha256": hashlib.sha256(b"TEXT").hexdigest()},
        ]}

    def test_sorted_ranges_stream_across_small_blocks(self):
        result = verify(self.source, self.candidate, self.manifest, block_size=2)
        self.assertEqual(result["untouched_bytes_compared"], 57)
        self.assertEqual(result["candidate_sha256"], hashlib.sha256(self.output).hexdigest())

    def test_unmodified_tail_is_required(self):
        data = bytearray(self.output)
        data[13] = 0
        self.candidate.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "outside approved"):
            verify(self.source, self.candidate, self.manifest)

    def test_source_identity(self):
        m = copy.deepcopy(self.manifest)
        m["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Source identity"):
            verify(self.source, self.candidate, m)

    def test_invalid_ranges_and_hash(self):
        for change in ({"offset": -1}, {"offset": True}, {"offset": 63}, {"size": 0}, {"sha256": "x" * 64}):
            with self.subTest(change=change):
                m = copy.deepcopy(self.manifest)
                m["regions"][0].update(change)
                with self.assertRaises(ValueError):
                    verify(self.source, self.candidate, m)

    def test_overlap_and_duplicate_identity(self):
        for change in ({"offset": 10}, {"id": "a"}):
            m = copy.deepcopy(self.manifest)
            m["regions"][0].update(change)
            with self.assertRaises(ValueError):
                verify(self.source, self.candidate, m)

    def test_wrong_span_hash_or_length(self):
        m = copy.deepcopy(self.manifest)
        m["regions"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            verify(self.source, self.candidate, m)
        self.candidate.write_bytes(self.output[:-1])
        with self.assertRaisesRegex(ValueError, "length"):
            verify(self.source, self.candidate, self.manifest)

    def test_no_ranges_and_same_file(self):
        self.candidate.write_bytes(self.original)
        self.assertEqual(verify(self.source, self.candidate, {"regions": []})["untouched_bytes_compared"], 64)
        with self.assertRaises(ValueError):
            verify(self.source, self.source, {"regions": []})


class CodeStringTests(unittest.TestCase):
    def test_nested_constants_without_execution(self):
        code = compile('def app():\n return "date-only title"\nraise RuntimeError("must never execute")\n', "probe.py", "exec")
        check_strings(code, ["date-only title"], ["old descriptive title"])
        with self.assertRaises(ValueError):
            check_strings(code, ["missing"], [])
        with self.assertRaises(ValueError):
            check_strings(code, [], ["date-only"])


if __name__ == "__main__":
    unittest.main()
