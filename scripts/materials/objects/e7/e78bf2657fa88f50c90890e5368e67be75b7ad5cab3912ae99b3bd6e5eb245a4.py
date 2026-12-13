"""Independent parsers of native Wind payloads, optionally read from final ISO."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from font_codec import decode as decode_texture, scalar_cell
from resume_intake import WORK, REPORT, save, progress

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def archive(blob):
    first = struct.unpack_from('<I', blob)[0]
    assert first == 86016
    result, previous = ([], first)
    for word in range(0, first, 8):
        start, size = struct.unpack_from('<II', blob, word)
        if start == size == 3452816845:
            assert blob[word:first] == b'\xcd' * (first - word)
            break
        if start == size == 0:
            result.append((0, 0, b''))
            continue
        assert start % 2048 == 0 and start >= previous and (start + size <= len(blob)), (word, start, size)
        result.append((start, size, blob[start:start + size]))
        previous = start + size
    assert len(result) == 10595
    return result

def pak(blob):
    n = struct.unpack_from('<I', blob)[0]
    assert n == 25
    result, previous = ([], 4 + n * 8)
    for i in range(n):
        field = 4 + i * 4
        start = field + struct.unpack_from('<I', blob, field)[0]
        size = struct.unpack_from('<I', blob, 4 + n * 4 + i * 4)[0]
        assert start >= previous and start % 32 == 0 and (start + size <= len(blob))
        result.append(blob[start:start + size])
        previous = start + size
    assert previous == len(blob)
    return result

def read_iso_members(path):
    sys.path.insert(0, _ptp_config.value('input_569dbc822a'))
    import pycdlib
    iso = pycdlib.PyCdlib()
    iso.open(str(path))
    result = []
    for request in ('/PSP_GAME/USRDIR/data.dat', '/PSP_GAME/SYSDIR/EBOOT.BIN'):
        record = iso.get_record(iso_path=request)
        with path.open('rb') as stream:
            stream.seek(record.extent_location() * 2048)
            result.append(stream.read(record.data_length))
    iso.close()
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--iso', type=Path)
    parser.add_argument('--report', default='independent-resource-verification.json')
    args = parser.parse_args()
    original = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    if args.iso:
        candidate, eboot = read_iso_members(args.iso)
    else:
        candidate = (WORK / 'build/native/DATA.DAT').read_bytes()
        eboot = (WORK / 'build/native/EBOOT.BIN').read_bytes()
    build = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    assert len(candidate) == len(original) == 253370368 and sha(candidate) == build['data_sha256']
    assert sha(eboot) == build['eboot_sha256'] and len(eboot) == 782304
    before, after = (archive(original), archive(candidate))
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if a[2] != b[2]]
    assert changed == [2, 16, 355]
    directory_tail = len(before) * 8
    assert candidate[directory_tail:86016] == original[directory_tail:86016]
    old_common, common = (pak(before[16][2]), pak(after[16][2]))
    assert common[4:] == old_common[4:]
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    inverse = {bytes.fromhex(value['bytes']): char for char, value in mapping.items()}
    assert len(inverse) == len(mapping)

    def text(raw):
        output, p = ([], 0)
        while p < len(raw):
            length = 2 if raw[p] >= 129 else 1
            code = raw[p:p + length]
            assert len(code) == length
            output.append(chr(raw[p]) if code in (b'\n', b'\r') else inverse[code])
            p += length
        return ''.join(output)
    rows = json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8'))
    messages = [r for r in rows if r['kind'] == 'message']
    pool_blob = after[355][2]
    n, flags = struct.unpack_from('<II', pool_blob)
    assert (n, flags) == struct.unpack_from('<II', before[355][2]) and n == 10703
    ends = (0,) + struct.unpack_from(f'<{n}I', pool_blob, 8)
    pool = pool_blob[8 + n * 4:]
    assert all((a <= b <= len(pool) for a, b in zip(ends, ends[1:])))
    for i, row in enumerate(messages[:-1]):
        actual = text(pool[ends[i]:ends[i + 1]])
        assert actual == row['target_layout']
        assert actual.replace('\n', '') == row['target_frozen'].replace('\n', '')
        assert actual.count('『莉莉』') == row['source_flat'].count('『リリー』')
    assert not any(pool[ends[-1]:]) and messages[-1]['target_layout'] == ''
    shared = [r for r in rows if r['kind'] == 'shared_visible_candidate']
    table = after[2][2]
    assert struct.unpack_from('<4I', table) == (192, 2, 0, 2)
    for row in shared:
        i = row['index']
        pointer = 16 + i * 4
        start = pointer + struct.unpack_from('<I', table, pointer)[0]
        string_at = start + struct.unpack_from('<I', table, start)[0]
        number_at = start + 4 + struct.unpack_from('<I', table, start + 4)[0]
        actual = text(table[string_at:table.index(0, string_at)])
        assert actual == row['target_layout']
        assert struct.unpack_from('<I', table, number_at)[0] == row['attribute']
        controls = '@(?:#[a-fA-F0-9]{6}|\\d{2}|[A-Z]{2})|%[sd]'
        assert re.findall(controls, actual) == re.findall(controls, row['source'])
    glyphs = {char: row for char, row in mapping.items() if 'slot' in row}
    listing = common[1].rstrip(b'\x00').replace(b'\n', b'')
    assert len(listing) == len(glyphs) * 2
    image = decode_texture(common[2])
    last_key = None
    for char, record in sorted(glyphs.items(), key=lambda item: item[1]['slot']):
        index = record['slot']
        code = bytes.fromhex(record['bytes'])
        assert listing[index * 2:index * 2 + 2] == code
        key = (code[0] - 256 << 8) + (code[1] - 256 if code[1] >= 128 else code[1])
        assert last_key is None or last_key < key
        last_key = key
        x, y = (index % 28 * 18, index // 28 * 18)
        mask = image[y:y + 18, x:x + 18]
        assert mask.shape == (18, 18) and sha(mask.tobytes()) == record['mask_sha256']
        assert char.isspace() or mask.any()
    font_audit = json.loads((REPORT / 'font-build.json').read_text(encoding='utf-8'))
    assert sha(common[3]) == font_audit['half_tx_sha256']
    for i in (2, 3):
        aw, ah = struct.unpack_from('<HH', old_common[i], 22)
        bw, bh = struct.unpack_from('<HH', common[i], 22)
        assert old_common[i][48 + aw * ah // 2:] == common[i][48 + bw * bh // 2:]
    elf = (WORK / 'build/native/EBOOT.readback.elf').read_bytes()
    if args.iso:
        import subprocess
        target = WORK / 'build/final-readback'
        target.mkdir(exist_ok=True)
        (target / 'EBOOT.BIN').write_bytes(eboot)
        subprocess.run([_ptp_config.value('input_f20e0f8d50'), '-o', str(target / 'EBOOT.elf'), str(target / 'EBOOT.BIN')], check=True, timeout=60, capture_output=True)
        elf = (target / 'EBOOT.elf').read_bytes()
    assert sha(elf) == build['eboot_elf_sha256']
    original_elf = (WORK / 'original/EBOOT.elf').read_bytes()
    config = json.loads((REPORT / 'native-config.json').read_text(encoding='utf-8'))
    allowed = set(range(104, 108))
    for high, low in config['index_pairs']:
        allowed.update(range(192 + high, 192 + high + 4))
        allowed.update(range(192 + low, 192 + low + 4))
    assert len(elf) == len(original_elf)
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(original_elf, elf))))
    reloc = config['relocation_header']
    assert elf[reloc[1]:reloc[1] + reloc[4]] == original_elf[reloc[1]:reloc[1] + reloc[4]]
    new_memsz = struct.unpack_from('<I', elf, 104)[0]
    assert struct.unpack_from('<I', eboot, 88)[0] == new_memsz
    assert struct.unpack_from('<I', eboot, 56)[0] == new_memsz - 612
    relocations = []
    for module_base in (142622720, 143654912):
        for high, low in config['index_pairs']:
            hi = struct.unpack_from('<H', elf, 192 + high)[0]
            lo = struct.unpack_from('<h', elf, 192 + low)[0]
            actual = (hi << 16) + lo + module_base + config['segment1_base']
            expected = module_base + config['segment1_base'] + build['index_buffer']['offset_in_segment1']
            assert actual == expected and actual + 8192 <= module_base + config['segment1_base'] + new_memsz
            relocations.append({'module_base': hex(module_base), 'pointer': hex(actual)})
    report = {'iso': str(args.iso) if args.iso else None, 'data_sha256': sha(candidate), 'eboot_sha256': sha(eboot), 'archive_entries': len(after), 'changed_entries': changed, 'unchanged_entries': len(after) - len(changed), 'nonfont_common_members_identical': 21, 'original_directory_cd_padding_preserved': True, 'message_slots': len(messages), 'shared_rows': len(shared), 'glyphs_independently_read': len(glyphs), 'flat_text_identical': True, 'controls_and_dynamic_tokens_preserved': True, 'font_palette_tails_preserved': True, 'elf_changes_whitelisted': True, 'elf_relocations_identical': True, 'psp_initialized_data_and_bss_sizes_consistent': True, 'relocated_pointers_checked': relocations, 'runtime_tested': False}
    save(args.report, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    progress(f'独立资源核验通过：{len(after)}成员仅2/16/355变化；{len(messages)}消息槽、192公共表项、{len(glyphs)}字形回读及控制码一致；PSP头按风之章612字节已初始化数据分别核对BSS/段大小，原生重定位未改。')
if __name__ == '__main__':
    main()
