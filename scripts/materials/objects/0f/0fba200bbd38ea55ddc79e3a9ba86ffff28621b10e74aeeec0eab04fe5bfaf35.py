raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_da591f3d90'))
from haruka_extract import decode_text
t = open(_ptp_config.value('input_da709dfa2a'), 'rb').read()
start = 50055
recs = []
off = start
while off + 16 <= len(t):
    b = t[off:off + 16].split(b'\x00')[0]
    recs.append(decode_text(b) if b and b[0] & 128 else None)
    off += 16
print('M[0][0:8] =', recs[0:8])
print('M[1][0:8] =', recs[24:32])
print('M[5][0:8] =', recs[120:128])
print('M[3][0:8] =', recs[72:80])
