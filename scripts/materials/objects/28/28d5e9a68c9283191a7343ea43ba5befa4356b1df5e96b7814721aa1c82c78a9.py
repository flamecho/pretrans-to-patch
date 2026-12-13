"""Confirm embedded TX bounds, original lookup list and compiled UI literals."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import re
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from resume_intake import WORK, REPORT, save, progress

def sha(b):
    return hashlib.sha256(b).hexdigest()

def findall(blob, needle):
    return [m.start() for m in re.finditer(re.escape(needle), blob)]

def main():
    raw = next((WORK / 'members').glob('00001_*')).read_bytes()
    elf = (WORK / 'original/EBOOT.elf').read_bytes()
    code = elf[192:192 + 800496]
    wind = Path(_ptp_config.value('input_b33b8c3d5a'))
    welf = (wind / 'original/EBOOT.elf').read_bytes()[192:]
    main_original = (wind / 'common/02.bin').read_bytes()
    half_original = (wind / 'common/03.bin').read_bytes()
    records = []
    out = WORK / 'font-original'
    out.mkdir(exist_ok=True)
    for label, off, end, reference in (('main', 131072, 524544, main_original), ('half', 524544, 540160, half_original)):
        blob = raw[off:end]
        records.append({'label': label, 'offset': off, 'end': end, 'length': len(blob), 'sha256': sha(blob), 'wind_length': len(reference), 'wind_sha256': sha(reference), 'wind_exact': blob == reference, 'wind_bytes_found': findall(raw, reference), 'diff_first': next((i for i, (a, b) in enumerate(zip(blob, reference)) if a != b), None)})
        (out / f'{label}.tx').write_bytes(blob)
    tables = {}
    for label, start, end in (('half_keys', 580384, 580514), ('half_indices', 580515, 580645), ('half_widths', 580652, 580782), ('half_xs', 580782, 581042), ('keyboard', 581042, 581555)):
        needle = welf[start:end]
        hits = findall(code, needle)
        tables[label] = {'hits': hits, 'length': len(needle), 'sha256': sha(needle)}
    map_start = 509616
    map_end = code.index(0, map_start)
    mapping = code[map_start:map_end].decode('cp932')
    assert len(set(mapping)) == len(mapping)
    (out / 'glyph-list.txt').write_text(mapping, encoding='utf-8')
    (out / 'glyph-list.bin').write_bytes(code[map_start:map_end + 1])
    ui = []
    start, end = (534960, 539824)
    for m in re.finditer(b'[^\\0]+\\0', code[start:end]):
        b = m.group()[:-1]
        if not b:
            continue
        try:
            text = b.decode('cp932')
        except UnicodeDecodeError:
            continue
        if not all((c.isprintable() or c in '\r\n\t\u3000' for c in text)):
            continue
        address = start + m.start()
        nextoff = address + len(b) + 1
        while nextoff < end and code[nextoff] == 0:
            nextoff += 1
        ui.append({'address': address, 'file_offset': address + 192, 'bytes': len(b), 'owned_until': nextoff, 'source': text, 'pointer_xref_hits': findall(code, struct.pack('<I', address))})
    save('compiled-ui-strings.json', ui)
    save('font-source-survey.json', {'embedded_textures': records, 'native_tables': tables, 'map_address': map_start, 'map_end': map_end, 'map_glyphs': len(mapping), 'map_sha256': sha(code[map_start:map_end + 1])})
    print(json.dumps({'textures': records, 'tables': tables, 'glyph_count': len(mapping), 'map_end': map_end}, ensure_ascii=False, indent=2))
    print('UI', len(ui))
    for r in ui:
        print(hex(r['address']), repr(r['source']), 'capacity', r['owned_until'] - r['address'])
    progress(f'火之章已定位原始主/半角TX、{len(mapping)}字原版映射和{len(ui)}个编译界面字符串候选；原版与地/风参数逐字段比对，接下来制作同字形实际字库预览。')
if __name__ == '__main__':
    main()
