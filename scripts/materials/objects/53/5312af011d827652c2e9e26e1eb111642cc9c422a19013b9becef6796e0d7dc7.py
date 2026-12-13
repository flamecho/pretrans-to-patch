raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
from pathlib import Path
import sys, zipfile, hashlib
sys.path.insert(0, _ptp_config.value('input_930e562319'))
sys.path.insert(0, _ptp_config.value('input_7f71fa8ab7'))
from cpk import CPK
p = Path(_ptp_config.value('input_29351179ac'))
with zipfile.ZipFile(p) as z:
    print('ZIP', p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
    for i in z.infolist():
        print('MEMBER', repr(i.filename), i.file_size, i.compress_size, hex(i.CRC))
        if i.filename.lower().endswith('.cpk'):
            data = z.read(i)
            q = Path(_ptp_config.value('input_fbb91c14bf')) / Path(i.filename).name
            q.write_bytes(data)
            a = CPK(str(q))
            print('CPK', i.filename, len(a.entries))
            from collections import Counter
            roots = Counter((e['name'].replace('\\', '/').split('/')[0] for e in a.entries))
            print('ROOTS', roots)
            for e in a.entries:
                name = e['name'].replace('\\', '/')
                if any((k in name.lower() for k in ('strsystem', 'stroption', 'strgame', 'strnameentry', 'dbswitch', '10.dat', 'font/'))):
                    print('TARGET', repr(name), e['ExtractSize'], e['FileSize'])
            a.f.close()
            print('CPK_SHA256', hashlib.sha256(data).hexdigest())
