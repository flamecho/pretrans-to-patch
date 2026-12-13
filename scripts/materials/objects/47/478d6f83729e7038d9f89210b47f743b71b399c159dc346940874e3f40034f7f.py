raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_196abbef69'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_8d32cc7aa0'))
pats = {'u16_arigato_b0': 'ありがとう'.encode('utf-16-le'), 'u16_arigato_b1': b'x' + 'ありがとう'.encode('utf-16-le')[:-1][0:0], 'sjis_arigato': 'ありがとう'.encode('cp932'), 'u16_kYOU': 'きみ'.encode('utf-16-le')}
p_odd1 = 'ありがとう'.encode('utf-16-le')[1:9]
res = {}
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    for k, p in list(pats.items()):
        n = data.count(p)
        if n >= 1 and k not in res:
            res[k] = (i, len(data), n)
    p8 = 'ありがとう'.encode('utf-16-le')[:8]
    n = data.count(p8)
    if n >= 1 and 'u16_shift_any' not in res:
        offs = []
        st = 0
        while len(offs) < 3:
            j = data.find(p8, st)
            if j < 0:
                break
            offs.append(j % 2)
            st = j + 1
        res['u16_shift_any'] = (i, len(data), n, offs)
for k, v in res.items():
    print(k, v)
