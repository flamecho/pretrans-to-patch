raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_c8fa5ab777'))
b = open(_ptp_config.value('input_02c0062456'), 'rb').read()
lines = b.decode('latin1').splitlines()
print('total asset lines:', len(lines))
import collections
exts = collections.Counter()
nbd = []
for l in lines:
    if ',"' in l:
        h, n = l.split(',"', 1)
        n = n.rstrip('"')
        e = n.split('.')[-1].lower()
        exts[e] += 1
        if e == 'nbd':
            nbd.append((h, n))
print('extensions:', exts.most_common(15))
print('nbd files:', len(nbd))
for h, n in nbd[:40]:
    print(' ', h, n)
