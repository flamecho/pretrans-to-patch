"""闭合校验：所有 '文本串' 位置是否都被 21 03 / 24 01+76 17 记录覆盖。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_673f0783b2'), 'rb').read()
N = len(d)

def jp(s):
    return sum((1 for c in s if 12288 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 or 65281 <= ord(c) <= 65370 or (c in '…─―、。！？ー・「」')))
cands = []
for p in range(656, N - 4):
    n = struct.unpack('<H', d[p:p + 2])[0]
    if not 1 <= n <= 600 or p + 2 + 2 * n + 2 > N:
        continue
    if d[p + 2 + 2 * n:p + 4 + 2 * n] != b'\x00\x00':
        continue
    try:
        s = d[p + 2:p + 2 + 2 * n].decode('utf-16le')
    except Exception:
        continue
    if any((ord(c) < 32 and c != '\n' for c in s)):
        continue
    if jp(s) < max(1, len(s) * 0.5):
        continue
    cands.append((p, p + 2, p + 2 + 2 * n, s))
cands.sort()
print('candidates', len(cands))
covered = 0
orphan = []
for p, ts, te, s in cands:
    if ts >= 10 and d[ts - 10:ts - 8] == b'!\x03':
        covered += 1
    elif ts >= 14 and d[ts - 14:ts - 12] == b'$\x01' and (d[ts - 10:ts - 8] == b'v\x17'):
        covered += 1
    else:
        orphan.append((p, ts, s))
print('covered', covered, 'orphan', len(orphan))
for p, ts, s in orphan[:10]:
    print(hex(ts), repr(s[:50]), '| prev', d[ts - 12:ts].hex(' '))
