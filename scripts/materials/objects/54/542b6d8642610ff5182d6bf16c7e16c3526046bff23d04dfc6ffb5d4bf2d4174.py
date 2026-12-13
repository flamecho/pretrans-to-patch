raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, sys
sys.path.insert(0, _ptp_config.value('input_4875f6534a'))
import pfs_artemis as P
BASE = _ptp_config.value('input_e9a4379cc8')
OUT = _ptp_config.value('input_26d27dfeb6')
os.makedirs(OUT, exist_ok=True)
WANT = ['.ast', '.csv', '.lua', '.tbl', '.asb', '.dat', '.ini', '.sli', '.psb', '.iet']
for fn in ['root.pfs', 'root.pfs.000']:
    p = os.path.join(BASE, fn)
    f, entries, key, isz, fc = P.parse(p)
    n_ok = 0
    for name, off, size in entries:
        e = os.path.splitext(name)[1].lower()
        if e not in WANT:
            continue
        f.seek(off)
        raw = f.read(size)
        if name.lower().endswith(('.mp4', '.ogv')):
            data = raw
        else:
            n = len(raw)
            ks = (key * (n // len(key) + 1))[:n]
            data = (int.from_bytes(raw, 'big') ^ int.from_bytes(ks, 'big')).to_bytes(n, 'big')
        dst = os.path.join(OUT, name.replace('\\', os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as o:
            o.write(data)
        n_ok += 1
    print(fn, 'extracted', n_ok)
