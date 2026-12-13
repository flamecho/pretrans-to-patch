"""CORRECTED v2: text may follow 7c <u16 msgid> directly, or with a '76 p1 p2' header."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_1897ac262b'))
from cdarx import CDAR
OUT = _ptp_config.value('input_339975e449')
c = CDAR(_ptp_config.value('input_5eecb08c3d'))
blob = c.data(2087)
n = len(blob)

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
        if x == 7:
            nxt = blob[j + 1] if j + 1 < n else 0
            if nxt == 10:
                j += 2
                continue
            break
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
        total = bytearray()
        while j < n:
            seg, j2 = read_run(j)
            total += seg
            if j2 + 1 < n and blob[j2] == 7 and (blob[j2 + 1] == 10):
                j = j2
                j = j2
                break
            break
        messages.append((msgid, bytes(total)))
        i = j if j > i + 3 else i + 3
        continue
    i += 1
print('messages:', len(messages))
print('empty:', sum((1 for m, b in messages if not b)))
print('text bytes:', sum((len(b) for m, b in messages)))
pickle.dump(messages, open(OUT, 'wb'), -1)
print('written', OUT)
for mid, b in messages:
    if mid in (14302, 14303, 14304, 14305):
        print(mid, b.hex()[:80])
