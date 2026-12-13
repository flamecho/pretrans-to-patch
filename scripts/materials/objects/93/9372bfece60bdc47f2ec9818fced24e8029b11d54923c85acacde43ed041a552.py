"""Read native UI, Lua and static tables, retaining exact locations for review."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import Counter
import hashlib
import json
import re
import struct
import sys
from intake import ROOT, REPORT, progress, save, SCRIPTS
from _lib import bezel_voltage as B
from _lib import lua52
from native_font_sample import NativeFont
JP = re.compile('[ぁ-ゖァ-ヺ一-鿿]')

def sarc_members(data):
    assert data[:4] == b'SARC' and data[6:8] == b'\xff\xfe'
    assert struct.unpack_from('<I', data, 8)[0] == len(data)
    offset = struct.unpack_from('<I', data, 12)[0]
    assert data[20:24] == b'SFAT'
    count = struct.unpack_from('<H', data, 26)[0]
    names = 32 + count * 16
    assert data[names:names + 4] == b'SFNT'
    for i in range(count):
        _, attr, start, end = struct.unpack_from('<4I', data, 32 + i * 16)
        no = names + 8 + (attr & 16777215) * 4
        name = data[no:data.index(b'\x00', no)].decode('utf-8')
        assert offset + end <= len(data)
        yield (name, offset + start, data[offset + start:offset + end])

def flyt_text(data):
    assert data[:4] == b'FLYT'
    assert struct.unpack_from('<I', data, 12)[0] == len(data)
    pos = struct.unpack_from('<H', data, 6)[0]
    while pos < len(data):
        tag, size = struct.unpack_from('<4sI', data, pos)
        assert size >= 8 and pos + size <= len(data)
        sec = data[pos:pos + size]
        if tag == b'txt1':
            maximum, length = struct.unpack_from('<HH', sec, 84)
            text_offset = struct.unpack_from('<I', sec, 100)[0]
            assert text_offset + length <= size
            text = sec[text_offset:text_offset + length].decode('utf-16le').rstrip('\x00')
            yield {'section_offset': pos, 'section_size': size, 'pane': sec[12:36].split(b'\x00')[0].decode(), 'original': text, 'text_offset': text_offset, 'text_bytes': length, 'buffer_bytes': maximum, 'pane_width_height': list(struct.unpack_from('<2f', sec, 76)), 'font_width_height': list(struct.unpack_from('<2f', sec, 112)), 'character_line_spacing': list(struct.unpack_from('<2f', sec, 120)), 'font_index': struct.unpack_from('<H', sec, 90)[0], 'flags_5c': sec[92:96].hex()}
        pos += size
    assert pos == len(data)

def lua_data(raw):
    assert raw[:4] == b'BZLA'
    offset = raw.find(b'\x1bLua')
    assert offset in (8, 12, 16, 20, 24, 32), offset
    return (lua52.parse(raw[offset:]), offset)

def main():
    approval = json.loads((REPORT / '字体浅色描边预览_v3.json').read_text('utf-8'))
    assert hashlib.sha256(Path(approval['native_sample_file']).read_bytes()).hexdigest() == approval['native_sample_sha256']
    approval.update({'revised_preview_approved': True, 'approval_message': '可以', 'approval_scope': 'v3 第三行，B / SemiBold，48px、4倍采样、半径1.25px、强度127的浅色描边'})
    save(REPORT / '字体浅色描边预览_v3.json', approval)
    state = json.loads((REPORT / '当前阶段.json').read_text('utf-8'))
    state.update({'updated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'phase': 'inventory_supplement_and_native_width', 'font_preview_approved': True, 'approved_font_preview_version': 3})
    save(REPORT / '当前阶段.json', state)
    progress(_ptp_config.value('text_data_bee71c3442'))
    ui = []
    for source in sorted((ROOT / 'original_ui_romfs').rglob('*.bea')):
        data = source.read_bytes()
        for member in B.members(data):
            if not member[0].endswith('.lyt'):
                continue
            raw = B.unpack(data, member)
            for name, offset, file in sarc_members(raw):
                if name.endswith('.bflyt'):
                    for row in flyt_text(file):
                        ui.append({'archive': str(source.relative_to(ROOT / 'original_ui_romfs')), 'member': member[0], 'bflyt': name, **row})
    save(ROOT / 'ui_text_inventory.json', ui)
    lua_rows = []
    for variant, source in [('original', ROOT / 'original_romfs/Archive/lua.nxonnx32.bea'), ('baseline', ROOT / 'baseline_patch/atmosphere/contents/01005EB00EA10000/romfs/Archive/lua.nxonnx32.bea')]:
        data = source.read_bytes()
        for member in B.members(data):
            raw = B.unpack(data, member)
            p, prefix = lua_data(raw)
            for path, proto in lua52.walk(p):
                for ci, value in enumerate(proto['consts']):
                    if isinstance(value, str):
                        lua_rows.append({'variant': variant, 'member': member[0], 'proto': path, 'index': ci, 'value': value, 'display_candidate': bool(JP.search(value))})
    save(ROOT / 'lua_constant_inventory.json', lua_rows)
    statics = []
    for source in sorted((ROOT / 'original_romfs/Archive').glob('static~*.bea')):
        raw = source.read_bytes()
        member, = B.members(raw)
        strings = B.bin_strings(B.unpack(raw, member))
        statics.append({'file': source.name, 'strings': strings})
    save(ROOT / 'all_static_strings.json', statics)
    font_records = []
    for label, path in [('original', ROOT / 'original_font_members/main.bffnt'), ('baseline', ROOT / 'baseline_font_members/main.bffnt')]:
        font = NativeFont(path.read_bytes())
        font_records.append({'label': label, 'bytes': len(font.data), 'finf': asdict(font.font.finf), 'cell': [font.tglp.cell_width, font.tglp.cell_height], 'baseline': font.tglp.baseline, 'sheets': font.tglp.sheet_count, 'mapping': len(font.font.char_map)})
    summary = {'ui_text_fields': len(ui), 'unique_ui_text': len({r['original'] for r in ui}), 'lua_strings': len(lua_rows), 'lua_candidate_unique': sorted({r['value'] for r in lua_rows if r['display_candidate']}), 'fonts': font_records, 'runtime_tested': False}
    save(REPORT / '补充显示面盘点.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print('UI_UNIQUE', json.dumps(sorted({r['original'] for r in ui}), ensure_ascii=False))
if __name__ == '__main__':
    main()
