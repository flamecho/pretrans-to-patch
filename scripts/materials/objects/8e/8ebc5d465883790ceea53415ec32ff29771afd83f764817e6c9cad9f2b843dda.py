raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
for fn in ('Bgm.dat', 'Senbd.dat', 'Senhd.dat', 'Voice.dat'):
    p = _ptp_config.value('input_12870a2c3c') + fn
    b = open(p, 'rb').read(112)
    print('===', fn, 'head ascii:', ''.join((chr(x) if 32 <= x < 127 else '.' for x in b[:64])))
    print('   hex:', b[:48].hex())
