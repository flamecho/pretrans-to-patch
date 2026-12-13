import struct
import unittest
import zlib
import hashlib
from unittest.mock import patch
from qpk_codec import parse, build
import mahou_akb
from mahou_akb import script_structure, rebuild_akb, read_akb, verify_akb


def qpk_fixture(compressed=False):
    raw = b'SYNTHETIC'
    head = struct.pack('<I', 1) + b'\0'*12
    stored = b'CZL\0'+struct.pack('<II', len(zlib.compress(raw)), len(raw))+zlib.compress(raw) if compressed else raw
    flags = len(raw) | (0x40000000 if compressed else 0)
    index = b'QPI\0'+head+struct.pack('<4I', 2048, flags, 2048+len(stored), 0)
    data = b'QPK\0'+head+b'\0'*(2048-20)+stored
    return index, data, raw


def akb_fixture():
    pool = bytearray()
    def name_record(name):
        offset = len(pool)
        raw = name.encode('cp932')
        pool.extend(raw+b'\0')
        return offset, zlib.crc32(raw)
    groups = [name_record(f'group{i}') for i in range(10)]
    files, labels, scripts, names = [], [], {}, []
    for i in range(173):
        count = 18 if i < 53 else 17
        file_name = f'script{i}'
        rel, crc = name_record(file_name)
        first = len(labels)
        lines = []
        for j in range(count):
            label = f'label{i}_{j}'
            label_rel, label_crc = name_record(label)
            labels.append((i, label_rel, label_crc, 1))
            lines.append(f'*{label}\n[message]A[/message]\n')
        raw = ''.join(lines).encode('cp932')
        scripts[i+2] = raw
        files.append((i % 10, rel, crc, first, count, count, 0, 0, count, len(raw)))
        names.append({'pack_id':0, 'filename':file_name+'.KS', 'full':file_name+'.ks', 'member_index':i+2})
    maxima = [max(f[j] for f in files) for j in (5,6,7,8,9,4)]
    header = [0x00424B41,10,173,2994,54948] + maxima
    blob = struct.pack('<11I', *header)+b''.join(struct.pack('<2I', *x) for x in groups)
    blob += b''.join(struct.pack('<10I', *x) for x in files)+b''.join(struct.pack('<4I', *x) for x in labels)+pool
    return blob, scripts, names


class NativeTests(unittest.TestCase):
    def test_qpk_exact_noop_and_replacement(self):
        for compressed in (False, True):
            index, data, original = qpk_fixture(compressed)
            ni, nd, _ = build(index, data, {})
            self.assertEqual((ni, nd), (index, data))
            ni, nd, report = build(index, data, {0: b'LONGER SYNTHETIC PAYLOAD'})
            self.assertEqual(parse(ni, nd)[0]['raw'], b'LONGER SYNTHETIC PAYLOAD')
            self.assertTrue(report[0]['changed'])
            self.assertEqual(parse(index, data)[0]['raw'], original)

    def test_qpk_gap_rejected(self):
        index, data, _ = qpk_fixture()
        altered = bytearray(data)
        altered[21] = 1
        with self.assertRaises(ValueError):
            parse(index, altered)

    def test_ks_display_change_retains_identity(self):
        old = '*start\n[message name="A"]本文[r]次[/message]\n[select word="はい" target="*next"]'.encode('cp932')
        new = '*start\n[message name="B"]译文[r]続[/message]\n[select word="いいえ" target="*next"]'.replace('译文', '本文本文').encode('cp932')
        a, b = script_structure(old), script_structure(new)
        for key in ('labels', 'commands', 'inline', 'counts', 'message_count'):
            self.assertEqual(a[key], b[key])
        self.assertGreater(b['string_capacity_unit_bound'], a['string_capacity_unit_bound'])
        changed = new.replace(b'*next', b'*other')
        self.assertNotEqual(script_structure(new)['commands'], script_structure(changed)['commands'])

    def test_akb_missing_sources_and_wrong_build_rejected(self):
        with self.assertRaises(ValueError):
            rebuild_akb(b'AKB\0', {})
        with self.assertRaises(ValueError):
            read_akb(b'AKB\0')
        with self.assertRaises(ValueError):
            rebuild_akb(b'AKB\0', {}, {}, [])

    def test_akb_full_capacity_roundtrip_and_structure_rejection(self):
        blob, scripts, names = akb_fixture()
        self.assertEqual(len(read_akb(blob)['files']), 173)
        # Only the test substitutes a digest for this entirely generated fixture;
        # the public production profile keeps the original title hash guard.
        with patch.object(mahou_akb, 'ORIGINAL_AKB_SHA256', hashlib.sha256(blob).hexdigest()):
            noop, report = rebuild_akb(blob, {}, scripts, names)
            self.assertEqual(noop, blob)
            self.assertEqual(report['source_scripts_validated'], 173)
            patched = {2: scripts[2].replace(b']A[', b']LONGER SYNTHETIC TEXT[')}
            changed, report = rebuild_akb(blob, patched, scripts, names)
            self.assertEqual(len(changed), len(blob))
            self.assertEqual(report['changed_script_count'], 1)
            self.assertTrue(verify_akb(blob, changed, patched, scripts, names)['valid'])
            with self.assertRaisesRegex(ValueError, 'Unknown patched KS member'):
                rebuild_akb(blob, {99999:b'UNKNOWN'}, scripts, names)
            with self.assertRaisesRegex(ValueError, 'Unknown staged KS member'):
                verify_akb(blob, blob, {99999:b'UNKNOWN'}, scripts, names)
            bad = {2: scripts[2].replace(b'*label0_0', b'*changed_label')}
            with self.assertRaises(ValueError):
                rebuild_akb(blob, bad, scripts, names)


if __name__ == '__main__':
    unittest.main()
