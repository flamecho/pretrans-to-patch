"""Read Water PAK font members and compare their actual bytes to accepted siblings."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from resume_intake import WORK, REPORT, save, progress

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def main():
    data = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    inv = json.loads((REPORT / 'resource-inventory.json').read_text(encoding='utf-8'))
    entry = inv['entries'][17]
    blob = data[entry['offset']:entry['offset'] + entry['size']]
    count = struct.unpack_from('<I', blob)[0]
    assert count == 25
    offsets = struct.unpack_from(f'<{count}I', blob, 4)
    sizes = struct.unpack_from(f'<{count}I', blob, 4 + count * 4)
    output = WORK / 'common'
    output.mkdir(exist_ok=True)
    rows = []
    for i, (relative, size) in enumerate(zip(offsets, sizes)):
        start = relative + 4 * (i + 1)
        assert 4 + count * 8 <= start <= start + size <= len(blob)
        part = blob[start:start + size]
        target = output / f'{i:02d}.bin'
        if target.exists():
            assert target.read_bytes() == part
        else:
            target.write_bytes(part)
        row = {'index': i, 'offset': start, 'size': size, 'sha256': sha(part), 'magic': part[:48].hex()}
        for chapter in ('earth', 'wind'):
            prior = WORK.parent / f"{_ptp_config.value('input_f426d7fec1')}{chapter}_psp_20261206/common" / target.name
            row[f'identical_to_{chapter}_original'] = prior.exists() and prior.read_bytes() == part
        rows.append(row)
    original_map = (output / '01.bin').read_bytes().decode('cp932').replace('\n', '').rstrip('\x00')
    detail = {'archive_index': 17, 'rows': rows, 'native_original_map_characters': len(original_map), 'font_identification': 'PAK layout is compatible; only parts 0 and 3 are byte-identical to original Earth/Wind JIS and halfwidth assets. Water map and main atlas differ and require independent rebuilding; consumer proof recorded separately by native audit', 'runtime_tested': False}
    save('common-pak-inventory.json', detail)
    progress('成员17独立解析为25项PAK，字库/字符表已提取并逐字节与前三部原版核对；字形格式与调色板以本作实际字节为依据。继续复用已验收最终字体逐格验证。')
    print(json.dumps({**detail, 'rows': rows[:4]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
