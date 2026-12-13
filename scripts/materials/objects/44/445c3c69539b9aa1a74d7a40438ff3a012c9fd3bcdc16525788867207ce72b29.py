raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, os
p = _ptp_config.value('input_aedf8b5991')
t = open(p, encoding='utf-8-sig').read()
lines = t.split('\n')
print('--- lines with U+FFFD ---')
for i, l in enumerate(lines):
    if '�' in l:
        j = l.index('�')
        print(i, repr(l[max(0, j - 25):j + 25]), '| raw:', l[max(0, j - 5):j + 5].encode('utf-8').hex())
print('--- lines with U+333B (㌻) ---')
n = 0
for i, l in enumerate(lines):
    if '㌻' in l:
        n += 1
        if n <= 12:
            print(i, repr(l))
print('total ㌻ lines:', n)
print('--- other rare chars summary ---')
import collections
c = collections.Counter()
for l in lines:
    for ch in l:
        o = ord(ch)
        if o >= 128 and (not (12352 <= o <= 12543 or 19968 <= o <= 40959)):
            c[ch] += 1
for ch, k in c.most_common(40):
    print('  U+%04X %r  %d' % (ord(ch), ch, k))
