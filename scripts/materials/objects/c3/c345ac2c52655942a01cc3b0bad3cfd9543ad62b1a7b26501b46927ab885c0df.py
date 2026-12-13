raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_2031302511'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_b4a7711889'))
xf = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if data[:8] == b'XF1G5200':
        xf.append((i, data))
print('XF1G entries:', len(xf))
i, b = xf[0]
open(_ptp_config.value('input_2c4caebcd3'), 'wb').write(b)
print(f'entry {i}: {len(b)}B')
s16 = b[8:].decode('utf-16-le', errors='ignore')
import collections
pua = collections.Counter((ch for ch in s16 if '\ue000' <= ch <= '\uf8ff'))
kana = sum((1 for ch in s16 if '\u3040' <= ch <= 'ヿ'))
kan = sum((1 for ch in s16 if '一' <= ch <= '鿿'))
print(f'utf16 chars {len(s16)} pua_types {len(pua)} kana {kana} kanji {kan}')
print('pua range:', hex(min((ord(k) for k in pua))) if pua else '-', hex(max((ord(k) for k in pua))) if pua else '-')
import re
for m in list(re.finditer('[\\u4e00-\\u9fff][\\u4e00-\\u9fff\\ue000-\\uf8ff\\u3000-\\u30ff]{5,}', s16))[:6]:
    print(f'@{m.start()}:', repr(m.group()[:60]))
import struct
print('head u32s:', [hex(x) for x in struct.unpack_from('<6I', b, 8)])
