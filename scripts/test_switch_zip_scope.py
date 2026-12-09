"""Exercise whole-archive checksum scope without self-hashing the manifest."""
import hashlib
import io
import unittest
import zipfile

from verify_switch_patch_zip import AuditError, verify


def fixture(unlisted=False, wrong_hash=False):
    files = {'atmosphere/contents/EXAMPLE/romfs/text.bin': b'payload',
             'LICENSES/font.txt': b'license', 'readme.md': b'instructions'}
    manifest = ''.join(f'{hashlib.sha256(value).hexdigest()}  {name}\n'
                       for name, value in files.items())
    if wrong_hash:
        manifest = '0' * 64 + manifest[64:]
    if unlisted:
        files['unlisted.txt'] = b'not hashed'
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w') as archive:
        for name, value in files.items():
            archive.writestr(name, value)
        archive.writestr('SHA256SUMS.txt', manifest)
    result.seek(0)
    return result


class Scope(unittest.TestCase):
    def test_empty_prefix_covers_docs_and_runtime_except_self(self):
        proof = verify(fixture(), 'SHA256SUMS.txt', [''])
        self.assertEqual(proof['hashed_payloads'], 3)
        self.assertEqual(proof['status'], 'PASS')

    def test_does_not_allow_an_unlisted_file_or_bad_hash(self):
        for raw in (fixture(unlisted=True), fixture(wrong_hash=True)):
            with self.assertRaises(AuditError):
                verify(raw, 'SHA256SUMS.txt', [''])


if __name__ == '__main__':
    unittest.main()
