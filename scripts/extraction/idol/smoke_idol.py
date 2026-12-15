"""Check the three local readers with synthetic data only."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import runpy
from struct import pack
import unittest


def load(name):
    return runpy.run_path(str(Path(__file__).with_name(name + '.py')))


class SyntheticChecks(unittest.TestCase):
    def test_script(self):
        import zstandard
        probe = load('inspect_dialogic')
        sample = pack('<5I', 0, 1, 0, 0, 1) + pack('<IiBI', 2, 47, 3, 120)
        compressed = zstandard.ZstdCompressor().compress(sample)
        for size, payload in ((0, sample), (len(sample), compressed)):
            content = probe['unpack_script'](pack('<4sII', b'GDSC', 100, size) + payload)
            self.assertEqual(probe['decode'](content), ([], [47], {}, [(120, 3, 0)]))

    def test_member_range(self):
        digest = load('inventory')['digest_region']
        self.assertEqual(digest(BytesIO(b'!abc?'), 1, 3, sha256), sha256(b'abc').hexdigest())
        with self.assertRaises(ValueError):
            digest(BytesIO(b'ab'), 0, 3, sha256)

    def test_translation(self):
        reader = load('read_idol')
        verify = load('verify_idol')
        for key in ('Character/test/name', 'Text/test/text', 'Choice/test/text'):
            for seed in (0, 73):
                self.assertEqual(reader['fnv'](key, seed), verify['hash_key'](key, seed))
        text = '{avatar_first_name}「12:30」{unknown}'
        self.assertEqual(reader['expand'](text, {'avatar_first_name': '例'}), '例「12:30」{unknown}')
        self.assertEqual(verify['unpack_value'](b'abc\0', 4), 'abc')

    def test_smaz(self):
        decode = load('read_idol')['decode_known_label']
        encoded = bytes([226, 4, 249, 254, 95, 187, 22, 106, 12, 254, 0])
        self.assertEqual(decode(encoded, 13), b'image_holder\0')
        self.assertEqual(load('verify_idol')['unpack_value'](encoded, 13), 'image_holder')
        with self.assertRaises(ValueError):
            decode(encoded, 12)
        with self.assertRaises(ValueError):
            decode(encoded[:-1] + b'x', 13)


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    unittest.main()
