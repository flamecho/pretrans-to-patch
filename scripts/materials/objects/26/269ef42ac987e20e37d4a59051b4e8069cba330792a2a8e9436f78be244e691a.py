raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, glob, os
sys.path.insert(0, _ptp_config.value('input_e953ac7086'))
import importlib, ps2_vm
importlib.reload(ps2_vm)
files = sorted(glob.glob(_ptp_config.value('input_8e395ab611')))
ok = 0
fails = []
empty = 0
for p in files:
    try:
        lines = ps2_vm.extract_lines(open(p, 'rb').read())
        ok += 1
        if not lines:
            empty += 1
            print('empty:', os.path.basename(p))
    except Exception as e:
        fails.append((os.path.basename(p), repr(e)[:70]))
print(f'ok={ok} fail={len(fails)} empty={empty}')
for f in fails[:5]:
    print(f)
