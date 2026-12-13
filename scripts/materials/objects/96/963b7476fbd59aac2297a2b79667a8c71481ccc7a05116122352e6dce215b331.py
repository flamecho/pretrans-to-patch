"""Trace the corrected extractor around a byte offset to find why text is lost."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_52c3b953b9'))
from cdarx import CDAR
c = CDAR(_ptp_config.value('input_5be45261e0'))
blob = c.data(2087)
n = len(blob)
LO, HI = (675200, 675420)

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252

def read_run(i, log):
    out = bytearray()
    j = i
    while j < n:
        x = blob[j]
        if is_lead(x):
            if j + 1 < n:
                out += blob[j:j + 2]
                j += 2
                continue
            break
        if x == 7:
            nxt = blob[j + 1] if j + 1 < n else 0
            if nxt == 10:
                j += 2
                continue
            log.append('  run end at %d (07 %02x)' % (j, nxt))
            break
        if x in (118, 124, 119, 0, 11):
            log.append('  run break at %d byte %02x' % (j, x))
            break
        out.append(x)
        j += 1
    return (bytes(out), j)
log = []
messages = []
cur = None
i = 0
while i < n:
    x = blob[i]
    if is_lead(x):
        i += 2
        continue
    if x == 124:
        msgid = blob[i + 1] | blob[i + 2] << 8 if i + 2 < n else 0
        if LO <= i <= HI:
            log.append('@%d: NEW MSG id=%d' % (i, msgid))
        cur = {'id': msgid, 'text': bytearray()}
        messages.append(cur)
        i += 3
        continue
    if x == 118:
        if LO <= i <= HI:
            log.append('@%d: RUN start (after 76 %02x %02x)' % (i, blob[i + 1], blob[i + 2]))
        seg, j = read_run(i + 3, log)
        if LO <= i <= HI:
            log.append('    seg=%s' % seg.hex())
        if cur is not None:
            cur['text'] += seg
        i = j
        continue
    i += 1
print('\n'.join(log))
print()
print('--- messages overlapping region ---')
for m in messages:
    if m['text'] and bytes.fromhex('63221b314b330f') in m['text']:
        print('msgid', m['id'], m['text'].hex())
