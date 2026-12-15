"""Synthetic tests for the Director 10.1 mmap reader; no game files are required."""

import struct
import unittest

from director_10_mmap import parse_0002_fields, read_resource


def make_record(raw: bytes, logical_offset: int) -> bytes:
    text_length_hex = f"{len(raw):X}"
    outer_length = len(raw) + len(text_length_hex) + 3
    return (
        b"\x030002"
        + f"{outer_length:08X}{logical_offset:08X}".encode("ascii")
        + b"\x00"
        + text_length_hex.encode("ascii")
        + b"," + raw + b"\x03"
    )


def make_resource(xmed_body: bytes) -> bytes:
    chunks = []
    def add_chunk(tag: bytes, body: bytes) -> int:
        index = len(chunks)
        chunks.append((tag, body))
        return index

    key_index = add_chunk(b"KEY*", b"")
    cas_index = add_chunk(b"CAS*", struct.pack(">I", 77))
    add_chunk(b"CASt", b"fixture")
    xmed_index = add_chunk(b"XMED", xmed_body)
    key_body = struct.pack(">HHII", 12, 12, 1, 1) + struct.pack(">II4s", xmed_index, 77, b"XMED")
    chunks[key_index] = (b"KEY*", key_body)

    mmap_offset = 44
    mmap_header_size = 24
    mmap_stride = 20
    mmap_body_size = mmap_header_size + len(chunks) * mmap_stride
    cursor = mmap_offset + 8 + mmap_body_size
    chunk_records = []
    for tag, body in chunks:
        chunk_records.append((tag, body, cursor))
        cursor += 8 + len(body)
    mmap_body = struct.pack(">HHII", mmap_header_size, mmap_stride, len(chunks), len(chunks))
    mmap_body += b"\xFF" * (mmap_header_size - len(mmap_body))
    for tag, body, offset in chunk_records:
        mmap_body += struct.pack(">4sII", tag, len(body), offset)
        mmap_body += b"\x00" * (mmap_stride - 12)
    mmap_chunk = b"mmap" + struct.pack(">I", len(mmap_body)) + mmap_body
    resource = bytearray(b"\x00" * mmap_offset + mmap_chunk)
    resource[:4] = b"RIFX"
    resource[8:12] = b"MV93"
    struct.pack_into(">I", resource, 24, mmap_offset)
    for tag, body, offset in chunk_records:
        resource.extend(b"\x00" * (offset - len(resource)))
        resource.extend(tag + struct.pack(">I", len(body)) + body)
    struct.pack_into(">I", resource, 4, len(resource) - 8)
    return bytes(resource)


class Director10MmapTests(unittest.TestCase):
    def test_linked_fields_keep_cr_leading_prose_and_special_bytes(self):
        first = b"\r" + "冒頭の旁白。\r".encode("cp932")
        second = "喬朗\r「台詞」\r".encode("cp932")
        raw = first + second + b"\x86\xA5\xA0"
        body = b"FFFF" + make_record(first, 0) + make_record(second + b"\x86\xA5\xA0", len(first))
        parsed = read_resource(make_resource(body), "fixture.dir")
        self.assertEqual(parsed["xmed_chunk_count"], 1)
        self.assertEqual(len(parsed["fields"]), 2)
        self.assertEqual(parsed["fields"][0]["source_text"], first.decode("cp932"))
        self.assertEqual(parsed["fields"][1]["cast_slot"], 1)
        self.assertEqual(parsed["fields"][1]["source_text"], "喬朗\r「台詞」\r♥\u00a0")
        self.assertEqual(parsed["fields"][1]["text_byte_length"], len(second) + 3)

    def test_bad_length_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "inconsistent 0002 length"):
            parse_0002_fields(b"\x0300020000000100000000\x001,x\x03", chunk_index=3, chunk_offset=0)

    def test_bad_logical_offset_is_rejected(self):
        body = b"FFFF" + make_record(b"text", 4)
        with self.assertRaisesRegex(ValueError, "logical offset"):
            parse_0002_fields(body, chunk_index=3, chunk_offset=0)


def run_tests():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Director10MmapTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    run_tests()
