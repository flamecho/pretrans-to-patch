raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import zlib, struct, sys, collections
p = _ptp_config.value('input_803b74f33c')
d = open(p, 'rb').read()
print('magic', d[:3], 'ver', d[3], 'len', struct.unpack('<I', d[4:8])[0], 'file', len(d))
body = zlib.decompress(d[8:])
out = _ptp_config.value('input_fc3bc4cb54')
open(out, 'wb').write(body)
print('inflated', len(body), 'expect', struct.unpack('<I', d[4:8])[0] - 8)
