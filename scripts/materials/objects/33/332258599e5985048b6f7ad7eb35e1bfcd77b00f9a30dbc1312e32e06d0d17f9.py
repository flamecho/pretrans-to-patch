"""Read-only source intake; extract only analysis inputs into this workspace."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile
ROOT = Path(_ptp_config.value('input_9930a31d08'))
WORK = Path(__file__).resolve().parent
REPORT = ROOT / '解析报告/SRXFD_PSP_20261206/v0.1.1'
SOURCE = Path(_ptp_config.value('input_1755c80e8a'))
DONOR = Path(_ptp_config.value('input_66b23d1c1b'))
sys.path.insert(0, _ptp_config.value('input_be0281899f'))
from iso9660 import ISO

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 << 20), b''):
            h.update(block)
    return h.hexdigest()

def record(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp} PSP《スカーレッドライダーゼクス STARDUST LOVERS》：{text}\n'
    for path in (REPORT / '进度.md', REPORT.parent / '进度.md', Path(_ptp_config.value('input_5637fe20c4'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as out:
            out.write(line)

def main():
    REPORT.mkdir(parents=True, exist_ok=True)
    record('开始本作PSP原生汉化。找到同名ISO；原始游戏、提取结果只读。当前阶段为资源和全部可见文本盘点、译库匹配及原生十字字体预览，待用户确认字体后制作补丁。')
    iso = ISO(SOURCE)
    members = list(iso.walk())
    info = {'source': str(SOURCE), 'bytes': SOURCE.stat().st_size, 'sha256': digest(SOURCE), 'platform': 'PSP', 'runtime_tested': False, 'font_approval': 'pending', 'scope': 'all visible text; image text excluded', 'wrapping': 'punctuation first, assess pages longer than 15 characters; soft breaks only', 'members': [{'path': p, **e} for p, e in members]}
    for name in ('PSP_GAME/SYSDIR/EBOOT.BIN', 'PSP_GAME/PARAM.SFO', 'UMD_DATA.BIN'):
        entry = iso.find(name)
        if entry:
            path = WORK / 'source' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            data = iso.read_file(entry)
            path.write_bytes(data)
            print(name, len(data), data[:32].hex())
    image = iso.find('PSP_GAME/USRDIR/image.bin')
    assert image
    iso.f.seek(image['lba'] * 2048)
    head = iso.f.read(12)
    assert head[:4] == b'PACK'
    count = struct.unpack_from('<I', head, 4)[0]
    directory = iso.f.read(count * 144)
    index = []
    for i in range(count):
        row = directory[i * 144:(i + 1) * 144]
        h1, h2, offset, size = struct.unpack_from('<4I', row)
        name = row[16:].split(b'\x00', 1)[0].decode('cp932')
        assert offset + size <= image['size']
        selected = name.startswith('SCRIPT/') or 'FONT' in name.upper()
        rec = {'index': i, 'name': name, 'offset': offset, 'size': size, 'hash_fields': [h1, h2], 'extracted': selected}
        if selected:
            iso.f.seek(image['lba'] * 2048 + offset)
            data = iso.f.read(size)
            assert len(data) == size
            target = WORK / 'source/image' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            rec['sha256'] = hashlib.sha256(data).hexdigest()
            if not name.startswith('SCRIPT/'):
                print(name, size, data[:128].hex())
        index.append(rec)
    info['pack_entries'] = index
    with zipfile.ZipFile(DONOR) as archive:
        print('DONOR', [(x.filename, x.file_size, x.flag_bits) for x in archive.infolist()])
        info['donor'] = {'archive': str(DONOR), 'sha256': digest(DONOR), 'members': []}
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            target = WORK / 'database' / Path(entry.filename).name
            target.parent.mkdir(parents=True, exist_ok=True)
            data = archive.read(entry, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
            target.write_bytes(data)
            info['donor']['members'].append({'name': entry.filename, 'path': str(target), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    (REPORT / 'intake.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    print('ISO', info['bytes'], info['sha256'], 'PACK', count, 'extracted', sum((x['extracted'] for x in index)))
    print('MEMBERS', [(p, e['size']) for p, e in members])
if __name__ == '__main__':
    main()
