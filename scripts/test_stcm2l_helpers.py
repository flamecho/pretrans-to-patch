"""Synthetic tests for guarded resource helpers; no game data or execution."""
import struct
import unittest
import zlib

from _lib import gstl32, stcm2l4
from read_vita_fself import decode_fself
from semantic_wrap import plan_wrap


def script_fixture():
    start, field = 92, 144
    text = '仮'.encode() + b'\0'
    second = field + 16 + len(text)
    first = struct.pack('<4I', 0, 0x400, 3, second - start)
    first += struct.pack('<3I', field, 0, 0)
    first += struct.pack('<3I', 0xffffff41, second, 0x40000000)
    first += struct.pack('<3I', 0x40000005, 0, 0)
    first += struct.pack('<4I', 0, 1, 1, len(text)) + text
    code = first + struct.pack('<4I', 1, start, 0, 16)
    exp = start + len(code) + 12
    link = exp + 40 + 16
    header = bytearray(80)
    header[:6] = b'STCM2L'
    struct.pack_into('<4I', header, 32, exp, 1, 2, link)
    export = struct.pack('<I', 0) + b'main'.ljust(32, b'\0') + struct.pack('<I', start)
    tail = struct.pack('<2I', 0, link + 64) + bytes(56)
    return bytes(header) + b'CODE_START_\0' + code + b'EXPORT_DATA\0' + export + b'COLLECTION_LINK\0' + tail, field


def table_fixture(footer):
    records = struct.pack('<4I', 7, 0, 9, 2)
    columns = struct.pack('<4H', 2, 0, 5, 4)
    pool = b'a\0b\0'
    h = [int.from_bytes(b'GBNL' if footer else b'GSTL', 'little'), 1, 16, 4, 0,
         0 if footer else 64, 2, 8, 2, 16 if footer else 80, 2, 24 if footer else 88, 4, 0, 0, 0]
    if footer:
        payload = records + columns + pool
        return payload + bytes((-len(payload)) % 16) + struct.pack('<16I', *h)
    return struct.pack('<16I', *h) + records + columns + pool


def fself_fixture():
    eh = bytearray(52)
    eh[:7] = b'\x7fELF\x01\x01\x01'
    struct.pack_into('<HHI', eh, 16, 2, 40, 1)
    struct.pack_into('<II', eh, 28, 52, 0)
    struct.pack_into('<6H', eh, 40, 52, 32, 2, 0, 0, 0)
    payloads = [(0x100, b'first'), (0x200, b'second')]
    # Non-monotonic descriptor order is intentional.
    descriptors = [payloads[1], payloads[0]]
    phs = b''.join(struct.pack('<8I', 1, p, 0x81000000 + p, 0, len(raw), len(raw), 5, 4) for p, raw in descriptors)
    data = bytearray(0x300)
    data[:4] = b'SCE\0'
    struct.pack_into('<H', data, 8, 0xc0)
    struct.pack_into('<QQ', data, 64, 0x100, 0x140)
    struct.pack_into('<Q', data, 88, 0x180)
    data[0x100:0x134] = eh
    data[0x140:0x180] = phs
    cursor = 0x200
    for i, (_, raw) in enumerate(descriptors):
        packed = zlib.compress(raw)
        struct.pack_into('<QQIIII', data, 0x180 + i * 32, cursor, len(packed), 2, 0, 2, 0)
        data[cursor:cursor + len(packed)] = packed
        cursor += len(packed)
    expected = bytearray(0x200 + len(payloads[1][1]))
    expected[:52] = eh
    expected[52:116] = phs
    for p, raw in payloads:
        expected[p:p + len(raw)] = raw
    return bytes(data), bytes(expected)


class Helpers(unittest.TestCase):
    def test_typed_relocation_and_exact_restore(self):
        source, field = script_fixture()
        edited, proof, mapping = stcm2l4.rewrite(source, {field: '测试很长的译文'})
        old, _ = stcm2l4.layout(source)
        new, _ = stcm2l4.layout(edited)
        self.assertTrue(proof['inverse_identical'])
        self.assertTrue(proof['untouched_intervals_identical'])
        self.assertEqual(len(old), len(new))
        commands = list(new)
        self.assertEqual(new[commands[0]][1], 0x400)
        self.assertEqual(new[commands[1]][1], commands[0])
        self.assertEqual(stcm2l4.u(edited, commands[0] + 32), commands[1])
        restored, _, _ = stcm2l4.rewrite(edited, {mapping[field]: '仮'})
        self.assertEqual(restored, source)

    def test_tables_append_and_preserve_numeric_fields(self):
        for footer in (False, True):
            with self.subTest(footer=footer):
                source = table_fixture(footer)
                old = gstl32.read(source)
                result = gstl32.rewrite(source, {(0, 4): '简体中文'})
                new = gstl32.read(result)
                self.assertEqual([v['text'] for v in new['values']], ['简体中文', 'b'])
                self.assertEqual(result[new['base']:new['base'] + 4], source[old['base']:old['base'] + 4])
                self.assertEqual(result[new['base'] + 8:new['base'] + 16], source[old['base'] + 8:old['base'] + 16])
                self.assertEqual(new['strings'][0], 'a')
                self.assertRaises(AssertionError, gstl32.rewrite, source, {(0, 0): 'not a string column'})

    def test_nonmonotonic_fself_order(self):
        source, expected = fself_fixture()
        elf, info = decode_fself(source)
        self.assertEqual(elf, expected)
        self.assertFalse(info['bootability_verified'])
        damaged = bytearray(source)
        struct.pack_into('<I', damaged, 0x180 + 24, 1)
        self.assertRaises(ValueError, decode_fself, damaged)

    def test_wrap_span_guard_and_backward_compatibility(self):
        text = '甲，乙丙丁戊'
        def cost(a, b):
            return (0, 0, 0) if a.endswith('，') else (1, 0, 0)
        baseline = ['甲，', '乙丙丁戊']
        default = plan_wrap(['a', 'b'], baseline, list(text), len, cost, 5)
        self.assertEqual(default.lines, tuple(baseline))
        guarded = plan_wrap(['a', 'b'], baseline, list(text), len, cost, 5,
                            span_valid=lambda line, row: len(line) >= 3)
        self.assertEqual(guarded.lines, ('甲，乙', '丙丁戊'))
        self.assertEqual(''.join(guarded.lines), text)
        self.assertIsNone(plan_wrap(['a'], [text], list(text), len, cost, 7))


if __name__ == '__main__':
    unittest.main()
