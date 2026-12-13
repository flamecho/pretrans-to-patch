raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, re
sys.path.insert(0, _ptp_config.value('input_5313c01ccf'))
for p in ('/d/_Trans/tools/app/PCSG01157/sce_pfs/files.db', '/d/_Trans/tools/app/PCSG01157/sce_pfs/pflist'):
    try:
        raw = open(p, 'rb').read()
        print('===', p, len(raw), 'B')
        try:
            d = zlib.decompress(raw)
            print('  zlib ok, decomp', len(d))
        except Exception:
            d = raw
        print(repr(d[:400]))
    except Exception as e:
        print(p, 'ERR', e)
