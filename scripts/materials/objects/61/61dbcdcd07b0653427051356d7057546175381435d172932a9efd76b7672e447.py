raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct

def show(path, name):
    b = open(path, 'rb').read()
    version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
    print(f'=== {name}: tex {texCount} dataOff {dataOffset:#x} dataSize {dataSize:#x} p4 {p4c} p8 {p8c}')
    for t in range(min(texCount, 4)):
        row = b[32 + 32 * t:32 + 32 * t + 32]
        eo, eds = struct.unpack_from('<ii', row, 0)
        b16 = struct.unpack_from('<8H', row, 16)
        b8 = row[16:]
        print(f' tex{t}: eo={eo:#x} eds={eds}')
        print('   bytes+16..31:', ' '.join((f'{x:02x}' for x in b8)))
        print('   u16+16..:', [hex(x) for x in b16])
for p, n in [(_ptp_config.value('input_737856c120'), 'EVENT'), (_ptp_config.value('input_63969764b8'), 'OMSG'), (_ptp_config.value('input_6588d0aaf1'), 'defont16'), (_ptp_config.value('input_64b1c702d3'), 'CHAP06')]:
    show(p, n)
