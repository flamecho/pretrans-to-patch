"""名字 ↔ C 字段 相关性：验证 C 是否为角色 id（⇒ 独立名字窗）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
d = open(_ptp_config.value('input_dd09fbd727'), 'rb').read()
N = len(d)
rows = []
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
    rows.append((j, A, B, C, s))
byname = collections.defaultdict(collections.Counter)
for j, A, B, C, s in rows:
    if s.startswith('`') and '@' in s:
        nm = s[1:s.index('@')]
        byname[nm][C] += 1
print('distinct names', len(byname))
for nm, c in sorted(byname.items(), key=lambda x: -sum(x[1].values()))[:10]:
    print('%-10s total=%5d C=%s' % (nm, sum(c.values()), c.most_common(5)))
narr = [C for j, A, B, C, s in rows if not s.startswith('`')]
print('narration C dist', collections.Counter(narr).most_common(6))
