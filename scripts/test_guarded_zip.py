"""In-memory regression tests; no game resources or filesystem deletion."""
import io
import struct
import unittest
import zipfile

from _lib.guarded_zip import ZipReadError, read_member


def sample(method, payload=b'example payload' * 20):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=method) as archive:
        archive.writestr('sample.bin', payload)
    return out.getvalue(), payload


class GuardedZip(unittest.TestCase):
    def test_stored_deflated_and_exact_hash(self):
        for method in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raw, expected = sample(method)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                actual, proof = read_member(archive, 0, max_uncompressed_bytes=1000)
                self.assertEqual(actual, expected)
                self.assertFalse(proof['local_name_mismatch'])
                self.assertFalse(proof['archive_modified'])
                with self.assertRaises(ZipReadError):
                    read_member(archive, 0, max_uncompressed_bytes=1000, expected_sha256='0' * 64)

    def test_name_mismatch_requires_opt_in(self):
        raw, expected = sample(zipfile.ZIP_DEFLATED)
        altered = bytearray(raw)
        altered[30] = ord('x')
        with zipfile.ZipFile(io.BytesIO(altered)) as archive:
            with self.assertRaises(ZipReadError):
                read_member(archive, 0, max_uncompressed_bytes=1000)
            actual, proof = read_member(archive, 0, max_uncompressed_bytes=1000,
                                        allow_local_name_mismatch=True)
            self.assertEqual(actual, expected)
            self.assertTrue(proof['local_name_mismatch'])

    def test_allocation_corruption_flags_and_size_refusal(self):
        raw, _ = sample(zipfile.ZIP_STORED)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            with self.assertRaises(ZipReadError):
                read_member(archive, 0, max_uncompressed_bytes=2)
        corruptions = []
        damaged = bytearray(raw)
        damaged[40] ^= 1
        corruptions.append(damaged)
        damaged = bytearray(raw)
        struct.pack_into('<H', damaged, 6, 1)
        corruptions.append(damaged)
        damaged = bytearray(raw)
        struct.pack_into('<I', damaged, 18, 0xFFFFFFFF)
        corruptions.append(damaged)
        for damaged in corruptions:
            with zipfile.ZipFile(io.BytesIO(damaged)) as archive:
                with self.assertRaises(ZipReadError):
                    read_member(archive, 0, max_uncompressed_bytes=1000,
                                allow_local_name_mismatch=True)


if __name__ == '__main__':
    unittest.main()
