import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from shs_hxp import Archive, unpack_lz


SCRIPT = Path(__file__).with_name('shs_hxp.py')


def u32le(value):
    return value.to_bytes(4, 'little')


def literal_lz(data):
    size = len(data)
    if size <= 29:
        return bytes([size - 1]) + data
    if size <= 285:
        return b'\x1d' + bytes([size - 30]) + data
    if size <= 0x1011d:
        return b'\x1e' + (size - 286).to_bytes(2, 'big') + data
    return b'\x1f' + size.to_bytes(4, 'big') + data


def shs6(payload, compressed=False):
    encoded = literal_lz(payload) if compressed else payload
    stored = len(encoded) if compressed else 0
    header = b'SHS6' + u32le(1) + u32le(12)
    body = header + u32le(stored) + u32le(len(payload)) + encoded
    return body + u32le(len(body) + 4)


def shs7(name, payload, compressed=False):
    encoded = literal_lz(payload) if compressed else payload
    stored = len(encoded) if compressed else 0
    name_bytes = name.encode('ascii')
    width = 1 + 4 + len(name_bytes) + 1
    directory_length = width + 1  # record plus bucket terminator
    member_offset = 16 + directory_length
    record = bytes([width]) + member_offset.to_bytes(4, 'big') + name_bytes + b'\0'
    directory = record + b'\0'
    header = b'SHS7' + u32le(1) + u32le(directory_length) + u32le(16)
    body = header + directory + u32le(stored) + u32le(len(payload)) + encoded
    return body + u32le(len(body) + 4)


class ShsHxpTests(unittest.TestCase):
    def test_lz_short_literal_and_back_reference(self):
        self.assertEqual(unpack_lz(b'\x02abc\x28', 6), b'abcabc')

    def test_lz_extended_literal(self):
        source = bytes(range(40))
        self.assertEqual(unpack_lz(literal_lz(source), len(source)), source)

    def test_lz_rejects_invalid_distance_and_trailing_input(self):
        with self.assertRaises(ValueError):
            unpack_lz(b'\x20', 3)
        with self.assertRaises(ValueError):
            unpack_lz(b'\x00A\x00', 1)

    def test_shs6_raw_and_compressed_members(self):
        for compressed in (False, True):
            archive = Archive(shs6(b'hello', compressed))
            self.assertEqual(archive.format, 'SHS6')
            self.assertEqual(len(archive.members), 1)
            self.assertEqual(archive.members[0].name, '000')
            self.assertEqual(archive.read(archive.members[0]), b'hello')

    def test_shs7_named_member(self):
        archive = Archive(shs7('scene_01', b'script body', compressed=True))
        self.assertEqual(archive.format, 'SHS7')
        self.assertEqual(archive.members[0].name, 'scene_01')
        self.assertEqual(archive.read(archive.members[0]), b'script body')

    def test_bad_trailer_is_rejected(self):
        raw = bytearray(shs6(b'hello'))
        raw[-4:] = u32le(len(raw) + 1)
        with self.assertRaises(ValueError):
            Archive(bytes(raw))

    def test_cli_writes_decoded_files_and_path_free_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary)
            source = temp / 'sample.hxp'
            output = temp / 'decoded'
            source.write_bytes(shs7('scene_01', b'text'))
            result = subprocess.run([sys.executable, str(SCRIPT), str(output), str(source)],
                                    capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((output / 'sample' / 'scene_01.bin').read_bytes(), b'text')
            manifest = json.loads((output / 'hxp_manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(manifest[0]['archive_name'], 'sample.hxp')
            self.assertNotIn('source', manifest[0])


if __name__ == '__main__':
    unittest.main()
