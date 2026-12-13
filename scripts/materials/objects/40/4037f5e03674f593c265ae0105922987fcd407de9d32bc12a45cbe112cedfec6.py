raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
b = open(_ptp_config.value('input_443401674a'), 'rb').read()
version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
print('BTLMSG.DAT', len(b), 'ver', hex(version), 'tex', texCount, 'dataOff', hex(dataOffset), 'dataSize', hex(dataSize), 'p4', p4c, 'p8', p8c)
for t in range(min(texCount, 40)):
    row = b[32 + 32 * t:32 + 32 * t + 32]
    eo, eds = struct.unpack_from('<ii', row, 0)
    u16 = struct.unpack_from('<4H', row, 24)
    h, w = (u16[0], u16[1])
    fmt = struct.unpack_from('<H', row, 22)[0]
    print(f'tex{t}: fmt={fmt:#06x} {w}x{h} size={eds}')
