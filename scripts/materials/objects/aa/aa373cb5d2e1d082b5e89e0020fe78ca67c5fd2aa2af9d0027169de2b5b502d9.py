"""选项记录与其它文本 op 探测。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, re
d = open(_ptp_config.value('input_9e108a38b1'), 'rb').read()
N = len(d)

def valid(s):
    for c in s:
        o = ord(c)
        if o < 32 and c != '\n':
            return False
        if 57344 <= o <= 63743 or o == 65533:
            return False
    return True

def strs():
    out = []
    i = 656
    while i < N - 4:
        n = struct.unpack('<H', d[i:i + 2])[0]
        if 1 <= n <= 3000 and i + 2 + 2 * n + 2 <= N and (d[i + 2 + 2 * n:i + 4 + 2 * n] == b'\x00\x00'):
            try:
                s = d[i + 2:i + 2 + 2 * n].decode('utf-16le')
            except Exception:
                s = ''
            if s and valid(s) and any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' or 'Ａ' <= c <= 'ｚ' for c in s)):
                out.append((i, n, s))
                i += 2 + 2 * n
                continue
        i += 2
    return out
S = strs()
print('strings', len(S))
msg = set()
i = 656
while True:
    j = d.find(b'!\x03', i)
    if j < 0 or j + 10 > N:
        break
    i = j + 1
    A, B, C, n = struct.unpack('<4H', d[j + 2:j + 10])
    if not 1 <= n <= 2000 or j + 10 + 2 * n + 2 > N:
        continue
    if d[j + 10 + 2 * n:j + 12 + 2 * n] == b'\x00\x00':
        msg.add(j + 10)
notmsg = [(o, n, s) for o, n, s in S if o not in msg]
print('not_2103_strings', len(notmsg))
c = collections.Counter((d[o - 12:o][-4:].hex(' ') for o, n, s in notmsg))
print('prev4 top', c.most_common(10))
for o, n, s in notmsg[:8]:
    print(hex(o), n, repr(s[:50]), '| prev12', d[o - 12:o].hex(' '))
print('--- 76 17 ones ---')
q = [(o, n, s) for o, n, s in notmsg if b'v\x17' in d[o - 12:o]]
print(len(q), 'with $d:', sum((1 for x in q if '$d' in x[2])))
for o, n, s in q[:4]:
    print(hex(o), repr(s[:60]), '| prev12', d[o - 12:o].hex(' '))
