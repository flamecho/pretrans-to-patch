"""Independent bounded parsers for the final native PSP payload."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import sys
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_7d60bf50f5'))
sys.path.insert(0, str(WORK))
from preview_fonts import decode_tx
from native_probe import progress

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def archive(blob):
    first = struct.unpack_from('<I', blob)[0]
    assert first % 8 == 0 and first == 116736
    entries, previous = ([], first)
    for off in range(0, first, 8):
        start, size = struct.unpack_from('<II', blob, off)
        if (start, size) == (0, 0):
            entries.append((0, 0, b''))
            continue
        assert start % 2048 == 0 and start >= previous and (start + size <= len(blob))
        entries.append((start, size, blob[start:start + size]))
        previous = start + size
    return entries

def pak(blob):
    n = struct.unpack_from('<I', blob)[0]
    assert n == 25
    result, previous = ([], 4 + 8 * n)
    for i in range(n):
        start = 4 + 4 * i + struct.unpack_from('<I', blob, 4 + 4 * i)[0]
        size = struct.unpack_from('<I', blob, 4 + 4 * n + 4 * i)[0]
        assert start >= previous and start % 32 == 0 and (start + size <= len(blob))
        result.append(blob[start:start + size])
        previous = start + size
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--iso', type=Path)
    parser.add_argument('--report', default='independent-resource-verification.json')
    args = parser.parse_args()
    original = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    if args.iso:
        with args.iso.open('rb') as stream:
            stream.seek(53680 * 2048)
            candidate = stream.read(246030336)
            stream.seek(544 * 2048)
            eboot = stream.read(784784)
    else:
        candidate = (WORK / 'build/native/DATA.DAT').read_bytes()
        eboot = (WORK / 'build/native/EBOOT.BIN').read_bytes()
    before, after = (archive(original), archive(candidate))
    assert len(before) == len(after) == 14592
    assert [i for i, a in enumerate(before) if a[:2] == (0, 0)] == [i for i, a in enumerate(after) if a[:2] == (0, 0)]
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if sha(a[2]) != sha(b[2])]
    assert changed == [2, 17, 506], changed
    common_before, common = (pak(before[17][2]), pak(after[17][2]))
    assert all((a == b for a, b in zip(common_before[4:], common[4:])))
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    inverse = {bytes.fromhex(r['bytes']): c for c, r in mapping.items()}
    assert len(inverse) == len(mapping)

    def decode(raw):
        result, p = ([], 0)
        while p < len(raw):
            n = 2 if raw[p] >= 129 else 1
            code = raw[p:p + n]
            result.append(chr(raw[p]) if code in (b'\n', b'\r') else inverse[code])
            p += n
        return ''.join(result)
    rows = json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8'))
    messages = [r for r in rows if r['kind'] == 'message']
    pool = after[506][2]
    n = struct.unpack_from('<I', pool)[0]
    ends = (0,) + struct.unpack_from(f'<{n}I', pool, 8)
    text_data = pool[8 + 4 * n:]
    assert n + 1 == len(messages) and all((a <= b <= len(text_data) for a, b in zip(ends, ends[1:])))
    for i, row in enumerate(messages[:-1]):
        actual = decode(text_data[ends[i]:ends[i + 1]])
        assert actual == row['target_layout'], i
        assert actual.replace('\n', '') == row['target_frozen'].replace('\n', ''), i
    assert not any(text_data[ends[-1]:])
    shared = after[2][2]
    assert struct.unpack_from('<4I', shared) == (214, 2, 0, 2)
    ui = [r for r in rows if r['kind'] == 'nameplate']
    for row in ui:
        i = row['index']
        field = 16 + 4 * i
        start = field + struct.unpack_from('<I', shared, field)[0]
        string_at = start + struct.unpack_from('<I', shared, start)[0]
        int_at = start + 4 + struct.unpack_from('<I', shared, start + 4)[0]
        value = decode(shared[string_at:shared.index(0, string_at)])
        assert value == row['target_layout'], i
        assert struct.unpack_from('<I', shared, int_at)[0] == row['attribute']
        controls = '@(?:#[a-fA-F0-9]{6}|\\d{2}|[A-Z]{2})|%[sd]'
        assert re.findall(controls, row['source']) == re.findall(controls, value), i
    image = decode_tx(common[2])
    glyphs = [r for r in mapping.values() if 'slot' in r]
    glyph_list = common[1].rstrip(b'\x00').replace(b'\n', b'')
    assert len(glyph_list) == len(glyphs) * 2
    for c, record in mapping.items():
        if 'slot' not in record:
            continue
        i = record['slot']
        assert glyph_list[2 * i:2 * i + 2] == bytes.fromhex(record['bytes'])
        x, y = (i % 28 * 18, i // 28 * 18)
        mask = image[y:y + 18, x:x + 18]
        assert mask.shape == (18, 18) and sha(mask.tobytes()) == record['mask_sha256']
        assert c.isspace() or mask.any()
    for index in (2, 3):
        a, b = (common_before[index], common[index])
        aw, ah = struct.unpack_from('<HH', a, 22)
        bw, bh = struct.unpack_from('<HH', b, 22)
        assert a[48 + aw * ah // 2:] == b[48 + bw * bh // 2:]
    elf = (WORK / 'build/native/EBOOT.readback.elf').read_bytes()
    src_elf = (WORK / 'original/EBOOT.elf').read_bytes()
    allowed = set(range(52 + 32 + 20, 52 + 32 + 24))
    for site in (94664, 94672, 133784, 133804):
        allowed.update(range(192 + site, 192 + site + 4))
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(src_elf, elf))))
    assert len(src_elf) == len(elf)
    assert elf[642996:642996 + 141432] == src_elf[642996:642996 + 141432]
    assert struct.unpack_from('<I', elf, 104)[0] == 824256
    assert eboot[:4] == b'~PSP'
    assert struct.unpack_from('<I', eboot, 56)[0] == 824256
    assert struct.unpack_from('<I', eboot, 88)[0] == 824256
    assert len(eboot) == 784784
    relocated = []
    for base in (142622720, 143654912):
        for high, low in ((94664, 94672), (133784, 133804)):
            hi = struct.unpack_from('<I', elf, 192 + high)[0] & 65535
            lo = struct.unpack_from('<h', elf, 192 + low)[0]
            pointer = (hi << 16) + lo + base + 639488
            assert pointer == base + 1455552
            assert pointer + 8192 <= base + 639488 + 824256
            relocated.append({'module_base': hex(base), 'pointer': hex(pointer)})
    result = {'input_iso': str(args.iso) if args.iso else None, 'data_sha256': sha(candidate), 'eboot_sha256': sha(eboot), 'archive_entries': len(after), 'changed_entries': changed, 'unchanged_entries_hash_identical': len(after) - len(changed), 'common_nonfont_members_identical': 21, 'message_slots_readback': len(messages), 'shared_rows_readback': len(ui), 'glyph_cells_readback': len(glyphs), 'palette_tail_identical': True, 'soft_wrap_flat_text_identical': True, 'shared_controls_identical': True, 'elf_changed_bytes_whitelisted': True, 'relocations_identical': True, 'expanded_bss_header_consistent': True, 'address_pair_relocation_checks': relocated, 'runtime_tested': False}
    (REPORT / args.report).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(result)
    progress(_ptp_config.value('text_data_a953525c7f'))
if __name__ == '__main__':
    main()
