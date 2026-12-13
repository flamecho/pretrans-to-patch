raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
for name in ('ROOT.BIN', 'CHAP07.BIN', 'CHAP01.BIN', 'CHAP02.BIN'):
    b = open(_ptp_config.value('input_8ed6285939') + name, 'rb').read() if name != 'ROOT.BIN' else open(_ptp_config.value('input_e13081e276'), 'rb').read()
    version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
    print(f'=== {name}: {len(b)}B tex {texCount} p8 {p8c}')
    for t in range(min(texCount, 12)):
        row = b[32 + 32 * t:32 + 32 * t + 32]
        eo, eds = struct.unpack_from('<ii', row, 0)
        u16 = struct.unpack_from('<4H', row, 24)
        h, w = (u16[0], u16[1])
        fmt = struct.unpack_from('<H', row, 22)[0]
        print(f'  tex{t}: fmt={fmt:#06x} {w}x{h} size={eds}')
