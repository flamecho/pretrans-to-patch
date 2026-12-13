raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_cefdd2c473'))
from cpk import CPK
for cpk_path in [_ptp_config.value('input_430f80225e'), _ptp_config.value('input_6da202cdc9')]:
    cpk = CPK(cpk_path)
    print('====', cpk_path, 'entries', len(cpk.entries))
    names = [e.get('name') or '' for e in cpk.entries]
    others = [n for n in names if not n.endswith('.evb')]
    print(' non-evb count', len(others))
    for n in others[:40]:
        print('   ', n)
    fnt = [n for n in names if any((k in n.lower() for k in ['font', 'fnt', 'ftx', 'fnf', 'glyph', 'moji', 'char']))]
    if fnt:
        print(' FONT-ish:', fnt[:20])
