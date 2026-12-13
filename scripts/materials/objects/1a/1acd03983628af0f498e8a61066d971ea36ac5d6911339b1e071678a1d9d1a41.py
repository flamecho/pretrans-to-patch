"""邻接消息 / 单选项 / 名字清单 检查。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
d = open(_ptp_config.value('input_bec2f739b9'), 'rb').read()
N = len(d)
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
    ok = all((not (ord(c) < 32 and c != '\n') and (not 57344 <= ord(c) <= 63743) for c in s))
    if not ok or not s:
        continue
    msgs.append((j, A, B, C, n, s, j + 10 + 2 * n + 2))
print('msgs', len(msgs))
adj = 0
for k in range(len(msgs) - 1):
    if msgs[k][6] == msgs[k + 1][0] - 4:
        adj += 1
print('adjacent(msg right after msg)', adj)
print('after-msg bytes top', collections.Counter((d[m[6]:m[6] + 2].hex() for m in msgs)).most_common(6))
print('names top', collections.Counter((m[5][1:m[5].index('@')] for m in msgs if m[5].startswith('`') and '@' in m[5])).most_common(15))
print('name_len_max', max((m[5].index('@') for m in msgs if m[5].startswith('`')), default=0))
print('no-name-but-at', [m[5][:40] for m in msgs if '@' in m[5] and (not m[5].startswith('`'))][:3])
