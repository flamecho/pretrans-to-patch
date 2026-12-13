raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
src = open(_ptp_config.value('input_a165a58e3d'), encoding='utf-8', errors='replace').read()
lines = src.split('\n')
jp = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
out = []
for i, l in enumerate(lines, 1):
    lits = re.findall('"((?:[^"\\\\]|\\\\.)*)"', l)
    jl = [x for x in lits if jp.search(x)]
    if jl:
        out.append('%d: %s' % (i, ' | '.join(jl)))
open(_ptp_config.value('input_a34d586a07'), 'w', encoding='utf-8').write('\n'.join(out))
print('lines with jp literals:', len(out))
