"""Synthetic regressions for bounded inspection and cross-window search."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import probe


class BoundedProbeTests(unittest.TestCase):
    def capture(self, function, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            function(*args)
        return output.getvalue()

    def test_strings_seeks_before_read_and_bounds_window(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.bin"
            path.write_bytes(b"IGNORE\0KEEP\0LATER")
            real = probe.read
            calls = []

            def bounded(p, n=None, off=0):
                self.assertIsNotNone(n)
                calls.append((n, off))
                return real(p, n, off)

            with patch.object(probe, "read", bounded):
                result = self.capture(probe._strings, path, 4, 3, (7, None), "ascii", 5)
            self.assertEqual(calls, [(5, 7)])
            self.assertIn("KEEP", result)
            self.assertNotIn("IGNORE", result)
            self.assertNotIn("LATER", result)
            self.assertIn("0x7", result)
            self.assertIn("截断", result)

    def test_find_streams_and_finds_pattern_across_chunk(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.bin"
            at = 1024 * 1024 - 1
            path.write_bytes(b"\0" * at + b"ABC\0ABC")
            with patch.object(probe, "read", side_effect=AssertionError("must not read whole file")):
                result = self.capture(probe.cmd_find, path, "41 42 43", 4)
            self.assertIn("命中 2", result)
            self.assertIn(hex(at), result)
            self.assertIn(hex(at + 4), result)

    def test_overlapping_matches_and_early_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.bin"
            path.write_bytes(b"AAAA")
            result = self.capture(probe.cmd_find, path, "4141", 2)
            self.assertIn(">2", result)
            self.assertIn("0x0 0x1", result)

    def test_invalid_or_empty_search_rejected(self):
        for pattern, top in [("", 2), ("41", 0), ("41", probe.MAXLINES + 1)]:
            with self.subTest(pattern=pattern, top=top):
                with self.assertRaises(ValueError):
                    probe.cmd_find("unused", pattern, top)

    def test_zero_length_read_and_empty_entropy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.bin"
            path.write_bytes(b"")
            self.assertEqual(probe.read(path, 0), b"")
            self.assertIn("entropy=0", self.capture(probe.cmd_entropy, path, 4))

    def test_hex_window_is_limited_before_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.bin"
            path.write_bytes(b"\0" * 8192)
            with patch.object(probe, "read", wraps=probe.read) as bounded:
                self.capture(probe.cmd_hex, path, 0, 8192)
            bounded.assert_called_once_with(path, probe.MAXLINES * 16, 0)

    def test_jp_runs_handles_mixed_ascii_without_reading_outside_window(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mixed.bin"
            payload = "日本語ABC混在文章".encode("cp932")
            path.write_bytes(b"IGNORE\0" + payload + b"\0" + "窓外文章".encode("cp932"))
            with patch.object(probe, "read", wraps=probe.read) as bounded:
                result = self.capture(probe.cmd_jp_runs, path, 4, (7, None), len(payload), 6)
            bounded.assert_called_once_with(path, len(payload), 7)
            self.assertIn("日本語ABC混在文章", result)
            self.assertIn("@0x7", result)
            self.assertNotIn("窓外文章", result)
            self.assertIn("截断", result)


if __name__ == "__main__":
    unittest.main()
