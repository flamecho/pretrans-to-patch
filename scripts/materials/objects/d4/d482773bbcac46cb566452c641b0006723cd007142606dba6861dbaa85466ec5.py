raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_ffde1ee47c'), 'rb').read()
g1 = d[446592:448448]
g2 = d[452224:472768]
print('gap1 1856B head:', g1[:64].hex())
print('gap2 20736B head:', g2[:64].hex())
import collections
print('gap2 byte hist top:', collections.Counter(g2).most_common(6))
print('gap1 unique', len(set(g1)), 'gap2 unique', len(set(g2)))
print('gap2 ascii:', ''.join((chr(x) if 32 <= x < 127 else '.' for x in g2[:64])))
import struct
vals = [struct.unpack_from('<H', g2, i)[0] for i in range(0, 1000, 2)]
print('gap2 first 50 u16:', vals[:50])
