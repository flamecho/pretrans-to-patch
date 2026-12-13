raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, re, collections
sys.path.insert(0, _ptp_config.value('input_702217aebf'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_cffc20e77d'))
KANA = re.compile(b'[\\xa1-\\xdf]{6,}')
res = []
for i in range(c.count):
    o, d, s = c.entries[i]
    if s == 0:
        continue
    c.f.seek(o)
    blob = c.f.read(s)
    if len(blob) >= 2 and blob[0] == 120:
        try:
            data = zlib.decompress(blob)
        except Exception:
            continue
    else:
        data = blob
    if len(data) < 512:
        continue
    runs = KANA.findall(data)
    tot = sum((len(r) for r in runs))
    if len(runs) >= 20:
        res.append((tot, len(runs), i, len(data)))
res.sort(reverse=True)
print('candidates with >=20 kana runs:', len(res), flush=True)
for r in res[:25]:
    print('kanabytes=%-8d runs=%-6d entry=%-5d size=%d' % r, flush=True)
