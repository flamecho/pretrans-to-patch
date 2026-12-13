raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import struct
import json
from build_bws_patch import CPK
from a64_refs import refs
root = Path(__file__).resolve().parents[1]
for name in ('bws', 'ghp', 'senjou'):
    work = root / (_ptp_config.value('input_c4d061c710') + name)
    source = work / ('resources/SYSTEM.CPK' if name == 'ghp' else 'resources/CONTENTS/SYSTEM.cpk')
    cpk = CPK(str(source))
    print('GAME', name, 'MEMBERS', len(cpk.entries))
    for e in cpk.entries:
        if any((part in e['name'].lower() for part in ('font', 'config', 'param', 'system', 'init', 'text', 'name', 'window'))):
            print('ASSET', e['name'], e['ExtractSize'])
    if name == 'bws':
        b = (work / 'main.flat').read_bytes()
        nso = (work / 'main').read_bytes()
        text = struct.unpack_from('<I', nso, 24)[0]
        x = refs(b, text)
        print('FONT CONFIG REFS', [(hex(pc), hex(target)) for pc, target in x.items() if 2632960 <= target < 2633984])
    cpk.f.close()
