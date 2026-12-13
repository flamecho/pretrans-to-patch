"""Extract v8.  Two structural corrections:

  * 77 <u16> is a *segment marker inside* a message, not a boundary.  Breaking on it
    truncated every message that had one (e.g. the whole line
    「無駄な努力だとそんなことあるもんか！」 was lost).
  * a real message start is `7c <u16 msgid> 76 <p1> <p2>`.  Insisting on the 0x76
    prevents the scanner from mistaking 0x7c bytes inside u16 tables
    (e.g. "7f ff 7c 00 20" or "4c 13 6b 13 7c 13") for message headers.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_8aca78dd01'))
from cdarx import CDAR
OUT = _ptp_config.value('input_61d83b53c2')
c = CDAR(_ptp_config.value('input_d767461d73'))
blob = c.data(2087)
n = len(blob)
STRICT76 = True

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
        if x in (126, 121):
            if j + 2 < n:
                out += blob[j:j + 3]
                j += 3
            elif j + 1 < n:
                out += blob[j:j + 2]
                j += 2
            else:
                out.append(x)
                j += 1
            continue
        if x == 119:
            j += 3 if j + 2 < n else 2 if j + 1 < n else 1
            continue
        if x == 2 and (j + 1 >= n or blob[j + 1] == 0):
            break
        if x in (1, 0, 124):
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
        if i + 3 < n and (blob[i + 3] == 118 or not STRICT76):
            msgid = blob[i + 1] | blob[i + 2] << 8
            j = i + 3
            if blob[j] == 118:
                j += 3
            seg, j = read_run(j)
            messages.append((msgid, seg))
            i = j if j > i else i + 1
            continue
        i += 1
        continue
    if x in (118, 126, 121, 119):
        i += 3
        continue
    i += 1
print('STRICT76', STRICT76)
print('messages:', len(messages))
print('empty:', sum((1 for m, b in messages if not b)))
print('text bytes:', sum((len(b) for m, b in messages)))
pickle.dump(messages, open(OUT, 'wb'), -1)
print('written', OUT)
