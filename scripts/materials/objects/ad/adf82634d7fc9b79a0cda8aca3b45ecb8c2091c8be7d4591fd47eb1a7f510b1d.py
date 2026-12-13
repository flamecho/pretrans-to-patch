raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections
msgs = json.load(open(_ptp_config.value('input_4555fcc956')))
pos = collections.Counter()
runlen = collections.Counter()
first = 0
mid = 0
last = 0
for m in msgs:
    n = len(m)
    run = 0
    for i, c in enumerate(m):
        if c == '8124':
            if i == 0:
                first += 1
            if i == n - 1:
                last += 1
            run += 1
        else:
            if run:
                runlen[run] += 1
            run = 0
            if c != '0a' and i > 0 and (i < n - 1):
                mid += 1
    if run:
        runlen[run] += 1
print('8124 total pos: first', first, 'last', last, 'other-non8124 mid chars', mid)
print('8124 consecutive run lengths:', runlen.most_common(10))
shown = 0
for m in msgs:
    if '8124' in m and shown < 6:
        s = ''.join(('_' if c == '8124' else '⏎' if c == '0a' else '□' for c in m))
        print(' ', s[:60])
        shown += 1
