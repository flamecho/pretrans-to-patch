"""Independently inspect method ownership with and without MethodPtr indirection."""
import _ptp_source_config_c2377310ae as _ptp_config
import json
import struct
import sys
from project import WORK, DURABLE, log, save, sha
sys.path.insert(0, str(WORK / 'diagnostic_aot_v67_20261205'))
from build_original_layout_strings import metadata_streams

def parse(path):
    raw = path.read_bytes()
    streams = metadata_streams(raw)
    name = '#~' if '#~' in streams else '#-'
    table = streams[name]['offset']
    heaps = raw[table + 6]
    valid, = struct.unpack_from('<Q', raw, table + 8)
    counts = {}
    cursor = table + 24
    for index in range(64):
        if valid & 1 << index:
            counts[index], = struct.unpack_from('<I', raw, cursor)
            cursor += 4
    string_size = 4 if heaps & 1 else 2
    guid_size = 4 if heaps & 2 else 2
    blob_size = 4 if heaps & 4 else 2

    def width(index):
        return 4 if counts.get(index, 0) >= 65536 else 2

    def coded(indices, bits):
        return 4 if max((counts.get(i, 0) for i in indices)) >= 1 << 16 - bits else 2
    sizes = {0: 2 + string_size + guid_size * 3, 1: coded([0, 26, 35, 1], 2) + string_size * 2, 2: 4 + string_size * 2 + coded([2, 1, 27], 2) + width(4) + width(6), 3: width(4), 4: 2 + string_size + blob_size, 5: width(6), 6: 8 + string_size + blob_size + width(8)}
    starts = {}
    for index in range(7):
        starts[index] = cursor
        cursor += counts.get(index, 0) * sizes[index]

    def integer(at, size):
        return int.from_bytes(raw[at:at + size], 'little')

    def string(index):
        at = streams['#Strings']['offset'] + index
        return raw[at:raw.index(0, at)].decode('utf-8')
    methods = {}
    for rid in range(1, counts[6] + 1):
        at = starts[6] + (rid - 1) * sizes[6]
        methods[rid] = {'name': string(integer(at + 8, string_size)), 'flags': integer(at + 6, 2), 'rva': integer(at, 4)}
    pointers = [integer(starts[5] + i * sizes[5], sizes[5]) for i in range(counts.get(5, 0))]
    if pointers:
        assert sorted(pointers) == list(range(1, counts[6] + 1))
    types = []
    for rid in range(1, counts[2] + 1):
        at = starts[2] + (rid - 1) * sizes[2]
        short_name = string(integer(at + 4, string_size))
        namespace = string(integer(at + 4 + string_size, string_size))
        start = integer(at + sizes[2] - width(6), width(6))
        types.append({'name': namespace + '.' + short_name if namespace else short_name, 'rid': rid, 'method_list': start})
    ignored_differences = []
    for i, typ in enumerate(types):
        start = typ['method_list']
        end = types[i + 1]['method_list'] if i + 1 < len(types) else counts[6] + 1
        logical = pointers[start - 1:end - 1] if pointers else list(range(start, end))
        positional = list(range(start, end))
        typ['logical_methods'] = logical
        if logical != positional:
            ignored_differences.append({'type': typ['name'], 'type_rid': typ['rid'], 'logical_method_rids': logical, 'without_pointer_table_rids': positional, 'example_logical_methods': [methods[r]['name'] for r in logical[:4]], 'example_without_pointer_methods': [methods[r]['name'] for r in positional[:4]]})
    return {'path': str(path), 'sha256': sha(path), 'table_stream': name, 'method_count': counts[6], 'type_count': counts[2], 'methodptr_count': len(pointers), 'types': types, 'methods': methods, 'ownership_differences_if_methodptr_ignored': ignored_differences}

def main():
    original = parse(WORK / 'dec/Media/Managed/Assembly-CSharp.dll')
    release = parse(WORK / 'build/Media/Managed/Assembly-CSharp.dll')
    safe = parse(WORK / 'diagnostic_aot_v67_20261205/Media/Managed/Assembly-CSharp.dll')
    assert safe['types'] == original['types']
    assert safe['methods'] == original['methods']
    report = {'original': original, 'release': release, 'safe_candidate_metadata_and_method_ownership_equal_source': True, 'safe_candidate_sha256': safe['sha256'], 'runtime_observation': 'New Vita3K log twice reports class.c:3931 cur_slot == class->vtable_size for release.', 'interpretation_limit': 'Conditional static ownership comparison does not prove that this Mono build ignores MethodPtr. Original-layout candidate needs a user launch.', 'runtime_tested': False}
    target = DURABLE / 'Vita3K启动排查_20261205/MethodPtr方法归属独立审计.json'
    save(target, report)
    for row in [original, release]:
        print(row['table_stream'], row['method_count'], row['methodptr_count'], len(row['ownership_differences_if_methodptr_ignored']))
    print(json.dumps(release['ownership_differences_if_methodptr_ignored'][:2], ensure_ascii=False))
    log(_ptp_config.value('text_data_84c661d0f0'))
if __name__ == '__main__':
    main()
