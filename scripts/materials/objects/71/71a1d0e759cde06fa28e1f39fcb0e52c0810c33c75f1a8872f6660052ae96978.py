raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
root = _ptp_config.value('input_5da0b42c2b')
k = 'あら、おはよう'.encode('cp932')
for f in sorted(os.listdir(root)):
    p = os.path.join(root, f)
    d = open(p, 'rb').read()
    i = d.find(k)
    if i >= 0:
        print('FOUND in', f, 'at', hex(i), 'size', len(d))
        lo = max(0, i - 80)
        hi = min(len(d), i + 120)
        print('hex:', d[lo:hi].hex())
        print('sjis:', d[lo:hi].decode('cp932', errors='replace'))
        break
