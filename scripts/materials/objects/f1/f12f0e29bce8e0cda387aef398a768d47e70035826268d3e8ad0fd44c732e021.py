"""Static, read-only native resource-carrier audit for TYB MAIN PSV."""
from pathlib import Path
import hashlib
import json
import struct
import sys
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK))
from project import DEPS, log
from title_psarc import Psarc
sys.path.insert(0, str(DEPS))
import UnityPy

def digest(data):
    return hashlib.sha256(data).hexdigest()

def descriptor_positions(raw):
    metadata_size, file_size, version, data_offset = struct.unpack_from('>IIII', raw)
    assert version == 15 and raw[16:20] == b'\x00\x00\x00\x00'
    pos = raw.index(0, 20) + 1
    platform = struct.unpack_from('<i', raw, pos)[0]
    pos += 4
    tree_flag = raw[pos]
    pos += 1
    assert tree_flag == 0
    count = struct.unpack_from('<i', raw, pos)[0]
    pos += 4
    for _ in range(count):
        class_id = struct.unpack_from('<i', raw, pos)[0]
        pos += 4 + (16 if class_id < 0 else 0) + 16
    object_count = struct.unpack_from('<i', raw, pos)[0]
    pos += 4
    result = []
    for _ in range(object_count):
        pos = pos + 3 & ~3
        result.append(pos)
        pos += 25
    return (result, {'metadata_size': metadata_size, 'file_size': file_size, 'format': version, 'data_offset': data_offset, 'platform': platform, 'type_count': count, 'object_count': object_count, 'table_end': pos})

def read_unity(path):
    raw = path.read_bytes()
    env = UnityPy.load(str(path))
    parsed = next(iter(env.files.values()))
    positions, header = descriptor_positions(raw)
    assert len(positions) == len(parsed.objects)
    normalized = bytearray(raw[:header['data_offset']])
    normalized[4:8] = b'\x00' * 4
    for pos in positions:
        normalized[pos + 8:pos + 16] = b'\x00' * 8
    extents = sorted(((obj.byte_start, obj.byte_start + obj.byte_size, obj.path_id) for obj in parsed.objects.values()))
    assert all((0 <= start <= end <= len(raw) for start, end, _ in extents))
    overlaps = [(a[2], b[2]) for a, b in zip(extents, extents[1:]) if a[1] > b[0]]
    assert not overlaps
    return (raw, parsed, bytes(normalized), header, extents)

def main():
    log('Resource compatibility audit resumed: checking native Unity 5.4 PSV metadata, object extents and PSARC block directories without changing installed files.')
    source = WORK / 'psarc/Media/resources.assets'
    source_raw, original, original_meta, original_header, _ = read_unity(source)
    report = {'scope': 'Static resource-carrier audit; no game or emulator launched.', 'runtime_tested': False, 'source_header': original_header, 'variants': {}}
    for label, rel in [('release', 'build/Media/resources.assets'), ('native_font_probe', 'diagnostic_native_font_streamed_v2_20261205/Media/resources.assets')]:
        path = WORK / rel
        raw, parsed, metadata, header, extents = read_unity(path)
        changed = [pid for pid, obj in parsed.objects.items() if obj.get_raw_data() != original.objects[pid].get_raw_data()]
        descriptors_equal = all(((o.path_id, o.type_id, o.class_id, o.is_destroyed, o.is_stripped) == (original.objects[pid].path_id, original.objects[pid].type_id, original.objects[pid].class_id, original.objects[pid].is_destroyed, original.objects[pid].is_stripped) for pid, o in parsed.objects.items()))
        assert metadata == original_meta
        assert descriptors_equal
        font = parsed.objects[4384].read_typetree()
        texture = parsed.objects[10].read_typetree()
        report['variants'][label] = {'file': str(path), 'sha256': digest(raw), 'header': header, 'metadata_equal_except_file_size_and_object_extents': True, 'normalized_metadata_sha256': digest(metadata), 'descriptor_identity_and_flags_equal': descriptors_equal, 'object_order_equal': list(parsed.objects) == list(original.objects), 'objects_changed': len(changed), 'changed_object_type_counts': {str(t): sum((1 for pid in changed if parsed.objects[pid].class_id == t)) for t in sorted({parsed.objects[pid].class_id for pid in changed})}, 'bounds_and_nonoverlap_valid': True, 'all_data_starts_multiple_of_eight': all((start % 8 == 0 for start, _, _ in extents)), 'font_glyphs': len(font['m_CharacterRects']), 'texture_dimensions': [texture['m_Width'], texture['m_Height']], 'texture_format': texture['m_TextureFormat'], 'texture_stream': texture['m_StreamData'], 'texture_object_identical_source': parsed.objects[10].get_raw_data() == original.objects[10].get_raw_data()}
    arc_source = Psarc(WORK / 'dec/archive.psarc')
    report['psarc'] = {}
    for label, rel in [('source', 'dec/archive.psarc'), ('release', 'build/archive.psarc'), ('native_font_probe', 'diagnostic_native_font_streamed_v2_20261205/archive.psarc')]:
        path = WORK / rel
        if not path.exists():
            report['psarc'][label] = {'path': str(path), 'exists': False}
            continue
        archive = Psarc(path)
        entries = []
        previous_end = archive.toc_size
        expected_index = 0
        for index, entry in enumerate(archive.entries):
            blocks = archive.blocks(index)
            assert entry['offset'] == previous_end
            assert entry['index'] == expected_index
            assert len(archive.read_index(index)) == entry['size']
            previous_end += sum((len(raw) for _, raw in blocks))
            expected_index += len(blocks)
            entries.append({'name': archive.names[index - 1] if index else '<names>', 'size': entry['size'], 'offset': entry['offset'], 'blocks': len(blocks), 'digest_equal_source': entry['digest'] == arc_source.entries[index]['digest']})
        assert previous_end == len(archive.raw)
        assert expected_index == len(archive.block_sizes)
        assert archive.names == arc_source.names
        report['psarc'][label] = {'path': str(path), 'sha256': digest(archive.raw), 'bytes': len(archive.raw), 'entry_order_equal_source': True, 'blocks_contiguous_and_exactly_cover_file': True, 'entries': entries, 'unchanged_member_compressed_bytes_equal': [name for name in archive.names if archive.read(name) == arc_source.read(name) and archive.blocks(archive.byname[name]) == arc_source.blocks(arc_source.byname[name])]}
    report['conclusion'] = ['No changed Unity version/platform/endianness/type-tree/type identity/external references/object order or descriptor flags detected.', 'Native-font probe preserves the original Texture2D object byte-for-byte and external 2048x4096 Alpha8 carrier.', 'No PSARC directory/block-boundary defect established by independent structural checks.', 'These checks do not prove native loading success; the new Mono virtual-method-table assertion must be handled separately.']
    output = Path(__file__).with_name('resource_carrier_audit.json')
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(output), 'variants': report['variants'], 'psarc_keys': list(report['psarc'])}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
