"""Read-only intake of the supplied Grimm DC files and translation archive."""
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import importlib.util
import json
import struct
import sys
import zipfile
WORK = Path(__file__).resolve().parent
ROOT = Path(_ptp_config.value('input_a7fdc459ac'))
REPORT = ROOT / '解析报告/GrimmDC_PC_汉化_20261206'
GAME = Path(_ptp_config.value('input_a4fb722a17'))
DONOR = Path(_ptp_config.value('input_d4ec22073c'))

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_1582bbb799'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf8') as stream:
            stream.write(f'\n- {stamp}《絶対迷宮グリム DC PC》：{message}\n')

def main():
    REPORT.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in sorted(GAME.rglob('*')):
        if not path.is_file():
            continue
        with path.open('rb') as stream:
            head = stream.read(64)
        row = {'path': path.relative_to(GAME).as_posix(), 'bytes': path.stat().st_size, 'header': head.hex()}
        if path.stat().st_size < 16 * 1024 * 1024:
            row['sha256'] = digest(path)
        rows.append(row)
    ini = (GAME / 'malie.ini').read_text(encoding='cp932')
    (REPORT / 'original-malie.ini.txt').write_text(ini, encoding='utf8')
    with zipfile.ZipFile(DONOR) as archive:
        archive.setpassword(__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
        members = [{'name': x.filename, 'bytes': x.file_size, 'compressed_bytes': x.compress_size, 'encrypted': bool(x.flag_bits & 1), 'compression': x.compress_type} for x in archive.infolist()]
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            name = Path(entry.filename).name
            if name.lower().endswith(('.sqlite', '.db', '.sqlite3')):
                dest = WORK / 'donor' / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as stream:
                    dest.write_bytes(stream.read())
            elif entry.file_size < 200000 and name.lower().endswith(('.txt', '.md', '.json')):
                dest = WORK / 'donor-notices' / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as stream:
                    dest.write_bytes(stream.read())
    data = (GAME / 'grimmDC.exe').read_bytes()
    pe_offset = struct.unpack_from('<I', data, 60)[0]
    machine, sections, stamp, symptr, symbols, opt_size, flags = struct.unpack_from('<HHIIIHH', data, pe_offset + 4)
    opt = pe_offset + 24
    image_base = struct.unpack_from('<I', data, opt + 28)[0]
    entry_point = struct.unpack_from('<I', data, opt + 16)[0]
    pe_sections = []
    for i in range(sections):
        off = opt + opt_size + i * 40
        name = data[off:off + 8].split(b'\x00')[0].decode('ascii', errors='backslashreplace')
        virtual_size, virtual_address, size, raw = struct.unpack_from('<4I', data, off + 8)
        pe_sections.append({'name': name, 'virtual_size': virtual_size, 'rva': virtual_address, 'raw_size': size, 'raw_offset': raw})
    resource_rva, resource_size = struct.unpack_from('<II', data, opt + 96 + 16)
    result = {'game_directory': str(GAME), 'files': rows, 'donor_archive': str(DONOR), 'donor_sha256': digest(DONOR), 'donor_members': members, 'pe': {'machine': machine, 'image_base': image_base, 'entry_rva': entry_point, 'sections': pe_sections, 'resource_rva': resource_rva, 'resource_size': resource_size}, 'python_modules': {name: bool(importlib.util.find_spec(name)) for name in ('PIL', 'fontTools', 'capstone', 'pefile', 'unicorn', 'numpy', 'lz4')}, 'runtime_tested': False, 'patch_built': False, 'font_preview_approved': False}
    save(REPORT / 'intake.json', result)
    progress(_ptp_config.value('text_data_f68765f9ef'))
    print(json.dumps({k: v for k, v in result.items() if k != 'files'}, ensure_ascii=False, indent=2))
    print('FILES', len(rows))
if __name__ == '__main__':
    main()
