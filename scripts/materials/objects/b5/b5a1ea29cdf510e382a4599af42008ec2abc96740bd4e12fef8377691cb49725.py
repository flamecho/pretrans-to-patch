raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
from pathlib import Path
import zipfile, sqlite3
p = next(Path(_ptp_config.value('input_a778fa6778')).glob('*BLACK WOLVES SAGA*.zip'))
print('DB ZIP', p, p.stat().st_size)
with zipfile.ZipFile(p) as z:
    for i in z.infolist():
        print('MEMBER', repr(i.filename), i.file_size)
    for i in z.infolist():
        if any((s in i.filename.lower() for s in ('readme', 'license', 'source', 'info', '说明', 'read'))) and i.file_size < 200000:
            print('DOC', repr(i.filename), z.read(i).decode('utf-8', 'replace')[:5000])
