"""Read-only source intake. Run with the installed Python containing pycdlib."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import sqlite3
import zipfile
import pycdlib
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_603158cc88'))
SOURCE = Path(_ptp_config.value('input_f15a32c527'))
DONOR = Path(_ptp_config.value('input_f0d983b36f'))

def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    result = {'iso': {'path': str(SOURCE), 'bytes': SOURCE.stat().st_size, 'sha256': sha256(SOURCE)}, 'donor': {'path': str(DONOR), 'sha256': sha256(DONOR)}, 'runtime_tested': False}
    output = WORK / 'original'
    output.mkdir(exist_ok=True)
    iso = pycdlib.PyCdlib()
    iso.open(str(SOURCE))
    members = []
    for root, dirs, files in iso.walk(iso_path='/'):
        for name in files:
            full = root.rstrip('/') + '/' + name
            record = iso.get_record(iso_path=full)
            members.append({'path': full, 'lba': record.extent_location(), 'bytes': record.data_length})
            clean = full.split(';')[0].upper()
            if clean in {'/PSP_GAME/USRDIR/DATA.DAT', '/PSP_GAME/SYSDIR/EBOOT.BIN', '/PSP_GAME/SYSDIR/BOOT.BIN', '/PSP_GAME/PARAM.SFO', '/UMD_DATA.BIN'}:
                destination = output / clean.lstrip('/')
                destination.parent.mkdir(parents=True, exist_ok=True)
                if not destination.exists():
                    iso.get_file_from_iso(str(destination), iso_path=full)
                members[-1]['extracted_sha256'] = sha256(destination)
    iso.close()
    result['iso_members'] = members
    donor_dir = WORK / 'donor'
    donor_dir.mkdir(exist_ok=True)
    with zipfile.ZipFile(DONOR) as archive:
        result['donor_members'] = [{'name': x.filename, 'bytes': x.file_size} for x in archive.infolist()]
        for info in archive.infolist():
            if info.is_dir():
                continue
            if '..' in Path(info.filename).parts:
                raise ValueError('Unsafe donor archive path')
            destination = donor_dir / Path(info.filename).name
            if not destination.exists():
                destination.write_bytes(archive.read(info, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None))
    schemas = []
    for item in donor_dir.iterdir():
        if item.read_bytes()[:16] != b'SQLite format 3\x00':
            continue
        conn = sqlite3.connect(item.as_uri() + '?mode=ro', uri=True)
        tables = conn.execute("SELECT name,sql FROM sqlite_master WHERE type='table'").fetchall()
        schemas.append({'path': str(item), 'tables': tables, 'sample': conn.execute('SELECT * FROM artificialtrans LIMIT 3').fetchall()})
        conn.close()
    result['schemas'] = schemas
    REPORT.mkdir(exist_ok=True)
    (REPORT / 'source-intake.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
