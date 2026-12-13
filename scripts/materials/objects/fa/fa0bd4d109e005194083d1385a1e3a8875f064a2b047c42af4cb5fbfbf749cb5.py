"""Build isolated fixed-size name-keyboard raw label delta, then parse fully.

The writer performs only a guarded equal-byte-length replacement.  A separate
schema-independent PSB array/string decoder reads source and output afterward.
No source or existing config archive is modified.
"""
from __future__ import annotations
import hashlib
import json
import struct
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
SOURCE = WORK / 'plain/config_psb/name.psb'
PRODUCTION_BASELINE = WORK / 'production_config_archive_20261204_r1/readback/config/name.psb.m'
ROOT = WORK / 'production_keyboard_label_20261204_r1'
OUTPUT = ROOT / 'name.psb.m'
RECEIPT = ROOT / 'keyboard_label_validation.json'
OFFSET = 10937
OLD, NEW = ('記', '符')

def digest(data):
    return hashlib.sha256(data).hexdigest()

class RawArrayStringPSB:
    """Independent bounded decoder for this complete array-only PSB v2 tree."""

    def __init__(self, data):
        self.data = data
        assert data[:8] == b'PSB\x00\x02\x00\x00\x00'
        self.header = struct.unpack_from('<10I', data)
        _, _, self.key_field, self.names, self.string_index, self.string_data, self.chunk_offsets, self.chunk_lengths, self.chunk_data, self.entries = self.header
        offsets, string_index_end = self.uint_array(self.string_index)
        assert string_index_end == self.string_data
        self.strings = []
        self.string_extents = []
        for offset in offsets:
            start = self.string_data + offset
            end = data.index(0, start)
            assert self.string_data <= start <= end < self.chunk_offsets
            self.strings.append(data[start:end].decode('utf-8'))
            self.string_extents.append([start, end + 1])
        self.references = []
        self.objects_seen = 0
        self.root = self.node(self.entries, [])
        assert self.root is not None and self.objects_seen < 1000

    def uint_array(self, start):
        data = self.data
        width = data[start] - 12
        assert 1 <= width <= 4
        count = int.from_bytes(data[start + 1:start + 1 + width], 'little')
        pos = start + 1 + width
        value_width = data[pos] - 12
        assert 1 <= value_width <= 4 and count <= 10000
        pos += 1
        end = pos + count * value_width
        assert end <= len(data)
        return ([int.from_bytes(data[pos + i * value_width:pos + (i + 1) * value_width], 'little') for i in range(count)], end)

    def node(self, start, path):
        self.objects_seen += 1
        assert self.objects_seen <= 1000
        tag = self.data[start]
        if tag == 1:
            return None
        if tag == 32:
            offsets, base = self.uint_array(start + 1)
            return [self.node(base + offset, path + [index]) for index, offset in enumerate(offsets)]
        if 21 <= tag <= 24:
            width = tag - 20
            index = int.from_bytes(self.data[start + 1:start + 1 + width], 'little')
            assert index < len(self.strings)
            self.references.append({'path': path, 'reference_byte_offset': start, 'string_index': index})
            return self.strings[index]
        raise AssertionError(f'UnexpectedPSBtag{tag:#x}at{start:#x}')

def main():
    verify_existing = '--verify-existing' in sys.argv[1:]
    if ROOT.exists() and (not verify_existing):
        raise FileExistsError(ROOT)
    before = SOURCE.read_bytes()
    baseline = PRODUCTION_BASELINE.read_bytes()
    assert before == baseline
    old_bytes, new_bytes = (OLD.encode('utf-8'), NEW.encode('utf-8'))
    assert len(old_bytes) == len(new_bytes) == 3
    assert before[OFFSET:OFFSET + 4] == old_bytes + b'\x00'
    after = before[:OFFSET] + new_bytes + before[OFFSET + 3:]
    assert len(after) == len(before)
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
    assert changed == list(range(OFFSET, OFFSET + 3))
    if verify_existing:
        assert ROOT.exists() and OUTPUT.read_bytes() == after
    else:
        ROOT.mkdir()
        OUTPUT.write_bytes(after)
    source_tree = RawArrayStringPSB(SOURCE.read_bytes())
    readback_bytes = OUTPUT.read_bytes()
    target_tree = RawArrayStringPSB(readback_bytes)
    assert readback_bytes == after
    assert source_tree.header == target_tree.header
    assert source_tree.string_extents == target_tree.string_extents
    assert source_tree.references == target_tree.references
    assert len(source_tree.strings) == len(target_tree.strings) == 98
    string_diffs = [i for i, (a, b) in enumerate(zip(source_tree.strings, target_tree.strings)) if a != b]
    assert string_diffs == [95]
    assert source_tree.string_extents[95] == [OFFSET, OFFSET + 4]
    assert len(source_tree.root) == len(target_tree.root) == 55
    assert source_tree.root[54][0] == OLD and target_tree.root[54][0] == NEW
    expected_root = [x.copy() if isinstance(x, list) else x for x in source_tree.root]
    expected_root[54][0] = NEW
    assert target_tree.root == expected_root
    matching = [x for x in source_tree.references if x['string_index'] == 95]
    assert len(matching) == 1 and matching[0]['path'] == [54, 0]
    assert all((a is None or a[1] == b[1] for a, b in zip(source_tree.root, target_tree.root)))
    assert SOURCE.read_bytes() == before and PRODUCTION_BASELINE.read_bytes() == baseline
    receipt = {'date': '2026-12-04', 'status': 'PASS', 'member': 'name', 'runtime_tested': False, 'source': str(SOURCE), 'source_sha256': digest(before), 'production_baseline': str(PRODUCTION_BASELINE), 'production_baseline_sha256': digest(baseline), 'target': str(OUTPUT), 'target_sha256': digest(after), 'bytes': len(after), 'source_modified': False, 'existing_archive_modified': False, 'source_label': OLD, 'target_label': NEW, 'root_path': [54, 0], 'string_table_index': 95, 'utf8_offset': OFFSET, 'changed_byte_count': len(changed), 'changed_bytes': [{'offset': i, 'offset_hex': hex(i), 'source': before[i], 'target': after[i]} for i in changed], 'header_and_all_offsets_unchanged': True, 'string_reference_graph_unchanged': True, 'all_other_97_strings_unchanged': True, 'all_55_root_entries_preserved_except_label': True, 'original_and_target_objects_differ_only_at': 'root[54][0]', 'all_input_character_tables_unchanged': True, 'all_null_or_spacing_slots_unchanged': True, 'full_root_source': source_tree.root, 'full_root_target': target_tree.root, 'full_string_extents': source_tree.string_extents, 'full_string_reference_graph': source_tree.references, 'label_references': matching, 'independent_readback_method': 'Writer changes3guardedUTF8bytes only, noPSBserialization. Independent RawArrayStringPSB decoder readsheader, all98stringNULextents, all55rootentries, allarrayoffsets/nulls/stringreferences from saved source and saved output; the only object difference is root[54][0].', 'consumer_evidence': 'namedialog.psbmain/4:open loadsconfig/name.psb.root; instructions83-86 printentry[0]. Chosenentry[1]feedsselectChar; entry[1]isbyte-identical. NoJapanese-label lookup is performed in this consumer.'}
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    verified = json.loads(RECEIPT.read_text(encoding='utf-8'))
    assert verified['status'].startswith('PASS') and verified['target_sha256'] == digest(OUTPUT.read_bytes())
    print(json.dumps({k: v for k, v in verified.items() if not k.startswith('full_')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
