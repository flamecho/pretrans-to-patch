"""Extract v4: 07 xx ending rule refined.
  07 00 / 07 01 / 07 02  -> end of message run
  07 <other>             -> soft separator (skip 2, continue)
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_b8d62195bc'))
from cdarx import CDAR
from collections import Counter
OUT = _ptp_config.value('input_707f5ecd13')
c = CDAR(_ptp_config.value('input_f9a2ef2611'))
blob = c.data(2087)
n = len(blob)
END07 = {0, 1, 2}

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252

def read_run(i):
    out = bytearray()
    j = i
    while j < n:
        x = blob[j]
        if is_lead(x):
            if j + 1 < n:
                out += blob[j:j + 2]
                j += 2
            else:
                break
            continue
        if x == 126:
            if j + 1 < n:
                out += blob[j:j + 2]
                j += 2
            else:
                out.append(x)
                j += 1
            continue
        if x == 7:
            nxt = blob[j + 1] if j + 1 < n else 0
            if nxt in END07:
                break
            j += 2
            continue
        if x in (118, 119, 124, 0, 11):
            break
        out.append(x)
        j += 1
    return (bytes(out), j)
messages = []
i = 0
while i < n:
    x = blob[i]
    if is_lead(x):
        i += 2
        continue
    if x == 124:
        msgid = blob[i + 1] | blob[i + 2] << 8 if i + 2 < n else 0
        j = i + 3
        if j < n and blob[j] == 118:
            j += 3
        seg, j = read_run(j)
        messages.append((msgid, seg))
        i = j
        continue
    i += 1
print('messages:', len(messages))
print('empty:', sum((1 for m, b in messages if not b)))
print('text bytes:', sum((len(b) for m, b in messages)))
pickle.dump(messages, open(OUT, 'wb'), -1)
print('written', OUT)
