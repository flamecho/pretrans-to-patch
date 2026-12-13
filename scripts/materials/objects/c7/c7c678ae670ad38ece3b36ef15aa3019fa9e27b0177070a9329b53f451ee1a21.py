"""Re-extract Haruka1 script as full MESSAGES.
A message = 7c <u16 msgid> ... 76 <p1> <p2> <text> (07 0a <text>)* 07 02 00.
Concatenate all 76-segments of one message into one line (segments joined with 0x0a
only when the second segment does NOT continue inline; here we join directly)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections
blob = open(_ptp_config.value('input_13787ccad5'), 'rb').read()
n = len(blob)

def read_run(i):
    """Read a full text run starting after a 76 opcode (i points after 76 p1 p2).
    The run continues through 07 0a segment separators until 07 02 00 / 07 01
    (message end) or another structural opcode.
    NOTE: 0x76/0x77/0x7c may also be the TRAIL byte of a 2-byte kanji, so we only
    treat them as structural when they are NOT consumed as a kanji trail byte."""
    out = bytearray()
    j = i
    while j < n:
        x = blob[j]
        if 129 <= x <= 159 or 224 <= x <= 239:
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
            else:
                break
        if x in (118, 124, 119, 255, 0, 11):
            break
        out.append(x)
        j += 1
    return (bytes(out), j)
messages = []
cur = None
i = 0
while i < n - 2:
    x = blob[i]
    if x == 124:
        msgid = blob[i + 1] | blob[i + 2] << 8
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
pickle.dump([(m['id'], bytes(m['text'])) for m in messages], open(_ptp_config.value('input_87b8d2b735'), 'wb'), -1)
mp = pickle.load(open(_ptp_config.value('input_834f07860e'), 'rb'))['mapping']

def dec(b):
    o = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    o.append(b[m:m + 2].decode('cp932'))
                except:
                    o.append('??')
                m += 2
                continue
        o.append(mp.get(x, '[%02x]' % x))
        m += 1
    return ''.join(o).replace('\n', '\\n')
print('--- first 25 messages (decoded with current map) ---')
for m in messages[:25]:
    print('[%d] %s' % (m['id'], dec(m['text'])))
