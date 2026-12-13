raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, glob, os
sys.path.insert(0, _ptp_config.value('input_ed98825bed'))
import ps2_vm
for p in sorted(glob.glob(_ptp_config.value('input_e873c5b90b'))):
    d = open(p, 'rb').read()
    if 'きていただけたのは嬉しい'.encode('cp932') in d:
        print('file:', os.path.basename(p))
        calls = ps2_vm.decode_calls(d)
        for i, (t, a) in enumerate(calls):
            if isinstance(a, str) and 'きていただけたのは' in a:
                for j in range(max(0, i - 14), min(len(calls), i + 10)):
                    mark = ' <<<' if j == i else ''
                    print(f'{j}: {calls[j]}{mark}')
                break
        break
