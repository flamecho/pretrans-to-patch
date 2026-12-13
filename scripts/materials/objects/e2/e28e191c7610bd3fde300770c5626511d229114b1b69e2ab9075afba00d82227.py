"""SCRIPT.PAK 文本单元扫描（探针）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, collections
d = open(_ptp_config.value('input_8c27dab014'), 'rb').read()

def jp_ratio(s):
    if not s:
        return 0
    n = sum((1 for c in s if 12288 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 or 65281 <= ord(c) <= 65439 or (c in '…─―「」『』、。！？ー・')))
    return n / len(s)
units = []
i = 656
while i < len(d) - 4:
    n = struct.unpack('<H', d[i:i + 2])[0]
    if 2 <= n <= 500 and i + 2 + 2 * n + 2 <= len(d):
        raw = d[i + 2:i + 2 + 2 * n]
        try:
            s = raw.decode('utf-16le')
        except Exception:
            s = None
        if s and jp_ratio(s) >= 0.5:
            if d[i + 2 + 2 * n:i + 4 + 2 * n] == b'\x00\x00' or True:
                units.append((i, n, s, d[i - 6:i].hex(' ')))
                i += 2 + 2 * n
                continue
    i += 1
print('units', len(units))
print('total chars', sum((u[1] for u in units)))
body = '\n'.join((u[2] for u in units))
ctrl = collections.Counter((c for c in body if ord(c) < 32))
print('ctrl', ctrl)
print('has @', sum((1 for u in units if '@' in u[2])))
print('starts with `', sum((1 for u in units if u[2].startswith('`'))))
print('--- samples ---')
for u in units[:5] + units[100:103] + units[-5:]:
    print(hex(u[0]), u[1], repr(u[2][:60]), '| prev', u[3])
