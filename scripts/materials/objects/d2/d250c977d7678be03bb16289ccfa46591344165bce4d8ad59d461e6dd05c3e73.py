raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, glob
p1 = bytes.fromhex('82a082a282a482a682a8')
p2 = bytes.fromhex('83418342834483468348')
p3 = bytes.fromhex('889f')
root = _ptp_config.value('input_d4f53ae078')
hits = []
for f in sorted(glob.glob(root + '/*')):
    d = open(f, 'rb').read()
    if p1 in d or p2 in d:
        pos1 = d.find(p1)
        pos2 = d.find(p2)
        hits.append((f, len(d), pos1, pos2))
for f, sz, a, b in hits[:20]:
    print(os.path.basename(f), sz, 'あいう@', hex(a) if a >= 0 else '-', 'アイウ@', hex(b) if b >= 0 else '-')
print('total:', len(hits))
