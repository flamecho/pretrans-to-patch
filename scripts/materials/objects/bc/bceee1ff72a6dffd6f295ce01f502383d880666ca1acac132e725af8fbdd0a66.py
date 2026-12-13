"""For every 77 <u16> segment marker inside a message, report what precedes it:
   - immediately after `76 <p1> <p2>`  -> first segment empty, merging is safe
   - after real text                   -> merging would join two boxes into one line
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_81ea79012d'))
sys.path.insert(0, _ptp_config.value('input_2ba0e9e8f7'))
from cdarx import CDAR
import emit_v7 as E
c = CDAR(_ptp_config.value('input_0fd4771592'))
blob = c.data(2087)
n = len(blob)

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252

def walk(i):
    """yield (kind, value, start, end) inside a message starting at i (text start)"""
    j = i
    while j < n:
        x = blob[j]
        if is_lead(x):
            yield ('T', blob[j:j + 2], j, j + 2)
            j += 2
            continue
        if x in (126, 121):
            ln = 3 if j + 2 < n else 2
            yield ('V', blob[j:j + ln], j, j + ln)
            j += ln
            continue
        if x == 119:
            ln = 3 if j + 2 < n else 2
            yield ('SEG', blob[j:j + ln], j, j + ln)
            j += ln
            continue
        if x == 2:
            yield ('END', b'', j, j + 1)
            return
        if x in (1, 0, 124, 118):
            yield ('END', b'', j, j + 1)
            return
        yield ('C', bytes([x]), j, j + 1)
        j += 1
cases = {'after_76': 0, 'after_text': 0, 'other': 0}
examples = []
i = 0
last = -1
while i < n:
    x = blob[i]
    if is_lead(x):
        i += 2
        continue
    if x == 124 and i + 3 < n:
        msgid = blob[i + 1] | blob[i + 2] << 8
        if blob[i + 3] == 118 or last < msgid <= last + 64:
            j = i + 3
            head76 = False
            if blob[j] == 118:
                j += 3
                head76 = True
            seg_units = []
            for kind, val, a, b in walk(j):
                if kind == 'END':
                    j = a
                    break
                if kind == 'SEG':
                    if not seg_units:
                        cases['after_76' if head76 else 'other'] += 1
                    else:
                        cases['after_text'] += 1
                        if len(examples) < 8:
                            examples.append((msgid, a))
                    seg_units = []
                else:
                    seg_units.append(val)
                j = b
            last = msgid
            i = j if j > i else i + 1
            continue
        i += 1
        continue
    if x in (118, 126, 121, 119):
        i += 3
        continue
    i += 1
print('77 markers by position:', cases)
print()
for mid, off in examples:
    print('msgid=%-6d @%d  RAW: %s' % (mid, off, ' '.join(('%02x' % z for z in blob[off - 24:off + 24]))))
    print('            DEC: %s' % E.decode(blob[off - 24:off + 24])[0])
