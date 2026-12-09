"""Resource-free tests for the external-manifest release bundle verifier."""

from __future__ import annotations

import hashlib
import io
import unittest
import zipfile

from verify_release_bundle_zip import verify_members


def archive_with(items: list[tuple[str, bytes]]) -> zipfile.ZipFile:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in items:
            archive.writestr(name, data)
    buffer.seek(0)
    return zipfile.ZipFile(buffer, "r")


def expected(items: list[tuple[str, bytes]]) -> dict[str, tuple[int, str]]:
    return {
        name: (len(data), hashlib.sha256(data).hexdigest())
        for name, data in items
    }


class VerifyReleaseBundleZipTests(unittest.TestCase):
    def test_exact_files_and_hashes_pass(self) -> None:
        items = [("patch.exe", b"exe-bytes"), ("README.txt", "说明".encode())]
        with archive_with(items) as archive:
            result = verify_members(archive, expected(items))
        self.assertEqual({row["name"] for row in result}, {"patch.exe", "README.txt"})

    def test_missing_or_unlisted_member_fails(self) -> None:
        items = [("patch.exe", b"exe")]
        with archive_with(items) as archive:
            with self.assertRaisesRegex(ValueError, "member set differs"):
                verify_members(archive, {**expected(items), "README.txt": (1, "0" * 64)})
        with archive_with(items + [("extra.dll", b"dll")]) as archive:
            with self.assertRaisesRegex(ValueError, "member set differs"):
                verify_members(archive, expected(items))

    def test_duplicate_case_collision_and_unsafe_path_fail(self) -> None:
        for items in (
            [("a.txt", b"1"), ("a.txt", b"2")],
            [("A.txt", b"1"), ("a.txt", b"2")],
            [("../escape.txt", b"1")],
        ):
            with self.subTest(items=items):
                with archive_with(items) as archive:
                    with self.assertRaises(ValueError):
                        verify_members(archive, expected(items))

    def test_payload_hash_mismatch_fails(self) -> None:
        items = [("patch.exe", b"wrong-bytes")]
        expected_before = {"patch.exe": (5, hashlib.sha256(b"right").hexdigest())}
        with archive_with(items) as archive:
            with self.assertRaisesRegex(ValueError, "size mismatch|SHA-256 mismatch"):
                verify_members(archive, expected_before)


if __name__ == "__main__":
    unittest.main()
