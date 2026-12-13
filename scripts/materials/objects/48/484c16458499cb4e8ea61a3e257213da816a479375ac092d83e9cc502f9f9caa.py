"""分类：所有文本串按前置 op 归类，找出漏网。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, re
d = open(_ptp_config.value('input_bf5ec43e98'), 'rb').read()
N = len(d)

def valid(s):
    for c in s:
        o = ord(c)
        if o < 32 and c != '\n':
            return False
        if 57344 <= o <= 63743 or o == 65533:
            return False
    return True
out = []
i = 656
while i < N - 4:
    n = struct.unpack('<H', d[i:i + 2])[0]
    if 1 <= n <= 3000 and i + 2 + 2 * n + 2 <= N and (d[i + 2 + 2 * n:i + 4 + 2 * n] == b'\x00\x00'):
        try:
            s = d[i + 2:i + 2 + 2 * n].decode('utf-16le')
        except Exception:
            s = ''
        if s and valid(s) and any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' or 'Ａ' <= c <= 'ｚ' or (c == '…') for c in s)):
            out.append((i, n, s, d[i - 12:i].hex(' ')))
            i += 2 + 2 * n
            continue
    i += 2
print('strings', len(out))
kinds = collections.Counter()
odd = []
for o, n, s, prev in out:
    if '21 03' in prev:
        kinds['msg'] += 1
    elif '76 17' in prev:
        kinds['choice'] += 1
    else:
        kinds['other'] += 1
        odd.append((o, n, s, prev))
print(kinds)
for o, n, s, prev in odd[:15]:
    print(hex(o), n, repr(s[:50]), '| prev', prev)
