raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_52c799959a'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_c348c97ed9'))
ftx = []
for i in range(c.count):
    raw = c.raw(i)
    if len(raw) < 16:
        continue
    data = zlib.decompress(raw) if raw[0] == 120 else raw
    if data[:4] == b'GT1G':
        ftx.append((i, data))
print('ftx/GT1G:', len(ftx))
i, b = ftx[0]
s = b[16:].decode('utf-16-le', errors='ignore')
import re
runs = re.findall('[\\u3000-\\u30ff\\u4e00-\\u9fff\\uff00-\\uffef]{4,}', s)
print('entry', i, 'readable runs:', len(runs))
for r in runs[:20]:
    print('  ', repr(r[:40]))
runs2 = re.findall('[\\ue000-\\ue2ff]{4,}', s)
print('pua runs:', len(runs2), [' '.join(('%04x' % ord(ch) for ch in r[:8])) for r in runs2[:5]])
