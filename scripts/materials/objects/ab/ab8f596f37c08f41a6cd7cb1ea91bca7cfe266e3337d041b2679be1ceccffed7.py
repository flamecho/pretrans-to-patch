raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_1d732d1dba'), 'rb').read()
n = len(d) // 2
vv = struct.unpack_from('<%dH' % n, d, 0)
sjis_all = set()
for hi in range(129, 160):
    for lo in range(64, 253):
        if lo == 127:
            continue
        sjis_all.add(hi << 8 | lo)
present_sjis = set((v for v in vv if 33088 <= v <= 40956))
missing = sorted(sjis_all - present_sjis)
print('SJIS codes in list:', len(present_sjis))
print('missing SJIS codes:', len(missing))
import collections
byrow = collections.Counter()
for v in missing:
    byrow[v >> 8] += 1
print('missing by lead byte:', {hex(k): v for k, v in sorted(byrow.items())})
hira = [v for v in range(33439, 33522) if v not in present_sjis]
kata = [v for v in range(33600, 33687) if v not in present_sjis]
print('missing hiragana codes:', len(hira), [hex(v) for v in hira[:10]])
print('missing katakana codes:', len(kata))
pua_pos = [(i, v) for i, v in enumerate(vv) if 57344 <= v <= 63743]
print('PUA entries:', len(pua_pos), 'pos range:', pua_pos[0][0], pua_pos[-1][0])
print('charset[400:470]:', [hex(v) for v in vv[400:470]])
