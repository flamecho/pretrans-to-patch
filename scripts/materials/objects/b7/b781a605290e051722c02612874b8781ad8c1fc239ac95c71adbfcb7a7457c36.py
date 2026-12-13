raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, os, re
P = pickle.load(open('parsed.pkl', 'rb'))
MSG = pickle.load(open('messages.pkl', 'rb'))
v = P['vStrIndex']
t = P['pStrTable']

def get_string(i):
    off, ln = v[i]
    return t[off:off + ln].decode('utf-16-le', 'replace')
NAME_DEFAULT = 'マリア'
SKIP_AFTER = {1: 4, 2: 1, 3: 2, 4: 1, 5: 2, 6: 2}

def decode(s):
    out = []
    i = 0
    n = len(s)
    while i < n:
        c = ord(s[i])
        if c == 7:
            sub = ord(s[i + 1]) if i + 1 < n else -1
            if sub == 8:
                i += 2
                j = s.find('\x00', i)
                i = n if j < 0 else j + 1
            elif sub == 1:
                i += 2
                j = s.find('\x00', i)
                i = n if j < 0 else j + 1
            elif sub == 7:
                i += 2
                j = s.find('\x00', i)
                i = n if j < 0 else j + 1
            elif sub == 12:
                out.append(NAME_DEFAULT)
                i += 2
                j = s.find('\x00', i)
                i = n if j < 0 else j + 1
            else:
                i += 2
            continue
        if c == 0:
            i += 1
            continue
        if c == 10:
            i += 1
            continue
        if 1 <= c <= 6:
            i += 1 + SKIP_AFTER.get(c, 0)
            continue
        out.append(s[i])
        i += 1
    return ''.join(out).strip()
lines = []
stats = {'total': 0, 'empty': 0}
for m in MSG:
    if m[0] != 'msg':
        continue
    stats['total'] += 1
    txt = decode(get_string(m[1]))
    if not txt:
        stats['empty'] += 1
        continue
    lines.append(txt)
print('messages:', stats['total'], 'empty-after-decode:', stats['empty'], 'emitted lines:', len(lines))
print('total chars:', sum((len(x) for x in lines)))
bad = [x for x in lines if any((ord(ch) < 32 and ch not in '\n' for ch in x))]
print('lines with control chars:', len(bad))
if bad:
    for b in bad[:5]:
        print('   ', repr(b))
OUT = _ptp_config.value('input_d6bbb60060')
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')
print('wrote', OUT)
for x in lines[:12]:
    print('  >', x)
print('  ...')
for x in lines[-8:]:
    print('  >', x)
