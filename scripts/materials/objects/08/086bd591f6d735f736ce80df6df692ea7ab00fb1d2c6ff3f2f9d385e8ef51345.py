"""确认没有漏掉其它文本 op：列出所有 '`' 开头或以句末标点结尾、但不在 msg 集里的串。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_d89f3575cd'), 'rb').read()
N = len(d)
msgs = {}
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
    msgs[j + 10] = s
print('msgs', len(msgs))
sus = []
i = 656
while i < N - 4:
    n = struct.unpack('<H', d[i:i + 2])[0]
    if 1 <= n <= 3000 and i + 2 + 2 * n + 2 <= N and (d[i + 2 + 2 * n:i + 4 + 2 * n] == b'\x00\x00'):
        try:
            s = d[i + 2:i + 2 + 2 * n].decode('utf-16le')
        except Exception:
            s = ''
        if s and (s.startswith('`') or s.endswith('。') or s.endswith('」')):
            if i + 2 not in msgs and '$d' not in s:
                sus.append((i, n, s))
        if s:
            i += 2 + 2 * n
            continue
    i += 2
print('suspect', len(sus))
for o, n, s in sus[:20]:
    print(hex(o), n, repr(s[:60]), '| prev', d[o - 10:o].hex(' '))
