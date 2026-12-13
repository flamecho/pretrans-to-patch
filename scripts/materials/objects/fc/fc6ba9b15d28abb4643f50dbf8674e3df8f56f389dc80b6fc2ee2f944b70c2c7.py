"""Rebuild title-owned font/script ranges without moving any media extent."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections
import hashlib
import json
import struct
import sys
import zlib
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake import REPORT, SOURCE, ISO, record
from build_font import encode
from yox_codec import read_script, opcode_arities
OUT = WORK / 'build/resources_v1'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def sampled_crc(data):
    return zlib.crc32(data if len(data) < 128 else data[:64] + data[-64:])

def align(value, unit=2048):
    return (value + unit - 1) // unit * unit

def read_pack(data):
    assert data[:4] == b'PACK'
    count, check = struct.unpack_from('<II', data, 4)
    directory = data[12:12 + count * 144]
    assert sampled_crc(directory) == check
    records = []
    for i in range(count):
        h1, h2, offset, size = struct.unpack_from('<4I', directory, i * 144)
        name = directory[i * 144 + 16:(i + 1) * 144].split(b'\x00', 1)[0].decode('cp932')
        assert zlib.crc32(name.upper().encode('cp932')) == h2
        assert offset + size <= len(data)
        assert sampled_crc(data[offset:offset + size]) == h1
        records.append({'index': i, 'name': name, 'offset': offset, 'size': size, 'hash_fields': [h1, h2]})
    assert [r['hash_fields'][1] for r in records] == sorted((r['hash_fields'][1] for r in records))
    return records

def font_pack():
    original = (WORK / 'source/image/PACK/FONT.BIN').read_bytes()
    records = read_pack(original)
    old = {r['name']: r for r in records}
    payloads = {p.name: p.read_bytes() for p in (WORK / 'build/font_v1').iterdir() if p.is_file()}
    for name in ('SMALL.HFD', 'SMALL_00.GIM'):
        r = old[name]
        payloads[name] = original[r['offset']:r['offset'] + r['size']]
    assert len(payloads) == 94
    names = sorted(payloads, key=lambda s: zlib.crc32(s.upper().encode('cp932')))
    data = bytearray(align(12 + len(names) * 144, 16))
    data[:12] = b'PACK' + struct.pack('<II', len(names), 0)
    for i, name in enumerate(names):
        payload = payloads[name]
        start = align(len(data), 16)
        data.extend(bytes(start - len(data)))
        data.extend(payload)
        raw_name = name.encode('cp932')
        entry = struct.pack('<4I', sampled_crc(payload), zlib.crc32(raw_name), start, len(payload)) + raw_name.ljust(128, b'\x00')
        data[12 + i * 144:12 + (i + 1) * 144] = entry
    struct.pack_into('<I', data, 8, sampled_crc(data[12:12 + len(names) * 144]))
    readback = read_pack(data)
    assert len(readback) == 94
    for r in readback:
        assert data[r['offset']:r['offset'] + r['size']] == payloads[r['name']]
    (OUT / 'FONT.BIN').write_bytes(data)
    return bytes(data)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    layout = json.loads((WORK / 'translation_layout.json').read_text('utf-8'))
    assert not layout['report']['over_budget_pages'], 'Layout still has over-budget pages'
    targets = {(r['file'], r['pool_offset']): r for r in layout['records']}
    mapping = json.loads((WORK / 'glyph_map.json').read_text('utf-8'))
    parsed = json.loads((WORK / 'yox_parsed.json').read_text('utf-8'))
    replacements = {'PACK/FONT.BIN': font_pack()}
    scripts = []
    changed_count = 0
    arities = opcode_arities()
    for script in parsed:
        original = (WORK / script['path']).read_bytes()
        code_size = script['code_size']
        code = bytearray(original[32:32 + code_size])
        pool = original[32 + code_size:]
        new_pool = bytearray()
        redirects = {}
        text = {}
        cursor = 0
        while cursor < len(pool):
            end = pool.index(0, cursor)
            redirects[cursor] = len(new_pool)
            target = targets.get((script['path'], cursor))
            payload = pool[cursor:end] if target is None else encode(target['target_wrapped'], mapping)
            if target:
                changed_count += 1
            new_pool.extend(payload + b'\x00')
            text[cursor] = payload
            cursor = end + 1
        operand_ranges = []
        for ref in script['string_refs']:
            assert ref['value'] in redirects
            where = ref['value_code_offset']
            assert struct.unpack_from('<I', code, where)[0] == ref['value']
            struct.pack_into('<I', code, where, redirects[ref['value']])
            operand_ranges.append((where, where + 4))
        header = bytearray(original[:32])
        struct.pack_into('<I', header, 12, len(new_pool))
        rebuilt = bytes(header + code + new_pool)
        check = read_script(rebuilt, arities)
        assert len(check['instructions']) == len(script['instructions'])
        for a, b in zip(script['instructions'], check['instructions']):
            assert (a['offset'], a['opcode'], a['length']) == (b['offset'], b['opcode'], b['length'])
            for x, y in zip(a['args'], b['args']):
                assert x['kind'] == y['kind']
                if x['kind'] not in (4, 64):
                    assert x['value'] == y['value']
        for a, b in zip(script['string_refs'], check['string_refs']):
            assert new_pool[b['value']:].split(b'\x00', 1)[0] == text[a['value']]
        name = script['path'].split('source/image/', 1)[1]
        replacements[name] = rebuilt
        path = OUT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(rebuilt)
        scripts.append({'name': name, 'source_size': len(original), 'size': len(rebuilt), 'source_sha256': sha(original), 'sha256': sha(rebuilt), 'instruction_and_branch_identity': True, 'references': len(script['string_refs'])})
    assert changed_count == len(targets)
    info = json.loads((REPORT / 'intake.json').read_text('utf-8'))
    entries = info['pack_entries']
    owned = [r for r in entries if r['name'].startswith('SCRIPT/') or r['name'] == 'PACK/FONT.BIN']
    for r in owned:
        if r['name'] not in replacements:
            replacements[r['name']] = (WORK / 'source/image' / r['name']).read_bytes()
    regions = [[761856, 1228800], [1173913600, 1176739840]]
    for r in owned:
        assert any((a <= r['offset'] and r['offset'] + r['size'] <= b for a, b in regions)), r
    assert all((r['name'] in replacements for r in owned))
    for r in entries:
        if r not in owned:
            assert not any((max(a, r['offset']) < min(b, r['offset'] + r['size']) for a, b in regions)), r
    assignments = {}
    used = [a for a, b in regions]
    for name, data in sorted(replacements.items(), key=lambda x: (-align(len(x[1])), x[0])):
        fits = [i for i, (a, b) in enumerate(regions) if used[i] + align(len(data)) <= b]
        assert fits, ('Resources exceed proven owned ranges', name, len(data), used, regions)
        choice = min(fits, key=lambda i: regions[i][1] - used[i])
        assignments[name] = {'offset': used[choice], 'size': len(data), 'region': choice, 'sha256': sha(data)}
        used[choice] += align(len(data))
    iso = ISO(SOURCE)
    image_entry = iso.find('PSP_GAME/USRDIR/image.bin')
    base = image_entry['lba'] * 2048
    directory_size = 12 + len(entries) * 144
    iso.f.seek(base)
    directory_original = iso.f.read(directory_size)
    assert sampled_crc(directory_original[12:]) == struct.unpack_from('<I', directory_original, 8)[0]
    directory = bytearray(directory_original)
    for r in owned:
        a = assignments[r['name']]
        index = 12 + r['index'] * 144
        assert struct.unpack_from('<4I', directory, index) == (*r['hash_fields'], r['offset'], r['size'])
        struct.pack_into('<I', directory, index, sampled_crc(replacements[r['name']]))
        struct.pack_into('<II', directory, index + 8, a['offset'], a['size'])
    struct.pack_into('<I', directory, 8, sampled_crc(directory[12:]))
    segments = [{'relative_offset': 0, 'file': 'image_directory.bin', 'data': bytes(directory), 'source': directory_original}]
    for i, (a, b) in enumerate(regions):
        iso.f.seek(base + a)
        original = iso.f.read(b - a)
        segment = bytearray(original)
        for name, rec in assignments.items():
            if rec['region'] == i:
                start = rec['offset'] - a
                segment[start:start + rec['size']] = replacements[name]
        segments.append({'relative_offset': a, 'file': f'image_region_{i}.bin', 'data': bytes(segment), 'source': original})
    manifests = []
    for s in segments:
        (OUT / s['file']).write_bytes(s['data'])
        manifests.append({'iso_offset': base + s['relative_offset'], 'image_offset': s['relative_offset'], 'file': s['file'], 'size': len(s['data']), 'source_sha256': sha(s['source']), 'sha256': sha(s['data'])})
    boot_entry = iso.find('PSP_GAME/SYSDIR/BOOT.BIN')
    boot = iso.read_file(boot_entry)
    boot_same = boot == (WORK / 'source/EBOOT.ELF').read_bytes()
    (OUT / 'BOOT.original.BIN').write_bytes(boot)
    report = {'status': 'PASS_RESOURCES_STATIC_EXECUTABLE_AND_RELEASE_PENDING', 'font_pack_size': len(replacements['PACK/FONT.BIN']), 'font_members': 94, 'script_members': len(owned) - 1, 'ordinary_scripts': len(scripts), 'translated_slots': changed_count, 'regions': [{'start': a, 'end': b, 'used_aligned': used[i] - a, 'free': b - used[i]} for i, (a, b) in enumerate(regions)], 'payload_total': sum((len(v) for v in replacements.values())), 'assignments': assignments, 'segments': manifests, 'scripts': scripts, 'boot_bin_equals_decrypted_eboot': boot_same, 'boot_bin_source_sha256': sha(boot), 'pack_hash_algorithm': 'h2=CRC32(uppercase filename); h1=CRC32(first64+last64) if size>=128 else full bytes; header check=same sampled CRC of directory', 'runtime_tested': False}
    (REPORT / '资源重建核验_v1.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    print({k: v for k, v in report.items() if k not in ('assignments', 'scripts', 'segments')})
    record(f"原生FONT/PACK已重建{len(replacements['PACK/FONT.BIN'])}字节/94成员；{len(scripts)}普通脚本池回写并重解析，分支及非字符串操作数保持。字体区与脚本区联合容纳全部资源，媒体偏移不变；BOOT镜像是否等于解密EBOOT：{boot_same}。尚待最终差分封包。")
if __name__ == '__main__':
    main()
