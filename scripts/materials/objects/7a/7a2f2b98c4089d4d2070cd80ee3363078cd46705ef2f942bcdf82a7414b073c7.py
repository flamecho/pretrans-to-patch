"""Annotated bytecode dump with text decoding."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_e9acdac20f'))
from cdar2 import CDAR
from h3l_extract import decode_text
idx = int(sys.argv[1])
start = int(sys.argv[2], 0)
length = int(sys.argv[3], 0)
arc = CDAR('DATA.BIN')
blob = arc.data(idx)
i = start
end = min(len(blob), start + length)
buf = []

def emit(p, s):
    print('%08x %s' % (p, s))
while i < end:
    c = blob[i]
    if c == 32 and i + 2 <= len(blob):
        L = blob[i + 1]
        if 1 <= L <= 600 and i + 2 + L <= len(blob):
            seg = blob[i + 2:i + 2 + L]
            emit(i, '20 TXT(%d) "%s"  [%s]' % (L, decode_text(seg), seg.hex(' ')))
            i += 2 + L
            continue
    if c == 93 and i + 2 < len(blob):
        emit(i, '5d %02x %02x' % (blob[i + 1], blob[i + 2]))
        i += 1
        continue
    if c == 71 and i + 2 < len(blob):
        emit(i, '47 %02x %02x' % (blob[i + 1], blob[i + 2]))
        i += 1
        continue
    if c == 91 and i + 2 < len(blob):
        emit(i, '5b %02x %02x' % (blob[i + 1], blob[i + 2]))
        i += 1
        continue
    if c == 35 and i + 2 < len(blob):
        emit(i, '23 %02x %02x' % (blob[i + 1], blob[i + 2]))
        i += 1
        continue
    if c == 37 and i + 2 < len(blob):
        emit(i, '25 %02x %02x' % (blob[i + 1], blob[i + 2]))
        i += 1
        continue
    if c == 60:
        emit(i, '3c')
    elif c == 64:
        emit(i, '40')
    elif c == 68:
        emit(i, '44')
    elif c == 69:
        emit(i, '45')
    elif c == 70:
        emit(i, '46')
    elif c == 126:
        emit(i, '7e')
    else:
        emit(i, '%02x' % c)
    i += 1
