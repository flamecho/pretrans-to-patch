raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, glob, os
sys.path.insert(0, _ptp_config.value('input_3587b52fc5'))
import ps2_vm
files = sorted(glob.glob(_ptp_config.value('input_f333710b29')))
fails = []
for p in files:
    try:
        lines = ps2_vm.extract_lines(open(p, 'rb').read())
        if len(lines) == 0:
            fails.append((p, 'empty'))
    except Exception as e:
        fails.append((p, repr(e)[:80]))
print('fails:', len(fails))
from collections import Counter
print(Counter((e for _, e in fails)).most_common(5))
for p, e in fails[:3]:
    print('===', os.path.basename(p), e)
    d = open(p, 'rb').read()
    print('size', len(d), 'head:', d[:64].hex())
