raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, glob, os
sys.path.insert(0, _ptp_config.value('input_267c2940c3'))
import ps2_vm
for p in sorted(glob.glob(_ptp_config.value('input_168941d00c'))):
    d = open(p, 'rb').read()
    if '千晶のイタズラ'.encode('cp932') in d:
        print('file:', os.path.basename(p))
        calls = ps2_vm.decode_calls(d)
        for i, (t, a) in enumerate(calls):
            if isinstance(a, str) and 'イタズラ' in a:
                for j in range(max(0, i - 10), min(len(calls), i + 12)):
                    mark = ' <<<' if j == i else ''
                    print(f'{j}: {calls[j]}{mark}')
                break
        break
