raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
d = open(_ptp_config.value('input_0fbcf6f079'), 'rb').read()
n = len(d) // 2
vals = struct.unpack_from('<%dH' % n, d, 0)
print('entries:', n)
rng = collections.Counter()
for v in vals:
    if v == 0:
        rng['zero'] += 1
    elif 32 <= v < 127:
        rng['ascii'] += 1
    elif 33088 <= v <= 40956:
        rng['sjis'] += 1
    elif 57344 <= v <= 63743:
        rng['pua'] += 1
    elif 161 <= v <= 223:
        rng['halfkana'] += 1
    elif 12288 <= v <= 12543:
        rng['uni_kana'] += 1
    elif 19968 <= v <= 40959:
        rng['uni_kanji'] += 1
    else:
        rng['other'] += 1
print(rng.most_common())
pua_pos = [(i, v) for i, v in enumerate(vals) if 57344 <= v <= 63743]
print('PUA count:', len(pua_pos))
print('first 30 PUA (idx,val):', [(i, hex(v)) for i, v in pua_pos[:30]])
print('PUA idx range:', pua_pos[0][0], '-', pua_pos[-1][0])
pv = sorted(set((v for _, v in pua_pos)))
print('distinct PUA:', len(pv), 'range:', hex(pv[0]), hex(pv[-1]))
i0 = 8684 // 2
print('around 4334:', [hex(v) for v in vals[i0 - 6:i0 + 26]])
