raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_93728f0e62'))
import ps2_vm
calls = ps2_vm.decode_calls(open(_ptp_config.value('input_fa73770046'), 'rb').read())
from collections import Counter
print('tag histogram:', Counter((t for t, _ in calls)).most_common(25))
for i, (t, a) in enumerate(calls):
    if a == 'あら、おはよう。' or (isinstance(a, str) and 'おはよう' in a and (t == 'text')):
        for j in range(max(0, i - 6), min(len(calls), i + 6)):
            print(f'{j}: {calls[j]}')
        print('---')
