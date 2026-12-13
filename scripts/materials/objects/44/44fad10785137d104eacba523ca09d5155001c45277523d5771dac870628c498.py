"""宽松扫描：21 03 消息 + 任意 len/utf16 串，用于摸底。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
d = open(_ptp_config.value('input_d52f97f6a4'), 'rb').read()
N = len(d)

def valid(s):
    if not s:
        return False
    for c in s:
        o = ord(c)
        if o < 32 and c != '\n':
            return False
        if 57344 <= o <= 63743 or o == 65533:
            return False
    return True
msgs = []
i = 656
while True:
    j = d.find(b'!\x03', i)
    if j < 0 or j + 10 > N:
        break
    i = j + 1
    A, B, C, n = struct.unpack('<4H', d[j + 2:j + 10])
    if not 1 <= n <= 2000 or j + 10 + 2 * n + 2 > N:
        continue
    if d[j + 10 + 2 * n:j + 12 + 2 * n] != b'\x00\x00':
        continue
    try:
        s = d[j + 10:j + 10 + 2 * n].decode('utf-16le')
    except Exception:
        continue
    if not valid(s):
        continue
    msgs.append((j, A, B, C, n, s))
print('msg_candidates', len(msgs))
print('len<4', sum((1 for m in msgs if m[4] < 4)))
print('short samples', [m[5] for m in msgs if m[4] < 6][:12])
allstr = []
i = 656
while i < N - 4:
    n = struct.unpack('<H', d[i:i + 2])[0]
    if 1 <= n <= 2000 and i + 2 + 2 * n + 2 <= N:
        if d[i + 2 + 2 * n:i + 4 + 2 * n] == b'\x00\x00':
            try:
                s = d[i + 2:i + 2 + 2 * n].decode('utf-16le')
            except Exception:
                s = ''
            if s and valid(s) and any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in s)):
                allstr.append((i, n, s))
                i += 2 + 2 * n
                continue
    i += 2
print('allstr', len(allstr))
dollar = [(o, n, s) for o, n, s in allstr if '$d' in s]
print('dollar_d', len(dollar))
for o, n, s in dollar[:5]:
    print(hex(o), n, s[:50], '| prev12', d[o - 12:o].hex(' '))
gl = [(o, s) for o, n, s in allstr if s.startswith('【')]
print('glossary_like', len(gl), [s[:24] for _, s in gl[:5]])
