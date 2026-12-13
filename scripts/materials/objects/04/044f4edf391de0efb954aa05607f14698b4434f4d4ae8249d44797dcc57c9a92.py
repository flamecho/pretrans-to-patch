raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
import numpy as np
sys.path.insert(0, _ptp_config.value('input_a4b1613dc6'))
import cpk

def scan(buf, name, minrun=150):
    if len(buf) < 2 * minrun:
        return
    b = np.frombuffer(buf[:len(buf) // 2 * 2], dtype=np.uint8).reshape(-1, 2)
    for tag, le in (('LE', True), ('BE', False)):
        if le:
            v = b[:, 0].astype(np.int32) | b[:, 1].astype(np.int32) << 8
        else:
            v = b[:, 0].astype(np.int32) << 8 | b[:, 1].astype(np.int32)
        d = np.diff(v)
        ok = (d > 0) & (d <= 4)
        idx = np.flatnonzero(~ok)
        bounds = np.concatenate(([-1], idx, [len(ok)]))
        for k in range(len(bounds) - 1):
            a = bounds[k] + 1
            c = bounds[k + 1]
            L = c - a + 1
            if L >= minrun:
                print('SCAN %s %s run=%d at %d vals %d..%d' % (name, tag, L, a * 2, int(v[a]), int(v[min(c, len(v) - 1)])))
c = cpk.CPK(_ptp_config.value('input_e3e3339d9d'))
for e in c.entries:
    if e['name'] and e['name'].endswith('.bin'):
        try:
            raw = c.raw(e)
        except Exception:
            continue
        scan(raw, e['name'])
print('--- DATA.cpk ---', flush=True)
d = cpk.CPK(_ptp_config.value('input_145b97229a'))
for i, e in enumerate(d.entries):
    if e['name'] and e['name'].endswith('.bin'):
        try:
            raw = d.raw(e)
        except Exception:
            continue
        scan(raw, e['name'])
print('done')
