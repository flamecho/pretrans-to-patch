"""严格扫描 21 03 消息记录，统计字段与字符串形态。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, sys
d = open(_ptp_config.value('input_e36685e7f1'), 'rb').read()

def jp(s):
    n = sum((1 for c in s if 12288 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 or 65281 <= ord(c) <= 65439 or (c in '…─―「」『』、。！？ー・')))
    return n / len(s) if s else 0
units = []
i = 656
while True:
    j = d.find(b'!\x03', i)
    if j < 0 or j + 10 > len(d):
        break
    i = j + 1
    A, B, C, n = struct.unpack('<4H', d[j + 2:j + 10])
    if not (1 <= n <= 2000 and A < 30000 and (B < 5000) and (C < 16)):
        continue
    if j + 10 + 2 * n + 2 > len(d):
        continue
    try:
        s = d[j + 10:j + 10 + 2 * n].decode('utf-16le')
    except Exception:
        continue
    if jp(s) < 0.55:
        continue
    units.append((j, A, B, C, n, s))
print('units', len(units))
print('B monotonic count', sum((1 for a, b in zip(units, units[1:]) if b[2] == a[2] + 1)))
print('C dist', collections.Counter((u[3] for u in units)).most_common(6))
ctrl = collections.Counter()
for u in units:
    for c in u[5]:
        if ord(c) < 32:
            ctrl[hex(ord(c))] += 1
print('ctrl', ctrl.most_common(10))
print('with @', sum((1 for u in units if '@' in u[5])), 'start `', sum((1 for u in units if u[5].startswith('`'))))
print('--- name-like samples ---')
for u in units:
    if '@' in u[5] and (not u[5].startswith('`')):
        print(hex(u[0]), repr(u[5][:50]))
        break
for u in units:
    if u[5].startswith('`') and '@' not in u[5]:
        print(hex(u[0]), repr(u[5][:50]))
        break
print('--- tail ---')
for u in units[-4:]:
    print(hex(u[0]), u[1:4], repr(u[5][:40]))
