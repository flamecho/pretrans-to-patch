raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, re, sys
D = bytes((b ^ 255 for b in open(_ptp_config.value('input_6b0503c34f'), 'rb').read()))
for target in (100612, 100736, 100820):
    pat = struct.pack('<I', target)
    idx = [m.start() for m in re.finditer(re.escape(pat), D)]
    print(hex(target), [hex(i) for i in idx][:10])
print('--- u16 of 0x8904 ---')
pat = struct.pack('<H', 35076)
idx = [m.start() for m in re.finditer(re.escape(pat), D)]
print([hex(i) for i in idx][:20])
