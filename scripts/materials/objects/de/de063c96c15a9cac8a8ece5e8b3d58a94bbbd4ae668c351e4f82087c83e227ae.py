raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
P = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_cf0148b4bf')
D = bytes((b ^ 255 for b in open(P, 'rb').read()))
start = int(sys.argv[2], 0) if len(sys.argv) > 2 else 128
n = int(sys.argv[3]) if len(sys.argv) > 3 else 60
for i in range(n):
    p = start + i * 4
    a, op = struct.unpack_from('<HH', D, p)
    extra = D[p:p + 4].hex(' ')
    print('%06x  arg=%5d  op=%04x   %s' % (p, a, op, extra))
