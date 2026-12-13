"""CORRECTED message extraction (SJIS-aware main loop).

Bug in the original: the main loop advanced 1 byte at a time, so a kanji trail byte
0x76 / 0x7C was mistaken for the text-run opcode and truncated messages.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_0146b52321'))
from cdarx import CDAR
OUT = _ptp_config.value('input_899d191739')
c = CDAR(_ptp_config.value('input_4d626ccb08'))
blob = c.data(2087)
n = len(blob)

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252

def read_run(i):
    """Text run starting at i (after 76 p1 p2). SJIS-aware."""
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
        if x in (118, 124, 119, 0, 11):
            break
        out.append(x)
        j += 1
    return (bytes(out), j)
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
        cur = {'id': msgid, 'text': bytearray()}
        messages.append(cur)
        i += 3
        continue
    if x == 118:
        seg, j = read_run(i + 3)
        if cur is not None:
            cur['text'] += seg
        i = j
        continue
    i += 1
print('messages:', len(messages))
print('empty:', sum((1 for m in messages if not m['text'])))
print('total text bytes:', sum((len(m['text']) for m in messages)))
pickle.dump([(m['id'], bytes(m['text'])) for m in messages], open(OUT, 'wb'), -1)
print('written', OUT)
