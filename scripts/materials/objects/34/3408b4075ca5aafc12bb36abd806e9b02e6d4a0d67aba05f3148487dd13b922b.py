raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import zipfile, sqlite3, hashlib, json, sys
import struct, zlib
work = Path(sys.argv[1])
patch = Path(_ptp_config.value('input_23750f0337'))
dbzip = Path(_ptp_config.value('input_c391b1bf63'))
source = Path(_ptp_config.value('input_f614b56365'))
info = {}

def read_local_member(z, zi):
    z.fp.seek(zi.header_offset)
    h = z.fp.read(30)
    sig, ver, flag, method, mt, md, crc, csize, usize, nlen, elen = struct.unpack('<IHHHHHIIIHH', h)
    assert sig == 67324752 and method == zi.compress_type
    z.fp.seek(zi.header_offset + 30 + nlen + elen)
    data = z.fp.read(zi.compress_size)
    if method == zipfile.ZIP_STORED:
        return data
    if method == zipfile.ZIP_DEFLATED:
        return zlib.decompress(data, -15)
    raise ValueError(f'Unsupported compression {method}')
for name, p in [('patch', patch), ('dbzip', dbzip), ('base_nsp', source)]:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(b)
    info[name] = {'path': str(p), 'size': p.stat().st_size, 'sha256': h.hexdigest()}
with zipfile.ZipFile(patch) as z:
    info['patch_members'] = [{'name': i.filename, 'size': i.file_size, 'crc': f'{i.CRC:08x}'} for i in z.infolist()]
with zipfile.ZipFile(dbzip) as z:
    info['db_zip_members'] = [{'name': i.filename, 'size': i.file_size} for i in z.infolist()]
    note = next((i for i in z.infolist() if i.filename.endswith('.txt') and i.file_size < 4096))
    info['db_license_note'] = read_local_member(z, note).decode('utf-8', errors='replace')
    c = sqlite3.connect(':memory:')
    c.deserialize(z.read('Sullyland Nursery Rhyme.sqlite'))
    info['sqlite_tables'] = [{'name': r[0], 'sql': r[1]} for r in c.execute("select name,sql from sqlite_master where type='table' order by name")]
    for t in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall():
        name = t[0]
        cols = c.execute(f'pragma table_info("{name}")').fetchall()
        count = c.execute(f'select count(*) from "{name}"').fetchone()[0]
        info.setdefault('tables', []).append({'name': name, 'columns': cols, 'count': count})
(work / 'intake.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(info, ensure_ascii=False, indent=2))
