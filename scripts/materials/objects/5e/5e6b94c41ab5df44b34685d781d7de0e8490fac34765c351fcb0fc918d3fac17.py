"""Extract v9.

Message framing (verified):
    7c <u16 msgid> [76 <p1> <p2>] [77 <u16>] <text> ... <term>
  * 77 <u16> is a *segment marker* — inside a message it must NOT end the run.
  * some messages carry no 76 header at all, so `7c <u16> 76` alone is not enough to
    recognise a message start.

False positives come from u16 tables whose bytes happen to contain 0x7c
("7f ff 7c 00 20", "4c 13 6b 13 7c 13").  They are rejected with a two-part rule:
  accept  <=>  blob[i+3] == 0x76   OR   last < msgid <= last + 64
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_3e940d35ec'))
from cdarx import CDAR
OUT = _ptp_config.value('input_22ac5b8583')
c = CDAR(_ptp_config.value('input_1e28ea532a'))
blob = c.data(2087)
n = len(blob)
GAP = 64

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
        if x in (1, 0, 124, 118):
            break
        out.append(x)
        j += 1
    return (bytes(out), j)
messages = []
stats = {'76': 0, 'mono': 0, 'reject': 0}
i = 0
last = -1
while i < n:
    x = blob[i]
    if is_lead(x):
        i += 2
        continue
    if x == 124 and i + 3 < n:
        msgid = blob[i + 1] | blob[i + 2] << 8
        has76 = blob[i + 3] == 118
        mono = last < msgid <= last + GAP
        if has76 or mono:
            stats['76' if has76 else 'mono'] += 1
            j = i + 3
            if blob[j] == 118:
                j += 3
            seg, j = read_run(j)
            messages.append((msgid, seg))
            last = msgid
            i = j if j > i else i + 1
            continue
        stats['reject'] += 1
        if stats['reject'] <= 20:
            import emit_v7 as _E
            seg = blob[max(0, i - 12):i + 30]
            print('REJECT @%d msgid=%d last=%d RAW: %s' % (i, msgid, last, ' '.join(('%02x' % z for z in seg))))
            print('       DEC: %s' % _E.decode(seg)[0][:56])
        i += 1
        continue
    if x in (118, 126, 121, 119):
        i += 3
        continue
    i += 1
print('accepted by 76-header:', stats['76'], ' by msgid-continuity:', stats['mono'], ' rejected:', stats['reject'])
print('messages:', len(messages))
print('empty:', sum((1 for m, b in messages if not b)))
print('text bytes:', sum((len(b) for m, b in messages)))
ids = [m for m, b in messages]
bad = [(i, ids[i], ids[i + 1]) for i in range(len(ids) - 1) if ids[i + 1] < ids[i]]
print('non-monotonic transitions:', len(bad), bad[:8])
pickle.dump(messages, open(OUT, 'wb'), -1)
print('written', OUT)
