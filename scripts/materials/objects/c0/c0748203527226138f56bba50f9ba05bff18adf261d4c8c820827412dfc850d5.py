"""Guarded executable text slots plus native SJIS/JIS-to-Unicode table aliases."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import hashlib
import json
import re
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_RA, UC_MIPS_REG_SP, UC_MIPS_REG_V0, UC_MIPS_REG_PC
from build_font import encode, ccc_index, CONVERSION_TABLE_OFFSET
from intake import REPORT, record

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    original = (WORK / 'source/EBOOT.ELF').read_bytes()
    image = bytearray(original)
    mapping = json.loads((WORK / 'glyph_map.json').read_text('utf-8'))
    rows = json.loads((WORK / 'native_translation_ledger.json').read_text('utf-8'))
    changes = []
    for row in rows:
        offset = row['file_offset']
        raw = row['text'].encode('cp932')
        assert original[offset:offset + len(raw) + 1] == raw + b'\x00', row
        capacity = row.get('slot_capacity', (len(raw) + 1 + 3) // 4 * 4 - 1)
        assert original[offset + len(raw) + 1:offset + capacity + 1] == bytes(capacity - len(raw)), row
        target = encode(row['target'], mapping)
        assert len(target) <= capacity, (row['candidate_id'], row['text'], row['target'], len(target), capacity)
        assert re.findall(b'%\\d*[a-zA-Z]', raw) == re.findall(b'%\\d*[a-zA-Z]', target)
        assert raw.count(b'/N') == target.count(b'/N'), row
        assert raw.count(b'\n') == target.count(b'\n'), row
        image[offset:offset + capacity + 1] = target + bytes(capacity + 1 - len(target))
        changes.append({'file_offset': offset, 'length': capacity + 1, 'kind': 'native_text', 'source': row['text'], 'target': row['target'], 'target_hex': target.hex(), 'source_sha256': sha(original[offset:offset + capacity + 1])})
    edits = json.loads((WORK / 'ccc_table_edits.json').read_text('utf-8'))
    assert struct.unpack_from('<128H', original, CONVERSION_TABLE_OFFSET) == tuple(range(127)) + (0,)
    for edit in edits:
        offset = edit['file_offset']
        assert CONVERSION_TABLE_OFFSET <= offset < CONVERSION_TABLE_OFFSET + 131072
        assert struct.unpack_from('<H', original, offset)[0] == edit['original_u16']
        struct.pack_into('<H', image, offset, edit['target_u16'])
        changes.append({'file_offset': offset, 'length': 2, 'kind': 'ccc_unicode_alias', **edit})
    spans = sorted(((r['file_offset'], r['file_offset'] + r['length']) for r in changes))
    assert all((a[1] <= b[0] for a, b in zip(spans, spans[1:]))), 'Overlapping patch ownership'
    cursor = 0
    for start, end in spans:
        assert original[cursor:start] == image[cursor:start]
        cursor = end
    assert original[cursor:] == image[cursor:]
    uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    uc.mem_map(0, 67108864)
    phoff = struct.unpack_from('<I', image, 28)[0]
    ent, count = struct.unpack_from('<HH', image, 42)
    for i in range(count):
        kind, offset, address, _, size, _, _, _ = struct.unpack_from('<8I', image, phoff + i * ent)
        if kind == 1:
            uc.mem_write(address, bytes(image[offset:offset + size]))
    uc.mem_write(21892696, struct.pack('<I', 1419300))
    source_pointer, text_buffer, result_buffer = (50331648, 50331904, 50397184)
    stop = 67043328

    def call(address, args, limit=100000):
        for reg, value in zip((UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2), args):
            uc.reg_write(reg, value)
        uc.reg_write(UC_MIPS_REG_RA, stop)
        uc.reg_write(UC_MIPS_REG_SP, 66977792)
        uc.emu_start(address, stop, count=limit)
        assert uc.reg_read(UC_MIPS_REG_PC) == stop, (hex(address), hex(uc.reg_read(UC_MIPS_REG_PC)), 'CPU function did not return')
        return uc.reg_read(UC_MIPS_REG_V0)
    decoder_checked = 0
    for char, entry in mapping.items():
        raw = bytes.fromhex(entry['bytes'])
        uc.mem_write(text_buffer, raw + b'\x00')
        uc.mem_write(source_pointer, struct.pack('<I', text_buffer))
        actual = call(821384, [source_pointer])
        assert actual == ccc_index(int.from_bytes(raw, 'big')), (char, entry, hex(actual))
        decoder_checked += 1
    print('Native scalar decoder cases passed:', decoder_checked, flush=True)
    converted = []
    for row in rows:
        raw = encode(row['target'], mapping)
        uc.mem_write(text_buffer, raw + b'\x00')
        uc.mem_write(result_buffer, bytes(4096))
        call(822640, [result_buffer, 4096, text_buffer], 100000)
        actual = bytes(uc.mem_read(result_buffer, 4096)).split(b'\x00', 1)[0].decode('utf-8')
        assert actual == row['target'], (row['candidate_id'], row['target'], actual)
        converted.append(row['file_offset'])
    out = WORK / 'build/native_v1'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'EBOOT.edited.ELF').write_bytes(image)
    report = {'status': 'PASS_STATIC_ELF_ENCRYPTED_CONTAINER_PENDING', 'native_text_rows': len(rows), 'ccc_table_aliases': len(edits), 'scalar_native_decoder_cases': decoder_checked, 'native_utf8_roundtrips': len(converted), 'source_sha256': sha(original), 'edited_sha256': sha(image), 'length_unchanged': len(image) == len(original), 'untouched_bytes_identical': True, 'runtime_tested': False, 'cpu_test_scope': 'Isolated original native scalar/UTF8 conversion functions; table pointer explicitly seeded in unrelocated harness', 'changes': changes}
    (REPORT / '程序内文字与原生编码核验_v1.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    print({k: v for k, v in report.items() if k != 'changes'})
    record(f'程序内{len(rows)}处文字已受容量保护写入隔离ELF；原生CPU字符解码{decoder_checked}例、完整UTF-8转换{len(converted)}例通过。原生字码至Unicode表同步补{len(edits)}项，避免系统存档描述变成日文别名字形。加密封装与补丁尚待完成。')
if __name__ == '__main__':
    main()
