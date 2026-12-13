"""Analyze em2 solution: dump table, flag suspicious assignments."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
from collections import Counter
a = pickle.load(open(_ptp_config.value('input_9392de156c'), 'rb'))
msgs = pickle.load(open(_ptp_config.value('input_98fd4ad159'), 'rb'))
mapH = pickle.load(open(_ptp_config.value('input_778589869f'), 'rb'))['mapping']
cnt = Counter()
for mid, b in msgs:
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            m += 2
            continue
        cnt[x] += 1
        m += 1
print('code  cnt   new   mapH')
for c in sorted(cnt):
    new = a.get(c)
    old = mapH.get(c)
    mark = '' if new == old else '   <<<'
    print('0x%02x %6d  %s   %s%s' % (c, cnt[c], new, old if old else '-', mark))
