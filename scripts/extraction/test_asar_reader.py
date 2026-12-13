"""Synthetic Pickle/ASAR metadata, integrity, extraction and rejection checks."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import asar_reader as asar


def packed(root, data=b"", *, raw_json=None):
    raw = (json.dumps(root, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
           if raw_json is None else raw_json)
    pad = (-(4 + len(raw))) % 4
    payload_size = 4 + len(raw) + pad
    return struct.pack("<4I", 4, payload_size + 4, payload_size, len(raw)) + raw + b"\0" * pad + data


def fixture(*, integrity=False):
    first, second = b"invented-alpha", b"invented-beta"
    entry = {"size": len(first), "offset": "0"}
    if integrity:
        entry["integrity"] = {
            "algorithm": "SHA256", "hash": hashlib.sha256(first).hexdigest(),
            "blockSize": 4,
            "blocks": [hashlib.sha256(first[i:i + 4]).hexdigest() for i in range(0, len(first), 4)],
        }
    root = {"files": {"a.txt": entry, "nested": {"files": {
        "b.bin": {"size": len(second), "offset": str(len(first))}}},
        "empty": {"size": 0, "offset": str(len(first) + len(second))}}}
    return root, first + second


class AsarTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="asar-synthetic-")
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def write_archive(self, content, name="sample.asar"):
        archive = self.folder / name
        archive.write_bytes(content)
        return archive

    def cli(self, archive, *args):
        return subprocess.run([sys.executable, "-B", str(Path(asar.__file__)), str(archive),
                               *map(str, args)], capture_output=True, text=True, encoding="utf-8")

    def test_valid_padding_lengths_zero_through_three(self):
        seen = set()
        for count in range(4):
            root = {"files": {"a" * (count + 1): {"size": 1, "offset": "0"}}}
            raw = json.dumps(root, separators=(",", ":")).encode()
            pad = (-(4 + len(raw))) % 4
            seen.add(pad)
            archive = self.write_archive(packed(root, b"x"))
            loaded, base = asar.load_header(archive)
            self.assertEqual(loaded, root)
            self.assertEqual(archive.read_bytes()[base:], b"x")
        self.assertEqual(seen, {0, 1, 2, 3})

    def test_valid_tree_extents_and_payload_identity(self):
        root, data = fixture()
        archive = self.write_archive(packed(root, data))
        loaded, base = asar.load_header(archive)
        entries = asar.file_entries(loaded)
        asar.validate_extents(archive, base, entries)
        self.assertEqual(asar.member_bytes(archive, base, "a.txt", entries["a.txt"]), b"invented-alpha")
        self.assertEqual(asar.member_bytes(archive, base, "empty", entries["empty"]), b"")

    def test_whole_and_block_integrity_verified(self):
        root, data = fixture(integrity=True)
        archive = self.write_archive(packed(root, data))
        loaded, base = asar.load_header(archive)
        entry = asar.file_entries(loaded)["a.txt"]
        self.assertEqual(asar.member_bytes(archive, base, "a.txt", entry), b"invented-alpha")
        for field in ("hash", "blocks"):
            bad = deepcopy(entry)
            if field == "hash":
                bad["integrity"]["hash"] = "0" * 64
            else:
                bad["integrity"]["blocks"][0] = "0" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                asar.member_bytes(archive, base, "a.txt", bad)

    def test_empty_payload_integrity(self):
        root = {"files": {"zero": {"size": 0, "offset": "0", "integrity": {
            "algorithm": "SHA256", "hash": hashlib.sha256(b"").hexdigest(), "blockSize": 2, "blocks": []}}}}
        archive = self.write_archive(packed(root))
        loaded, base = asar.load_header(archive)
        self.assertEqual(asar.member_bytes(archive, base, "zero", asar.file_entries(loaded)["zero"]), b"")

    def test_truncated_or_inconsistent_header_rejected(self):
        root, data = fixture()
        valid = packed(root, data)
        cases = [valid[:15], valid[:18]]
        for offset, value in ((0, 8), (4, 0xffffffff), (8, 3), (12, 0xffffffff)):
            bad = bytearray(valid); struct.pack_into("<I", bad, offset, value); cases.append(bytes(bad))
        for content in cases:
            with self.subTest(content=content[:16]), self.assertRaises(ValueError):
                asar.load_header(self.write_archive(content))

    def test_nonzero_padding_invalid_utf8_and_duplicate_json_rejected(self):
        duplicate = b'{"files":{"same":{"size":0,"offset":"0"},"same":{"size":0,"offset":"0"}}}'
        for raw in (duplicate, b'{"files":{},"files":{}}', b'{"files":\xff}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                asar.load_header(self.write_archive(packed({}, raw_json=raw)))
        content = bytearray(packed({}, raw_json=b'{"files":{}} '))
        string_size = struct.unpack_from("<I", content, 12)[0]
        self.assertLess(16 + string_size, len(content))
        content[-1] = 1
        with self.assertRaises(ValueError):
            asar.load_header(self.write_archive(content))

    def test_listing_validates_unselected_extent_before_manifest(self):
        root, data = fixture()
        root["files"]["nested"]["files"]["b.bin"]["offset"] = "999999"
        archive = self.write_archive(packed(root, data))
        manifest = self.folder / "list.json"
        result = self.cli(archive, "--prefix", "a", "--manifest", manifest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("extent", result.stderr.lower())
        self.assertFalse(manifest.exists())

    def test_overlapping_extents_and_invalid_types_rejected(self):
        root, data = fixture()
        bad = deepcopy(root); bad["files"]["nested"]["files"]["b.bin"]["offset"] = "1"
        archive = self.write_archive(packed(bad, data))
        loaded, base = asar.load_header(archive)
        with self.assertRaises(ValueError):
            asar.validate_extents(archive, base, asar.file_entries(loaded))
        for field, value in (("size", True), ("size", -1), ("offset", 0), ("offset", "-1"), ("offset", "1.0")):
            bad = deepcopy(root); bad["files"]["a.txt"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                asar.file_entries(bad)

    def test_paths_windows_aliases_and_case_collision_rejected(self):
        drive_component = chr(67) + chr(58) + "x"
        for name in ("../x", "/x", "a/b", "a\\b", drive_component, "file:stream", "", ".", "..",
                     "trail.", "trail ", "con", "NUL.txt", "COM1", "lpt¹.txt", "bad\0name"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                asar.file_entries({"files": {name: {"size": 0, "offset": "0"}}})
        with self.assertRaises(ValueError):
            asar.file_entries({"files": {"Upper": {"files": {}}, "upper": {"files": {}}}})
        drive_absolute = chr(67) + chr(58) + "/x"
        for name in ("../x", "a//b", "a\\..\\x", drive_absolute, "a/./b"):
            with self.subTest(target=name), self.assertRaises(ValueError):
                asar.safe_target(self.folder / "out", name)

    def test_symlink_unpacked_and_unsupported_integrity_rejected_globally(self):
        entries = [{"link": "elsewhere"}, {"size": 1, "offset": "0", "unpacked": True}]
        for integrity in (None, {"algorithm": "SHA512", "hash": "0" * 64},
                          {"algorithm": "SHA256", "hash": "base64-is-not-the-declared-format"},
                          {"algorithm": "SHA256", "hash": "0" * 64, "blockSize": 0, "blocks": []},
                          {"algorithm": "SHA256", "hash": "0" * 64, "blockSize": 1, "blocks": []}):
            entries.append({"size": 1, "offset": "0", "integrity": integrity})
        for entry in entries:
            root = {"files": {"good.txt": {"size": 1, "offset": "0"}, "unselected.bin": entry}}
            archive = self.write_archive(packed(root, b"x"))
            with self.subTest(entry=entry):
                result = self.cli(archive, "--prefix", "good")
                self.assertNotEqual(result.returncode, 0)

    def test_extract_selected_files_and_manifest_to_new_paths(self):
        root, data = fixture(integrity=True)
        archive = self.write_archive(packed(root, data))
        output, manifest = self.folder / "out", self.folder / "new-manifest.json"
        result = self.cli(archive, "--suffix", ".txt", "--extract", output, "--manifest", manifest)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((output / "a.txt").read_bytes(), b"invented-alpha")
        self.assertFalse((output / "nested").exists())
        rows = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(rows[0]["integrity_status"], "verified")

    def test_listing_marks_integrity_as_not_checked(self):
        root, data = fixture(integrity=True)
        root["files"]["a.txt"]["integrity"]["hash"] = "0" * 64
        archive = self.write_archive(packed(root, data))
        manifest = self.folder / "listing.json"
        result = self.cli(archive, "--manifest", manifest)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(rows[0]["integrity_status"], "not_checked")
        output = self.folder / "out"
        result = self.cli(archive, "--extract", output)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())

    def test_existing_extraction_or_manifest_rejected_before_any_write(self):
        root, data = fixture()
        archive = self.write_archive(packed(root, data))
        output = self.folder / "out"; output.mkdir()
        (output / "a.txt").write_bytes(b"keep")
        manifest = self.folder / "manifest.json"
        result = self.cli(archive, "--extract", output, "--manifest", manifest)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((output / "a.txt").read_bytes(), b"keep")
        self.assertFalse(manifest.exists())
        self.assertFalse((output / "empty").exists())
        manifest.write_bytes(b"keep-manifest")
        output2 = self.folder / "out2"
        result = self.cli(archive, "--extract", output2, "--manifest", manifest)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(manifest.read_bytes(), b"keep-manifest")
        self.assertFalse(output2.exists())

    def test_manifest_member_collision_rejected_before_write(self):
        root, data = fixture()
        archive = self.write_archive(packed(root, data))
        output = self.folder / "out"
        result = self.cli(archive, "--extract", output, "--manifest", output / "a.txt")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
