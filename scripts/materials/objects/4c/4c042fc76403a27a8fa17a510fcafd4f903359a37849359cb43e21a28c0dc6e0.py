raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import sys, json, hashlib, zipfile, sqlite3, collections
from pathlib import Path
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
SOURCE = Path(_ptp_config.value('input_db2d2de65f'))
DB = Path(_ptp_config.value('input_ee0a1dd592'))

def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        while (b := f.read(8388608)):
            h.update(b)
    return h.hexdigest()

def main():
    info = dict(source_files=[dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p)) for p in SOURCE.iterdir() if p.is_file()], platform='PSV', title_id='PCSG00745', runtime_tested=False, images_excluded=True, font_approval_required=True, output_directory=_ptp_config.value('input_21e878ca02'))
    target = W / 'database'
    target.mkdir(exist_ok=True)
    with zipfile.ZipFile(DB) as z:
        info['database_archive'] = dict(path=str(DB), sha256=sha(DB), members=[dict(name=e.filename, bytes=e.file_size) for e in z.infolist()])
        for e in z.infolist():
            if e.is_dir():
                continue
            assert '..' not in Path(e.filename).parts
            out = target / Path(e.filename).name
            assert not out.exists()
            out.write_bytes(z.read(e, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None))
    notices = []
    for p in target.iterdir():
        head = p.read_bytes()[:16]
        if head == b'SQLite format 3\x00':
            db = sqlite3.connect('file:' + p.as_posix() + '?mode=ro', uri=True)
            tables = db.execute("select name,sql from sqlite_master where type='table'").fetchall()
            info['database_schema'] = tables
            print('SCHEMA', json.dumps(tables, ensure_ascii=False))
            for name, _ in tables:
                if name != 'artificialtrans':
                    continue
                cols = [x[1] for x in db.execute('pragma table_info(artificialtrans)')]
                rows = db.execute('select * from artificialtrans').fetchall()
                info['database_rows'] = len(rows)
                for row in rows[:5]:
                    print('SAMPLE', json.dumps(dict(zip(cols, row)), ensure_ascii=False))
            db.close()
        elif p.suffix.lower() in ('.txt', '.md') or 'license' in p.name.lower():
            raw = p.read_bytes()
            for encoding in ('utf-8-sig', 'gb18030', 'utf-16'):
                try:
                    text = raw.decode(encoding)
                    break
                except UnicodeError:
                    pass
            notices.append(dict(file=p.name, text=text))
    info['database_notices'] = notices
    (W / 'intake.json').write_text(json.dumps(info, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('INTAKE', json.dumps(info, ensure_ascii=False))
if __name__ == '__main__':
    main()
