raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
cands = ['ar920_0000.bin', 'ar350_0000.bin', 'ar000_0000.bin']
root = _ptp_config.value('input_20e4e65ba8')
for c in cands:
    p = os.path.join(root, c)
    if not os.path.exists(p):
        print(c, 'MISSING')
        continue
    d = open(p, 'rb').read(64)
    print('===', c, 'size', os.path.getsize(p))
    print('head hex:', d[:32].hex())
    print('head ascii:', ''.join((chr(b) if 32 <= b < 127 else '.' for b in d[:32])))
